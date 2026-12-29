from services.api.app.clients.qdrant import qdrant_client
from services.api.app.clients.qdrant_payload import source_fields
from services.api.app.clients.cpu_embed import embed_client

async def search_vector_tool(query: str) -> str:
    """
    Tool: Search the Vector Database for documents.
    Useful when the user asks to 'find documents about X'.
    """
    try:
        # 1. Embed query
        vector = await embed_client.embed_query(query)
        
        # 2. Search
        results = await qdrant_client.search(vector, limit=3)
        
        if not results:
            return "No relevant documents found."
            
        # 3. Format Output
        formatted = ""
        for r in results:
            payload = r.payload or {}
            filename, page = source_fields(payload)
            excerpt = str(payload.get("text") or "")[:200]
            formatted += f"- Content: {excerpt}... [Source: {filename or 'Unknown'}, Page: {page if page is not None else 'N/A'}]\n"
            
        return formatted
        
    except Exception as e:
        return f"Search Error: {str(e)}"