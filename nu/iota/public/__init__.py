"""Публичный API модуля iota: контрактные наборы для внешних адаптеров."""

from nu.iota.public.contract_kit import (
    run_reference_index_contract as run_reference_index_contract,
)
from nu.iota.public.contract_kit import (
    run_similarity_index_contract as run_similarity_index_contract,
)
from nu.iota.public.contract_kit import run_source_contract as run_source_contract
from nu.iota.public.contract_kit import run_source_sync_contract as run_source_sync_contract
from nu.iota.public.contract_kit import run_storage_contract as run_storage_contract
from nu.iota.public.embeddings import ELEMENT_SIZE as ELEMENT_SIZE
from nu.iota.public.embeddings import EMBEDDING_MEDIA_TYPE as EMBEDDING_MEDIA_TYPE
from nu.iota.public.embeddings import EMBEDDING_ROLE as EMBEDDING_ROLE
from nu.iota.public.embeddings import cosine_similarity as cosine_similarity
from nu.iota.public.embeddings import decode_embedding as decode_embedding
from nu.iota.public.embeddings import encode_embedding as encode_embedding
from nu.iota.public.embeddings import make_embedding_artifact as make_embedding_artifact
from nu.iota.public.embeddings import model_key as model_key
from nu.iota.public.ids import ENTITY_ID_NAMESPACE as ENTITY_ID_NAMESPACE
from nu.iota.public.ids import entity_id_for as entity_id_for

__all__ = [
    "ELEMENT_SIZE",
    "EMBEDDING_MEDIA_TYPE",
    "EMBEDDING_ROLE",
    "ENTITY_ID_NAMESPACE",
    "cosine_similarity",
    "decode_embedding",
    "encode_embedding",
    "entity_id_for",
    "make_embedding_artifact",
    "model_key",
    "run_reference_index_contract",
    "run_similarity_index_contract",
    "run_source_contract",
    "run_source_sync_contract",
    "run_storage_contract",
]
