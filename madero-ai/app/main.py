"""Private HTTP API for Madero AI."""
from __future__ import annotations

import logging
import os
from threading import Lock
from time import perf_counter
from functools import lru_cache
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .label_reader import PaddleOCREngine, analyse_image, decode_image

app = FastAPI(title="Madero AI", version="0.1.0", docs_url=None, redoc_url=None)

# PaddleOCR is memory-intensive. A single process must run only one inference
# pipeline at a time to avoid concurrent image/model allocations exhausting RAM.
_OCR_SLOT = Lock()


class ReadLabelRequest(BaseModel):
    image_base64: str = Field(min_length=32, max_length=17_000_000)
    enhanced_image_base64: str | None = Field(default=None, max_length=17_000_000)
    mime_type: str = Field(default="image/jpeg")
    store_code: str = Field(min_length=1, max_length=12)
    existing_products: list[dict[str, str]] = Field(default_factory=list, max_length=150)


@lru_cache(maxsize=1)
def get_engine() -> PaddleOCREngine:
    return PaddleOCREngine()


def preload_ocr_engine() -> None:
    """Warm PaddleOCR before the first user request to avoid first-scan latency."""
    enabled = os.getenv("MADERO_AI_PRELOAD_OCR", "true").strip().lower() not in {"0", "false", "no", "off"}
    if not enabled or not os.getenv("MADERO_AI_API_KEY"):
        return
    try:
        get_engine()
        logging.getLogger(__name__).info("PaddleOCR model preloaded and ready")
    except Exception:
        # Keep the API available; a later request can retry model initialization.
        logging.getLogger(__name__).exception("OCR preload failed; initialization will retry on first scan")


@app.on_event("startup")
def _warm_ocr_on_startup() -> None:
    preload_ocr_engine()


@app.get("/health")
def health() -> dict[str, Any]:
    configured = bool(os.getenv("MADERO_AI_API_KEY"))
    return {"status": "ok", "service": "madero-ai", "version": app.version,
            "api_key_configured": configured, "ocr_engine": "paddleocr-3.8.0",
            "ocr_engine_ready": get_engine.cache_info().currsize > 0,
            "ocr_busy": _OCR_SLOT.locked()}


@app.post("/v1/read-label")
def read_label(
    payload: ReadLabelRequest,
    x_madero_ai_key: str | None = Header(default=None),
) -> dict[str, Any]:
    expected = os.getenv("MADERO_AI_API_KEY", "")
    if not expected or not x_madero_ai_key:
        raise HTTPException(status_code=503, detail="Madero AI não configurada.")
    if not __import__("hmac").compare_digest(x_madero_ai_key, expected):
        raise HTTPException(status_code=401, detail="Não autorizado.")
    # Fail fast instead of letting several OCR requests allocate model/image
    # buffers concurrently. The client can safely retry after the active scan.
    if not _OCR_SLOT.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Outra leitura está em andamento. Aguarde e tente novamente.")
    started_at = perf_counter()
    try:
        # Decode only the enhanced image for the primary pass. The original is
        # decoded lazily by analyse_image only if the fallback pass is required.
        # This avoids holding two full-resolution Pillow images for every scan.
        image_decode_started = perf_counter()
        enhanced_image = (
            decode_image(payload.enhanced_image_base64, payload.mime_type)
            if payload.enhanced_image_base64 else None
        )
        original_image = (
            None if payload.enhanced_image_base64
            else decode_image(payload.image_base64, payload.mime_type)
        )
        request_image_decode_ms = round((perf_counter() - image_decode_started) * 1000, 2)
        result = analyse_image(
            payload.image_base64,
            payload.mime_type,
            get_engine(),
            payload.enhanced_image_base64,
            payload.existing_products,
            decoded_original_image=original_image,
            decoded_enhanced_image=enhanced_image,
        )
        result.setdefault("timings_ms", {})["request_image_decode_ms"] = request_image_decode_ms
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        # Do not leak model/runtime internals or image contents to clients.
        raise HTTPException(status_code=503, detail="Falha temporária no mecanismo de leitura.") from exc
    finally:
        _OCR_SLOT.release()
    result["store_code"] = payload.store_code
    result["engine"] = "paddleocr-3.8.0"
    result["processing_time_ms"] = round((perf_counter() - started_at) * 1000, 2)
    return result
