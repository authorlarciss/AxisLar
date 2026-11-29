"""Близость: отдельный результат, а не `QueryResult` (ADR-0023).

У близости нет `total` и нет детерминированного порядка при равных скорах,
поэтому это собственный DTO. Скор обязан доходить до клиента: «найден
потому, что косинус 0.83» — это и есть прозрачность поиска.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from nu.alpha.public.ids import EntityId


class SimilarHit(BaseModel):
    """Один результат поиска по близости: объект и его скор."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: EntityId
    score: float = Field(allow_inf_nan=False)


__all__ = ["SimilarHit"]
