"""Артефакты: тяжёлые производные данные, адресуемые содержимым.

Артефакт — байты (превью, эмбеддинг, транскрипт), которые не являются
фасетом: фасет отвечает на «какое значение по оси», артефакт — «где лежат
данные». Адресация по хэшу содержимого делает дедупликацию свойством
модели, а не оптимизацией хранилища (ADR-0019, ADR-0017).

Ссылка на артефакт (`ArtifactRef`) живёт в объекте под ролью
(`preview`, `embedding`, ...), сам артефакт — отдельно, в хранилище.
Поэтому две копии одного файла ссылаются на одни байты.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, model_validator

from nu.alpha.public.entities import ArtifactRef
from nu.alpha.public.errors import DomainError

#: Алгоритм адресации артефактов. Меняется только вместе с контрактом.
HASH_ALGO = "sha256"


def content_hash_of(data: bytes) -> str:
    """Хэш байтов — адрес артефакта в хранилище."""
    return hashlib.sha256(data).hexdigest()


class Artifact(BaseModel):
    """Байты плюс минимальные метаданные. Инвариант: хэш соответствует данным.

    `content_hash` не вычисляется на чтении: он проверяется на создании,
    иначе хранилище могло бы отдать «артефакт» с чужим адресом.
    """

    #: `data` в JSON — base64 (url-safe): байты артефакта не обязаны быть
    #: UTF-8, и «текстовое» кодирование молча ломалось бы на бинарниках.
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        ser_json_bytes="base64",
        val_json_bytes="base64",
    )

    content_hash: str = Field(min_length=1)
    media_type: str = Field(min_length=1)
    data: bytes

    @property
    def size(self) -> int:
        """Размер в байтах (выводится из данных, а не хранится рядом)."""
        return len(self.data)

    @model_validator(mode="after")
    def _check_hash(self) -> Artifact:
        if self.content_hash != content_hash_of(self.data):
            raise ValueError("artifact content_hash must be sha256 of its data")
        return self


def make_artifact(data: bytes, media_type: str) -> Artifact:
    """Собрать артефакт: адрес считается из данных."""
    return Artifact(content_hash=content_hash_of(data), media_type=media_type, data=data)


@dataclass(frozen=True, slots=True)
class ArtifactWrite:
    """Результат записи потока: ссылка при успехе, ошибки при отказе.

    Ошибки остаются значениями (DOMAIN §7), поэтому «положить поток» не
    бросает исключение и не возвращает голый хэш: успех и отказ различает
    одно поле. `ref is None` тогда и только тогда, когда есть ошибки.
    """

    ref: ArtifactRef | None
    errors: tuple[DomainError, ...] = ()

    @property
    def ok(self) -> bool:
        """Запись состоялась."""
        return self.ref is not None

    @classmethod
    def failed(cls, *errors: DomainError) -> ArtifactWrite:
        """Отказ записи."""
        return cls(ref=None, errors=tuple(errors))

    @classmethod
    def stored(cls, ref: ArtifactRef) -> ArtifactWrite:
        """Успешная запись (в том числе дедуплицированная)."""
        return cls(ref=ref)


__all__ = ["HASH_ALGO", "Artifact", "ArtifactWrite", "content_hash_of", "make_artifact"]
