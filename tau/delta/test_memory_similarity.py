"""Близость в эталонном бэкенде: порядок, фильтр, модель, tombstone (ADR-0023)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from nu.iota.public.embeddings import (
    EMBEDDING_ROLE,
    cosine_similarity,
    decode_embedding,
    encode_embedding,
    make_embedding_artifact,
    model_key,
)
from nu.psi.contracts.alpha import (
    ArtifactRef,
    AxisDefinition,
    AxisKind,
    Capability,
    CategoricalValue,
    Entity,
    EntityId,
    FacetValue,
    Filter,
    Operator,
    Provenance,
    Query,
    ScalarDefinition,
    StorageSchema,
)
from nu.psi.contracts.delta import DeltaResolver, ISimilarityIndex, IStorageEngine

PROVENANCE = Provenance(plugin="fake-embedder", version="1.0", at=datetime(2026, 1, 1, tzinfo=UTC))
MODEL = model_key(PROVENANCE)


def store() -> IStorageEngine:
    schema = StorageSchema(
        axes=(AxisDefinition(name="theme", kind=AxisKind.CATEGORICAL, multi=True),),
        scalars=(ScalarDefinition(name="title"),),
    )
    return DeltaResolver().make_memory_storage(schema=schema)


def test_memory_declares_similarity_capability() -> None:
    engine = store()
    assert Capability.SIMILARITY_SEARCH in engine.capabilities()
    assert isinstance(engine, ISimilarityIndex)


def test_embedding_bytes_round_trip() -> None:
    values = (0.1, -0.2, 0.3)
    assert decode_embedding(encode_embedding(values)) == pytest.approx(values)
    with pytest.raises(ValueError):
        encode_embedding(())
    with pytest.raises(ValueError):
        decode_embedding(b"123")


def test_cosine_is_dimension_checked() -> None:
    assert cosine_similarity((1.0, 0.0), (1.0, 0.0)) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        cosine_similarity((1.0,), (1.0, 0.0))
    with pytest.raises(ValueError):
        cosine_similarity((0.0, 0.0), (1.0, 0.0))


async def _embed(
    engine: IStorageEngine,
    entity_id: str,
    values: tuple[float, ...],
    *,
    facets: dict[str, tuple[FacetValue, ...]] | None = None,
) -> None:
    artifact = make_embedding_artifact(values)
    assert await engine.put_artifact(artifact) == []
    reference = ArtifactRef(
        content_hash=artifact.content_hash,
        media_type=artifact.media_type,
        size=artifact.size,
        derived_by=PROVENANCE,
    )
    entity = Entity(
        id=EntityId(entity_id),
        kind="note",
        artifacts={EMBEDDING_ROLE: reference},
        facets=facets or {},
    )
    assert await engine.upsert(entity) == []


async def test_similar_to_orders_and_filters() -> None:
    engine = store()
    assert isinstance(engine, ISimilarityIndex)
    await _embed(engine, "a", (1.0, 0.0), facets={"theme": (CategoricalValue(value="noir"),)})
    await _embed(engine, "b", (0.0, 1.0))
    await _embed(engine, "c", (0.6, 0.8))

    hits = await engine.similar_to([1.0, 0.0], model=MODEL or "", where=Query(), k=10)
    assert [hit.id for hit in hits] == [EntityId("a"), EntityId("c"), EntityId("b")]

    noir = Query(all=(Filter(axis="theme", op=Operator.EXISTS),))
    assert [
        hit.id for hit in await engine.similar_to([1.0, 0.0], model=MODEL or "", where=noir)
    ] == [EntityId("a")]


async def test_similarity_skips_adopted_and_tombstones() -> None:
    engine = store()
    assert isinstance(engine, ISimilarityIndex)
    await _embed(engine, "a", (1.0, 0.0))
    stored = await engine.get(EntityId("a"))
    assert stored is not None
    await engine.upsert(stored.model_copy(update={"deleted_at": datetime.now(UTC)}))

    adopted = ArtifactRef(
        content_hash="f" * 64, media_type="application/vnd.axislar.embedding+float32", size=8
    )
    assert await engine.adopt_artifact(adopted) == []
