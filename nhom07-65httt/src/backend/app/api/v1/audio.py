"""Audio TTS Summary API endpoints.

Generates Vietnamese text-to-speech summaries of lessons using edge-tts,
caches the result URL in lessons.audio_summary_url to avoid redundant generation.
"""

import asyncio
import html
import logging
import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.minio_client import MinioClient
from app.dependencies.auth import get_current_user_flexible
from app.dependencies.course_auth import get_lesson_with_course, verify_lesson_access
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.audio import AudioSummaryResponse

logger = logging.getLogger(__name__)

router = APIRouter()

# Edge-TTS voice selection
VOICE_FEMALE = "vi-VN-HoaiMyNeural"
VOICE_MALE = "vi-VN-NamMinhNeural"


def _build_summary_script(lesson) -> str:
    """Build short, clean Vietnamese narration from lesson fields."""
    def clean_for_speech(value: str | None) -> str:
        if not value:
            return ""
        text = html.unescape(value)
        text = re.sub(r"(?is)```.*?```", " ", text)
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
        text = re.sub(r"\[([^\]]+)\]\((?:[^()]|\([^)]*\))*\)", r"\1", text)
        text = re.sub(r"https?://\S+", " ", text)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"(?m)^\s*#{1,6}\s*", "", text)
        text = re.sub(r"(?m)^\s*(?:[-*+]|\d+[.)])\s+", "", text)
        text = re.sub(r"(?m)^\s*[-|: ]{3,}\s*$", " ", text)
        text = text.replace("|", ". ")
        text = re.sub(r"[`*_~#]+", "", text)
        text = re.sub(r"\s*[\r\n]+\s*", ". ", text)
        text = re.sub(r"\s+", " ", text)
        text = re.sub(r"(?:\.\s*){2,}", ". ", text)
        text = re.sub(r"\s+([,.;:!?])", r"\1", text)
        return text.strip(" .,:;-")

    title = clean_for_speech(lesson.title) or "Bài học"
    description = clean_for_speech(lesson.description)
    content = clean_for_speech(lesson.content)
    parts = [f"Tóm tắt bài học {title}."]

    if description:
        parts.append(description)
    if content:
        if len(content) > 1400:
            content = content[:1400]
            last_sentence = max(content.rfind("."), content.rfind("!"), content.rfind("?"))
            content = content[: last_sentence + 1] if last_sentence >= 500 else content.rsplit(" ", 1)[0].rstrip(" ,;:") + "."
        elif content[-1] not in ".!?":
            content += "."
        parts.append(f"Nội dung chính của bài học: {content}")
    if not description and not content:
        parts.append("Bài học chưa có nội dung văn bản để đọc. Vui lòng xem tài liệu và video của bài học.")

    parts.append("Chúc bạn học tập hiệu quả.")
    return " ".join(parts)


async def _generate_tts_audio(text: str, voice: str = VOICE_FEMALE) -> bytes:
    """Generate clear Vietnamese MP3 with retries for transient service drops."""
    try:
        import edge_tts
    except ImportError:
        raise RuntimeError("edge-tts library is not installed")

    retryable_errors = (
        edge_tts.exceptions.NoAudioReceived,
        edge_tts.exceptions.IncompleteAudio,
        asyncio.TimeoutError,
    )
    for attempt in range(3):
        chunks: list[bytes] = []
        communicate = edge_tts.Communicate(
            text,
            voice,
            rate="-5%",
            max_retries=2,
            retry_delay=1.0,
        )
        try:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    chunks.append(chunk["data"])
            audio = b"".join(chunks)
            if audio:
                return audio
            raise RuntimeError("edge-tts returned an empty audio stream")
        except retryable_errors:
            if attempt == 2:
                raise
            logger.warning("Vietnamese TTS stream interrupted; retrying attempt %s/3", attempt + 2)
            await asyncio.sleep(1.0 * (attempt + 1))

    raise RuntimeError("edge-tts did not return an audio stream")


def _upload_audio(audio_bytes: bytes, lesson_id: str) -> str:
    """Upload audio bytes to MinIO and return storage key / public URL."""
    minio = MinioClient()
    key = f"audio_summaries/{lesson_id}.mp3"
    storage_uri = minio.upload_file(audio_bytes, key, content_type="audio/mpeg")
    return storage_uri


def _audio_stream_url(lesson_id: UUID) -> str:
    return f"/api/v1/lessons/{lesson_id}/stream"


def _read_audio(lesson_id: str) -> bytes | None:
    key = f"audio_summaries/{lesson_id}.mp3"
    return MinioClient().get_file_bytes(key)


@router.get("/lessons/{lesson_id}/audio-summary", response_model=AudioSummaryResponse)
async def get_lesson_audio_summary(
    lesson_id: UUID,
    voice: str = "female",
    regenerate: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_flexible),
) -> AudioSummaryResponse:
    """Get or generate the Vietnamese TTS audio summary for a lesson.

    Results are cached in lessons.audio_summary_url.
    Pass regenerate=true to force a fresh generation.
    voice: "female" (default, HoaiMy) or "male" (NamMinh)
    """
    lesson, course = await get_lesson_with_course(db, lesson_id)
    await verify_lesson_access(lesson, course, current_user, db)

    selected_voice = VOICE_MALE if voice == "male" else VOICE_FEMALE

    # Return cached audio URL if available and not forcing regeneration
    if lesson.audio_summary_url and lesson.audio_summary_url.strip() and not regenerate:
        stable_url = _audio_stream_url(lesson_id)
        if lesson.audio_summary_url != stable_url:
            # Replace old expiring MinIO URLs with the authenticated stable stream.
            lesson.audio_summary_url = stable_url
            await db.commit()
        return AudioSummaryResponse(
            lesson_id=lesson.id,
            lesson_title=lesson.title,
            audio_url=stable_url,
            voice=selected_voice,
            is_cached=True,
        )

    # Build TTS script
    script = _build_summary_script(lesson)

    try:
        # Generate audio bytes
        audio_bytes = await _generate_tts_audio(script, selected_voice)
    except Exception as exc:
        logger.exception("Failed to generate TTS audio for lesson %s: %s", lesson_id, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Không thể tạo âm thanh tóm tắt. Vui lòng thử lại sau.",
        )

    try:
        await asyncio.to_thread(_upload_audio, audio_bytes, str(lesson_id))
    except Exception as exc:
        logger.error("Failed to upload TTS audio for lesson %s: %s", lesson_id, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Không thể lưu trữ file âm thanh. Vui lòng thử lại sau.",
        )

    # Use a stable, access-checked URL so cached audio never expires.
    audio_url = _audio_stream_url(lesson_id)

    # Cache in DB
    lesson.audio_summary_url = audio_url
    await db.commit()
    await db.refresh(lesson)

    return AudioSummaryResponse(
        lesson_id=lesson.id,
        lesson_title=lesson.title,
        audio_url=audio_url,
        voice=selected_voice,
        is_cached=False,
    )


@router.get("/lessons/{lesson_id}/stream")
async def stream_lesson_audio(
    lesson_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_flexible),
) -> Response:
    """Stream a cached lesson summary from MinIO/local storage after access checks."""
    lesson, course = await get_lesson_with_course(db, lesson_id)
    await verify_lesson_access(lesson, course, current_user, db)

    audio_bytes = await asyncio.to_thread(_read_audio, str(lesson_id))
    if not audio_bytes:
        if lesson.audio_summary_url:
            lesson.audio_summary_url = None
            await db.commit()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chưa tìm thấy file âm thanh đã tạo. Hãy tạo lại tóm tắt bài học.",
        )

    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )
