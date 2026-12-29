from typing import Any, Dict

from libs.embeddings.cpu import embed_texts


class BatchEmbedder:
    """
    Ray Data callable: CPU embeddings via shared bge-small model.
    """

    def __call__(self, batch: Dict[str, Any]) -> Dict[str, Any]:
        batch["vector"] = embed_texts(list(batch["text"]))
        return batch
