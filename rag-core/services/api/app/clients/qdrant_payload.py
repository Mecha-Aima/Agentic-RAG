def source_fields(payload: dict) -> tuple[str | None, int | str | None]:
    """Read source fields from current and older Qdrant point payloads."""
    metadata = payload.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
    filename = payload.get("filename") or metadata.get("filename")
    page = payload.get("page")
    if page is None:
        page = metadata.get("page_number")
    return filename if isinstance(filename, str) and filename else None, page
