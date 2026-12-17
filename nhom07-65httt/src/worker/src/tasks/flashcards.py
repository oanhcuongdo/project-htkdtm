"""Flashcard generation task."""

import logging

from celery_app import celery_app

logger = logging.getLogger("worker.flashcards")


@celery_app.task(name="generate_flashcards_task", bind=True, max_retries=3, default_retry_delay=10)
def generate_flashcards_task(self, flashcard_id: str, document_id: str, set_name: str, count: int = 20) -> dict:
    """Generate flashcards from stratified full-document context."""
    try:
        from src.utils.study_context import build_document_context

        # Stratified sampling so cards test concepts from all chapters,
        # not just the first few paragraphs.
        context, total_chunks = build_document_context(document_id)
        if not context:
            raise ValueError("Tài liệu chưa có nội dung được lập chỉ mục")

        import httpx
        from src.core.config import settings

        response = httpx.post(
            f"{settings.AI_SERVICE_URL}/study/flashcards/generate",
            headers={"X-Internal-API-Key": settings.INTERNAL_API_KEY},
            json={
                "context": context,
                "set_name": set_name,
                "count": count,
                "coverage_chunks": total_chunks,
            },
            timeout=120,
        )
        response.raise_for_status()
        data = response.json()
        items = data.get("items", [])
        if not items:
            raise ValueError("AI không tạo được thẻ từ tài liệu này")

        # Store in Database
        if items:
            import uuid
            from src.utils.database import connect_db

            conn = connect_db()
            cur = conn.cursor()

            insert_query = (
                "INSERT INTO flashcard_items (id, flashcard_id, front_text, back_text) "
                "VALUES (%s, %s, %s, %s)"
            )
            insert_data = [
                (str(uuid.uuid4()), flashcard_id, item.get("front", ""), item.get("back", ""))
                for item in items
            ]
            cur.executemany(insert_query, insert_data)
            conn.commit()
            conn.close()

        return {"status": "completed", "flashcards": items}

    except Exception as exc:
        logger.warning("generate_flashcards_task failed for %s: %s", document_id, exc)
        # Do not retry provider configuration or client errors. The API reads
        # the Celery result and turns this into a visible failed state.
        try:
            import httpx
            if isinstance(exc, httpx.HTTPStatusError) and (exc.response.status_code < 500 or exc.response.status_code == 503):
                raise exc
        except ImportError:
            pass
        raise self.retry(exc=exc, countdown=15)
