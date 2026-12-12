
from fastapi import FastAPI, HTTPException, UploadFile, File
from transcript_formatter import format_transcript_for_ai
from lecture_summariser import (
    summarise_lecture,
    AIServiceUnavailableError,
)
import re
import json
from pathlib import Path
from uuid import UUID, uuid4


import logging

from lecture_pipeline import process_lecture

from lecture_concurrency import (
    exclusive_ai_processing,
)

from lecture_processing_limits import (
    validate_lecture_processing_limits,
    LectureLimitExceededError,
    CHUNK_MINUTES,
)

from lecture_api_errors import (
    translate_study_guide_error,
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Lecture Intelligence API",
    version="0.1.0"
)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "AI Lecture Intelligence",
        "version": "0.1.0"
    }



from pydantic import BaseModel


class TranscriptRequest(BaseModel):
    lecture_title: str
    language: str
    transcript: str




def parse_transcript(transcript: str):
    segments = []

    pattern = r"^\[(?:(\d+):)?(\d{1,2}):(\d{2})\]\s*(.*)$"

    for line in transcript.splitlines():
        match = re.match(pattern, line.strip())

        if not match:
            continue

        hours, minutes, seconds, text = match.groups()

        hours = int(hours) if hours is not None else 0
        minutes = int(minutes)
        seconds = int(seconds)

        start_seconds = (
            hours * 3600
            + minutes * 60
            + seconds
        )

        segments.append({
            "timestamp": f"{hours:02d}:{minutes:02d}:{seconds:02d}",
            "start_seconds": start_seconds,
            "text": text.strip()
        })

    return segments



def save_transcript(data: TranscriptRequest, segments: list):
    transcript_id = str(uuid4())

    storage_dir = Path(__file__).resolve().parent / "data" / "transcripts"
    storage_dir.mkdir(parents=True, exist_ok=True)

    transcript_record = {
        "id": transcript_id,
        "lecture_title": data.lecture_title,
        "language": data.language,
        "original_transcript": data.transcript,
        "segment_count": len(segments),
        "segments": segments
    }

    file_path = storage_dir / f"{transcript_id}.json"

    with file_path.open("w", encoding="utf-8") as file:
        json.dump(
            transcript_record,
            file,
            ensure_ascii=False,
            indent=2
        )

    return transcript_id




@app.post("/transcripts")
def receive_transcript(data: TranscriptRequest):
    if not data.lecture_title.strip():
        raise HTTPException(
            status_code=422,
            detail="Lecture title cannot be empty"
        )

    if not data.transcript.strip():
        raise HTTPException(
            status_code=422,
            detail="Transcript cannot be empty"
        )

    segments = parse_transcript(data.transcript)

    if not segments:
        raise HTTPException(
            status_code=422,
            detail="No valid timestamped segments found"
        )

    transcript_id = save_transcript(data, segments)

    return {
        "message": "Transcript processed and saved successfully",
        "transcript_id": transcript_id,
        "lecture_title": data.lecture_title,
        "language": data.language,
        "character_count": len(data.transcript),
        "segment_count": len(segments),
        "segments": segments
    }



@app.get("/transcripts/{transcript_id}")
def get_transcript(transcript_id: str):
    storage_dir = Path(__file__).resolve().parent / "data" / "transcripts"

    try:
        transcript_uuid = str(UUID(transcript_id))
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Invalid transcript ID format"
        )

    file_path = storage_dir / f"{transcript_uuid}.json"

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Transcript not found"
        )

    with file_path.open("r", encoding="utf-8") as file:
        transcript_record = json.load(file)

    return transcript_record



@app.post("/transcripts/upload")
async def upload_transcript(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".txt"):
        raise HTTPException(
            status_code=422,
            detail="Only TXT files are supported"
        )

    content = await file.read()

    try:
        transcript_text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=422,
            detail="File must be UTF-8 encoded"
        )

    segments = parse_transcript(transcript_text)

    if not segments:
        raise HTTPException(
            status_code=422,
            detail="No valid timestamped segments found"
        )

    lecture_title = file.filename.rsplit(".", 1)[0]

    data = TranscriptRequest(
        lecture_title=lecture_title,
        language="he",
        transcript=transcript_text
    )

    transcript_id = save_transcript(data, segments)

    return {
        "message": "TXT transcript uploaded and saved successfully",
        "transcript_id": transcript_id,
        "lecture_title": lecture_title,
        "segment_count": len(segments),
        "first_segment": segments[0],
        "last_segment": segments[-1]
    }


