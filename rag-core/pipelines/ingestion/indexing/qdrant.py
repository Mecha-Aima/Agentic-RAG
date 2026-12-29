from libs.embeddings.cpu import EMBEDDING_DIMENSIONS
from qdrant_client import QdrantClient
from qdrant_client.http import models
from typing import List, Dict, Any
import os
import uuid

class QdrantIndexer:
    """
    Writes vectors to Qdrant.
    """
    def __init__(self):
        host = os.getenv("QDRANT_HOST", "qdrant-service")
        port = int(os.getenv("QDRANT_PORT", 6333))
        self.collection_name = os.getenv("QDRANT_COLLECTION", "rag_collection")
        
        self.client = QdrantClient(host=host, port=port)
        if self.collection_name not in {c.name for c in self.client.get_collections().collections}:
            # 384 = BAAI/bge-small-en-v1.5 embedding size
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(size=EMBEDDING_DIMENSIONS, distance=models.Distance.COSINE),
            )
        
    def write(self, batch: List[Dict[str, Any]]):
        """
        Uploads points in batch.
        """
        points = []
        
        for row in batch:
            # Skip if embedding failed
            if row.get("vector") is None or len(row["vector"]) == 0:
                continue
                
            # Construct Payload (Metadata)
            payload = {
                "text": row["text"],
                "filename": row["metadata"]["filename"],
                "page": row["metadata"].get("page_number", 0)
            }
            
            # Create Point
            points.append(models.PointStruct(
                id=str(uuid.uuid4()), # Generate unique ID for the vector
                vector=[float(x) for x in row["vector"]],
                payload=payload
            ))
            
        if points:
            # Upsert is atomic
            self.client.upsert(
                collection_name=self.collection_name,
                points=points
            )