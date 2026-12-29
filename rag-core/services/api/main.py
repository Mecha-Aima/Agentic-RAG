from contextlib import asynccontextmanager
from fastapi import FastAPI
from services.api.app.cache.redis import redis_client
from services.api.app.clients.neo4j import neo4j_client
from services.api.app.clients.cpu_embed import embed_client
from services.api.app.clients.groq_llm import llm_client
from services.api.app.config import settings
from services.api.app.local_stores import initialize_local_stores
from services.api.app.memory.models import Base
from services.api.app.memory.postgres import engine
from services.api.app.observability import setup_observability
from services.api.app.routes import chat, health, upload

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Centralized Resource Management.
    Initialize all connection pools here.
    """
    # 1. Startup
    print("Initializing clients...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    neo4j_client.connect()
    await redis_client.connect()
    if settings.INITIALIZE_LOCAL_STORES:
        await initialize_local_stores()
    await llm_client.start()
    await embed_client.start()
    
    yield
    
    # 2. Shutdown
    print("Closing clients...")
    await neo4j_client.close()
    await redis_client.close()
    await llm_client.close()
    await embed_client.close()

# FastAPI Application
app = FastAPI(title="Enterprise RAG Platform", version="1.0.0", lifespan=lifespan)
setup_observability(app)

# Include Routes
app.include_router(chat.router, prefix="/api/v1/chat", tags=["Chat"])
app.include_router(upload.router, prefix="/api/v1/upload", tags=["Upload"])
app.include_router(health.router, prefix="/health", tags=["Health"])

if __name__ == "__main__":
    import uvicorn
    # In production, this is run via Gunicorn/Uvicorn in Docker
    uvicorn.run(app, host="0.0.0.0", port=8000)