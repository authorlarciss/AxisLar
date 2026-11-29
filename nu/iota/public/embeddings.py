"""Формат эмбеддинга и ключ модели (ADR-0023, ADR-0029).

Эмбеддинг — производный артефакт с фиксированной ролью `embedding`:
`float32` little-endian без заголовка, размерность = `size / 4`. Модель
живёт не в роли, а в провенансе: `derived_by.plugin` + `derived_by.version`.
Ключ модели для `similar_to` — `plugin@version`: смешивать пространства
разных моделей нельзя, и молча это делать не должно быть возможно.
"""

from __future__ import annotations

import math
import struct
from collections.abc import Sequence

from nu.psi.contracts.alpha import Artifact, Provenance, make_artifact

#: Роль артефакта-эмбеддинга. Одна на все модели (ADR-0023).
EMBEDDING_ROLE = "embedding"

#: Media type формата: float32 little-endian без заголовка.
EMBEDDING_MEDIA_TYPE = "application/vnd.axislar.embedding+float32"

#: Размер одного значения в байтах.
ELEMENT_SIZE = 4


def encode_embedding(values: Sequence[float]) -> bytes:
    """Вектор → байты формата эмбеддинга (float32 LE)."""
    numbers = [float(value) for value in values]
    if not numbers:
        raise ValueError("embedding must have at least one dimension")
    if not all(math.isfinite(value) for value in numbers):
        raise ValueError("embedding values must be finite")
    return struct.pack(f"<{len(numbers)}f", *numbers)


def decode_embedding(data: bytes) -> tuple[float, ...]:
    """Байты формата эмбеддинга → вектор; битый размер — ошибка."""
    if not data or len(data) % ELEMENT_SIZE:
        raise ValueError("embedding bytes must be a non-empty multiple of 4")
    values = struct.unpack(f"<{len(data) // ELEMENT_SIZE}f", data)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("embedding values must be finite")
    return values


def make_embedding_artifact(values: Sequence[float]) -> Artifact:
    """Собрать артефакт-эмбеддинг из вектора."""
    return make_artifact(encode_embedding(values), EMBEDDING_MEDIA_TYPE)


def model_key(provenance: Provenance | None) -> str | None:
    """Ключ модели из провенанса: `plugin@version` или `None`."""
    if provenance is None:
        return None
    return f"{provenance.plugin}@{provenance.version}"


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    """Косинус между векторами; размерности обязаны совпадать."""
    if len(left) != len(right):
        raise ValueError(f"embedding dimensions differ: {len(left)} != {len(right)}")
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0.0 or right_norm == 0.0:
        raise ValueError("cosine similarity is undefined for a zero vector")
    return dot / (left_norm * right_norm)


__all__ = [
    "ELEMENT_SIZE",
    "EMBEDDING_MEDIA_TYPE",
    "EMBEDDING_ROLE",
    "cosine_similarity",
    "decode_embedding",
    "encode_embedding",
    "make_embedding_artifact",
    "model_key",
]
