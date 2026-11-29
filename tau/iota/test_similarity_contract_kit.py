"""Контрактный набор близости (ADR-0023): эталон памяти его проходит."""

from __future__ import annotations

from nu.iota.public.contract_kit import run_similarity_index_contract
from nu.psi.contracts.delta import DeltaResolver


async def test_memory_backend_passes_similarity_contract() -> None:
    await run_similarity_index_contract(
        lambda schema: DeltaResolver().make_memory_storage(schema=schema)
    )
