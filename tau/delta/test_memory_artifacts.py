"""Артефакты в in-memory бэкенде: дедупликация, ссылки, удаление (ADR-0019)."""

from __future__ import annotations

from datetime import UTC, datetime
from io import BytesIO

from nu.psi.contracts.alpha import (
    Artifact,
    ArtifactRef,
    Capability,
    Entity,
    EntityId,
    ErrorCode,
    content_hash_of,
    make_artifact,
)
from nu.psi.contracts.delta import DeltaResolver, IStorageEngine

PREVIEW = make_artifact(b"preview-bytes", "image/png")


def engine() -> IStorageEngine:
    return DeltaResolver().make_memory_storage()


def ref(artifact: Artifact, role_size: int | None = None) -> ArtifactRef:
    return ArtifactRef(
        content_hash=artifact.content_hash,
        media_type=artifact.media_type,
        size=artifact.size if role_size is None else role_size,
    )


async def test_memory_declares_artifact_capability() -> None:
    assert Capability.ARTIFACTS in engine().capabilities()


async def test_put_is_idempotent_and_deduplicated() -> None:
    store = engine()
    assert await store.put_artifact(PREVIEW) == []
    assert await store.put_artifact(make_artifact(b"preview-bytes", "image/png")) == []
    assert len(await store.list_artifacts()) == 1, "одни байты — один артефакт"
    assert await store.get_artifact(PREVIEW.content_hash) == PREVIEW


async def test_same_hash_different_media_type_is_rejected() -> None:
    store = engine()
    await store.put_artifact(PREVIEW)
    other = Artifact(content_hash=PREVIEW.content_hash, media_type="image/jpeg", data=PREVIEW.data)
    errors = await store.put_artifact(other)
    assert {error.code for error in errors} == {ErrorCode.ARTIFACT_MISMATCH}


async def test_referenced_artifact_cannot_be_deleted() -> None:
    store = engine()
    await store.put_artifact(PREVIEW)
    entity = Entity(id=EntityId("e-1"), kind="edit", artifacts={"preview": ref(PREVIEW)})
    assert await store.upsert(entity) == []

    errors = await store.delete_artifact(PREVIEW.content_hash)
    assert {error.code for error in errors} == {ErrorCode.ARTIFACT_IN_USE}
    assert await store.get_artifact(PREVIEW.content_hash) is not None


async def test_tombstone_still_holds_the_reference() -> None:
    store = engine()
    await store.put_artifact(PREVIEW)
    entity = Entity(id=EntityId("e-1"), kind="edit", artifacts={"preview": ref(PREVIEW)})
    await store.upsert(entity)

    tombstone = entity.model_copy(update={"deleted_at": datetime.now(UTC)})
    assert await store.upsert(tombstone) == []

    errors = await store.delete_artifact(PREVIEW.content_hash)
    assert {error.code for error in errors} == {ErrorCode.ARTIFACT_IN_USE}, (
        "воскрешение объекта не должно оставлять его без данных"
    )


async def test_unreferenced_artifact_is_deleted() -> None:
    store = engine()
    await store.put_artifact(PREVIEW)
    assert await store.delete_artifact(PREVIEW.content_hash) == []
    assert await store.get_artifact(PREVIEW.content_hash) is None
    assert await store.list_artifacts() == ()


async def test_unknown_artifact_is_ignored_on_delete() -> None:
    store = engine()
    assert await store.delete_artifact("f" * 64) == [], "удаление несуществующего — идемпотентно"


async def test_entity_reference_must_point_to_stored_artifact() -> None:
    store = engine()
    entity = Entity(id=EntityId("e-1"), kind="edit", artifacts={"preview": ref(PREVIEW)})
    errors = await store.upsert(entity)
    assert {error.code for error in errors} == {ErrorCode.DANGLING_ARTIFACT}


async def test_list_artifacts_is_ordered_by_hash() -> None:
    store = engine()
    first = make_artifact(b"one", "text/plain")
    second = make_artifact(b"two", "text/plain")
    await store.put_artifact(second)
    await store.put_artifact(first)

    hashes = [item.content_hash for item in await store.list_artifacts()]
    assert hashes == sorted(hashes)
    assert {item.media_type for item in await store.list_artifacts()} == {"text/plain"}


