"""Task helpers for flashcard generation."""

from app.core.celery import celery_app


def dispatch_generate_flashcards(flashcard_id: str, document_id: str, set_name: str, count: int) -> str:
    """Dispatch a flashcard generation task to the Celery worker."""
    task = celery_app.send_task(
        "generate_flashcards_task",
        args=[flashcard_id, document_id, set_name, count],
        # Use the persisted set ID as Celery's job ID so the API can expose
        # processing/failed status without adding a second status table.
        task_id=flashcard_id,
    )
    return task.id