@app.post("/transcripts/{transcript_id}/summarise")
def summarise_transcript(transcript_id: str):
    transcript_record = get_transcript(transcript_id)

    try:
        formatted_transcript = format_transcript_for_ai(
            transcript_record
        )
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error

    try:
        with exclusive_ai_processing():
            summary = summarise_lecture(formatted_transcript)

    except HTTPException:
        raise

    except AIServiceUnavailableError as error:
        raise HTTPException(
            status_code=503,
            detail="AI service temporarily unavailable. Please try again later.",
            headers={"Retry-After": "60"},
        ) from error

    except Exception as error:
        print(
            f"AI summarisation error: {type(error).__name__}: {error}",
            flush=True
        )

        raise HTTPException(
            status_code=502,
            detail="AI summarisation failed"
        ) from error

    return {
        "transcript_id": transcript_record["id"],
        "lecture_title": transcript_record["lecture_title"],
        "summary": summary
    }



@app.get("/transcripts/{transcript_id}/processing-eligibility")
def get_processing_eligibility(transcript_id: str):
    """Check lecture eligibility without external AI requests."""

    transcript_record = get_transcript(transcript_id)

    try:
        processing_limits = validate_lecture_processing_limits(
            transcript_record
        )

    except LectureLimitExceededError as error:
        return {
            "transcript_id": transcript_record["id"],
            "eligible": False,
            "processing_limits": None,
            "reason": {
                "code": "processing_limit_exceeded",
                "limit": error.limit,
                "observed": error.observed,
                "maximum": error.maximum,
                "message": str(error),
            },
        }

    except ValueError:
        return {
            "transcript_id": transcript_record["id"],
            "eligible": False,
            "processing_limits": None,
            "reason": {
                "code": "invalid_transcript",
                "message": (
                    "Transcript contains invalid processing data."
                ),
            },
        }

    except Exception as error:
        logger.error(
            "Eligibility check failed: %s",
            type(error).__name__,
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to check processing eligibility.",
        ) from error

    return {
        "transcript_id": transcript_record["id"],
        "eligible": True,
        "processing_limits": processing_limits,
        "reason": None,
    }


@app.post("/transcripts/{transcript_id}/study-guide")
def generate_study_guide(transcript_id: str):
    """
    Generate a structured academic study guide
    from a previously stored lecture transcript.
    """

    # Preserve existing UUID validation and
    # transcript-not-found behaviour.

    transcript_record = get_transcript(
        transcript_id
    )

    # Validate the transcript before invoking
    # any external AI processing.

    try:
        processing_limits = (
            validate_lecture_processing_limits(
                transcript_record
            )
        )

    except Exception as error:

        http_error = translate_study_guide_error(
            error
        )

        if http_error.status_code >= 500:
            logger.error(
                "Study-guide preflight failed: %s",
                type(error).__name__,
            )

        raise http_error from error

    # Execute the complete production pipeline.

    try:
        with exclusive_ai_processing():
            study_guide = process_lecture(
                transcript_record["segments"],
                chunk_minutes=CHUNK_MINUTES,
            )

    except HTTPException:
        raise

    except Exception as error:

        http_error = translate_study_guide_error(
            error
        )

        logger.warning(
            "Study-guide processing failed: "
            "status=%s, error_type=%s, stage=%s",
            http_error.status_code,
            type(error).__name__,
            getattr(error, "stage", "unknown"),
        )

        raise http_error from error

    return {
        "transcript_id": transcript_record["id"],
        "lecture_title": (
            transcript_record["lecture_title"]
        ),
        "language": transcript_record["language"],
        "processing_limits": processing_limits,
        "study_guide": study_guide,
    }