async def test_entity_refs_survive_round_trip() -> None:
    store = engine()
    await store.put_artifact(PREVIEW)
    entity = Entity(id=EntityId("e-1"), kind="edit", artifacts={"preview": ref(PREVIEW)})
    await store.upsert(entity)

    fetched = await store.get(EntityId("e-1"))
    assert fetched is not None and fetched.artifacts == entity.artifacts


async def test_stream_write_and_read_round_trip() -> None:
    """ADR-0027: поток не поднимается в память целиком и читается обратно."""
    store = engine()
    payload = b"stream-payload" * 100

    written = await store.put_artifact_stream(BytesIO(payload), "application/octet-stream")
    assert written.errors == () and written.ref is not None
    assert written.ref.content_hash == content_hash_of(payload)
    assert written.ref.size == len(payload)

    stream = await store.open_artifact(written.ref.content_hash)
    assert stream is not None
    try:
        assert stream.read() == payload
    finally:
        stream.close()

    assert await store.get_artifact(written.ref.content_hash) == make_artifact(
        payload, "application/octet-stream"
    )


async def test_stream_write_is_deduplicated() -> None:
    store = engine()
    payload = b"same-stream-bytes"
    first = await store.put_artifact_stream(BytesIO(payload), "text/plain")
    second = await store.put_artifact_stream(BytesIO(payload), "text/plain")
    assert first.ref is not None and second.ref is not None
    assert first.ref == second.ref
    assert len(await store.list_artifacts()) == 1


async def test_stream_size_mismatch_is_rejected() -> None:
    store = engine()
    written = await store.put_artifact_stream(BytesIO(b"12345"), "text/plain", size=4)
    assert written.ref is None
    assert {error.code for error in written.errors} == {ErrorCode.ARTIFACT_SIZE_MISMATCH}
    assert await store.list_artifacts() == (), "отказ не должен оставлять байты"


async def test_stream_media_type_mismatch_is_rejected() -> None:
    store = engine()
    await store.put_artifact(PREVIEW)
    written = await store.put_artifact_stream(BytesIO(PREVIEW.data), "image/jpeg")
    assert written.ref is None
    assert {error.code for error in written.errors} == {ErrorCode.ARTIFACT_MISMATCH}


async def test_open_artifact_missing_returns_none() -> None:
    store = engine()
    assert await store.open_artifact("f" * 64) is None


async def test_adopted_artifact_is_known_without_bytes() -> None:
    """ADR-0028: обёртка объявляет артефакт, байтами движок не владеет."""
    store = engine()
    adopted = ArtifactRef(content_hash=content_hash_of(b"outside"), media_type="text/plain", size=7)
    assert await store.adopt_artifact(adopted) == []
    assert await store.list_artifacts() == (adopted,)
    assert await store.get_artifact(adopted.content_hash) is None
    assert await store.open_artifact(adopted.content_hash) is None

    entity = Entity(id=EntityId("e-1"), kind="edit", artifacts={"preview": adopted})
    assert await store.upsert(entity) == [], "ссылка на принятый артефакт валидна"

    errors = await store.delete_artifact(adopted.content_hash)
    assert {error.code for error in errors} == {ErrorCode.ARTIFACT_IN_USE}


async def test_adopted_artifact_is_replaced_by_real_bytes() -> None:
    store = engine()
    payload = b"later-bytes"
    adopted = ArtifactRef(
        content_hash=content_hash_of(payload), media_type="text/plain", size=len(payload)
    )
    await store.adopt_artifact(adopted)

    written = await store.put_artifact_stream(BytesIO(payload), "text/plain")
    assert written.ref == adopted
    assert await store.get_artifact(adopted.content_hash) == make_artifact(payload, "text/plain")

    assert await store.delete_artifact(adopted.content_hash) == []
    assert await store.list_artifacts() == ()
