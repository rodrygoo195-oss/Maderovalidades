"""Conservative label OCR and structured extraction for Madero AI.

The OCR engine is deliberately injected so unit tests do not download model weights.
Only explicitly labelled dates/lots are auto-filled; ambiguous values remain null.
"""
from __future__ import annotations

import base64
import binascii
import io
import re
from time import perf_counter
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

from PIL import Image, UnidentifiedImageError

MAX_IMAGE_BYTES = 12 * 1024 * 1024
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
DATE_PATTERN = re.compile(r"(?<!\d)(\d{2}[./-]\d{2}[./-]\d{4}|\d{4}-\d{2}-\d{2})(?!\d)")
LOT_PATTERN = re.compile(r"\b(?:LOTE|LOT)\s*[:#\-]?\s*([A-Z0-9][A-Z0-9./_-]{2,})\b|\bL\s*[:#]\s*([A-Z0-9][A-Z0-9./_-]{2,})\b", re.I)
DATE_LABEL_PATTERN = re.compile(r"\b(?:VALIDADE|VENC(?:IMENTO)?|VAL\.?|EXP(?:IRY|\.)?)\b", re.I)
MFG_LABEL_PATTERN = re.compile(r"\b(?:FABRICA(?:C|Ç)(?:A|Ã)O|FAB\.?|MFG|PRODU(?:C|Ç)(?:A|Ã)O)\b", re.I)
NOISE_PATTERN = re.compile(r"\b(?:MADERO|FORN|COD|QTDE|SEMANA|VALIDADE|VENCIMENTO|FABRICA|FAB|MFG|LOTE|LOT|PESO|PESO LIQ|CNPJ|SIF|ANVISA|CONSERVAR|TEMPERATURA|INGREDIENTES|RECEBIMENTO|APONT|DATA|DT)\b", re.I)
METADATA_LINE_PATTERN = re.compile(r"^\s*(?:UN(?:ID(?:ADE)?)?|QTDE|QUANT(?:IDADE)?|COD(?:IGO)?|CÓD(?:IGO)?|EAN|GTIN|SEMANA|DT\s+(?:RECEBIMENTO|APONT(?:AMENTO)?|FABRICA(?:C|Ç)(?:A|Ã)O)|DATA\s+(?:RECEBIMENTO|APONT(?:AMENTO)?))\s*[:#.-]", re.I)


class OCREngine(Protocol):
    def read(self, image: Image.Image) -> list[dict[str, Any]]: ...


@dataclass(frozen=True)
class OCRLine:
    text: str
    confidence: float


class PaddleOCREngine:
    """Lazy-loaded PaddleOCR 3.x adapter; model weights download on first inference."""

    def __init__(self) -> None:
        from paddleocr import PaddleOCR  # type: ignore[import-not-found]
        self._engine = PaddleOCR(
            lang="pt",
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
            engine="paddle",
        )

    def read(self, image: Image.Image) -> list[dict[str, Any]]:
        import numpy as np
        result = self._engine.predict(input=np.asarray(image.convert("RGB")))
        lines: list[dict[str, Any]] = []
        for page in result or []:
            payload = page.json if hasattr(page, "json") else page
            if callable(payload):
                payload = payload()
            if isinstance(payload, dict):
                payload = payload.get("res", payload)
            if not isinstance(payload, dict):
                continue
            texts = payload.get("rec_texts") or []
            scores = payload.get("rec_scores") or []
            for index, text in enumerate(texts):
                score = scores[index] if index < len(scores) else 0.0
                lines.append({"text": str(text), "confidence": float(score)})
        return lines


def decode_image(image_base64: str, mime_type: str) -> Image.Image:
    if mime_type.lower() not in ALLOWED_MIME_TYPES:
        raise ValueError("Formato de imagem não suportado.")
    try:
        raw = base64.b64decode(image_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Imagem inválida.") from exc
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("Imagem vazia ou maior que 12 MB.")
    try:
        # Inspect dimensions before decoding pixels to avoid oversized-image memory spikes.
        probe = Image.open(io.BytesIO(raw))
        probe.verify()
        image = Image.open(io.BytesIO(raw))
        width, height = image.size
        if width < 160 or height < 80:
            raise ValueError("Imagem muito pequena para leitura confiável.")
        if width * height > 24_000_000:
            raise ValueError("Resolução acima do limite de segurança.")
        from PIL import ImageOps
        image = ImageOps.exif_transpose(image).convert("RGB")
    except ValueError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Arquivo enviado não é uma imagem válida ou excede os limites de segurança.") from exc
    return image


def _normalise_date(value: str) -> str | None:
    value = value.strip().replace(".", "/").replace("-", "/")
    try:
        parts = value.split("/")
        if len(parts) != 3:
            return None
        if len(parts[0]) == 4:
            parsed = date(int(parts[0]), int(parts[1]), int(parts[2]))
        else:
            # Brazilian label convention: DD/MM/YYYY.
            parsed = date(int(parts[2]), int(parts[1]), int(parts[0]))
        return parsed.isoformat()
    except (ValueError, TypeError):
        return None


def _extract_labelled_date(lines: list[OCRLine], label_pattern: re.Pattern[str]) -> tuple[str | None, float]:
    candidates: list[tuple[str, float]] = []
    for index, line in enumerate(lines):
        if not label_pattern.search(line.text):
            continue
        # Date can be printed on the same line or the immediately following line.
        text = line.text
        score = line.confidence
        # Read the next line only when the label line itself has no date.
        if not DATE_PATTERN.search(text) and index + 1 < len(lines):
            next_text = lines[index + 1].text
            # Never borrow a date from the next field (e.g. VALIDADE followed by FABRICAÇÃO).
            has_other_date_label = (
                DATE_LABEL_PATTERN.search(next_text) is not None
                or MFG_LABEL_PATTERN.search(next_text) is not None
            )
            if not has_other_date_label:
                text += " " + next_text
                score = min(score, lines[index + 1].confidence)
        raw_dates = DATE_PATTERN.findall(text)
        for raw in raw_dates:
            normalised = _normalise_date(raw)
            if normalised:
                year = date.fromisoformat(normalised).year
                if 2000 <= year <= 9998:
                    candidates.append((normalised, score))
    unique = {value for value, _ in candidates}
    if len(unique) != 1:
        return None, 0.0
    value = next(iter(unique))
    confidence = min(score for candidate, score in candidates if candidate == value)
    # OCR confidence alone is not semantic certainty; cap automatic fill at 0.94.
    return value, round(min(confidence, 0.94), 4)


def extract_fields(raw_lines: list[dict[str, Any]]) -> dict[str, Any]:
    lines = [
        OCRLine(str(item.get("text", "")).strip(), max(0.0, min(1.0, float(item.get("confidence", 0) or 0))))
        for item in raw_lines
        if str(item.get("text", "")).strip()
    ]
    full_text = "\n".join(line.text for line in lines)
    mean_confidence = sum(line.confidence for line in lines) / len(lines) if lines else 0.0

    expiry, expiry_conf = _extract_labelled_date(lines, DATE_LABEL_PATTERN)
    manufacture, manufacture_conf = _extract_labelled_date(lines, MFG_LABEL_PATTERN)

    lot_candidates: list[tuple[str, float]] = []
    for line in lines:
        for match in LOT_PATTERN.finditer(line.text):
            lot_value = match.group(1) or match.group(2)
            lot_candidates.append((lot_value.strip(" .,:;"), line.confidence))
    lots = {value for value, _ in lot_candidates}
    lot = next(iter(lots)) if len(lots) == 1 else None
    lot_conf = min((score for value, score in lot_candidates if value == lot), default=0.0)

    product_candidates = [
        line for line in lines
        if len(line.text) >= 4
        and not DATE_PATTERN.search(line.text)
        and not NOISE_PATTERN.search(line.text)
        # Exclude metadata by prefix; keep real product suffixes such as UN, KG, CX and BD.
        and not METADATA_LINE_PATTERN.search(line.text)
        and not re.fullmatch(r"[\W\d_]+", line.text)
    ]
    product = product_candidates[0].text[:120] if product_candidates else None
    product_conf = min(product_candidates[0].confidence, 0.70) if product_candidates else 0.0

    # Explicitly labelled logistics fields; ambiguous/multiple values stay empty.
    def unique_label_value(pattern: re.Pattern[str]) -> str | None:
        values = [match.group(1).strip() for line in lines for match in [pattern.search(line.text)] if match]
        unique = list(dict.fromkeys(values))
        return unique[0] if len(unique) == 1 else None

    quantity_raw = unique_label_value(re.compile(r"\b(?:QTDE|QUANT(?:IDADE)?)\s*[:#]?\s*(\d+(?:[.,]\d+)?)", re.I))
    try:
        quantity = float(quantity_raw.replace(",", ".")) if quantity_raw else None
    except ValueError:
        quantity = None
    unit = unique_label_value(re.compile(r"^\s*UN(?:ID(?:ADE)?)?\s*[:#.-]\s*([A-Z]{1,5})\b", re.I))
    product_code = unique_label_value(re.compile(r"\b(?:COD(?:IGO)?|CÓD(?:IGO)?|EAN|GTIN)\s*[:#.-]*\s*(\d{6,20})\b", re.I))
    supplier = unique_label_value(re.compile(r"^\s*FORN(?:ECEDOR)?\s*[:#.-]\s*(.+?)\s*$", re.I))

    warnings: list[str] = []
    invalid_expiry_year = False
    for index, line in enumerate(lines):
        if not DATE_LABEL_PATTERN.search(line.text):
            continue
        date_text = line.text
        if not DATE_PATTERN.search(date_text) and index + 1 < len(lines):
            next_line = lines[index + 1].text
            if not DATE_LABEL_PATTERN.search(next_line) and not MFG_LABEL_PATTERN.search(next_line):
                date_text += " " + next_line
        for raw in DATE_PATTERN.findall(date_text):
            normalised = _normalise_date(raw)
            if normalised:
                year = date.fromisoformat(normalised).year
                if year < 2000 or year == 9999:
                    invalid_expiry_year = True
    if invalid_expiry_year:
        warnings.append("Ano da validade fora da faixa aceita (2000 a 9998); confira a etiqueta.")
    if not expiry:
        warnings.append("Validade não identificada com segurança; informe manualmente.")
    if len({value for value, _ in lot_candidates}) > 1:
        warnings.append("Mais de um possível lote encontrado; confirme manualmente.")
    if expiry and manufacture and manufacture > expiry:
        warnings.append("Fabricação posterior à validade; datas não foram aceitas.")
        expiry = manufacture = None
        expiry_conf = manufacture_conf = 0.0

    return {
        "product": product,
        "product_confidence": round(product_conf, 4),
        "quantity": quantity,
        "unit": unit,
        "product_code": product_code,
        "supplier": supplier,
        "lot": lot,
        "lot_confidence": round(lot_conf, 4),
        "manufacture_date": manufacture,
        "manufacture_confidence": manufacture_conf,
        "expiry_date": expiry,
        "expiry_confidence": expiry_conf,
        "confidence": round(mean_confidence, 4),
        "raw_text": full_text[:6000],
        "notes": " ".join(warnings),
        "agents": {
            "label_verifier": {"conflicts": warnings},
            "stock": {
                "duplicate_risk": "requires_catalog_check",
                "stock_note": "A IA não altera estoque nem cria lote automaticamente.",
                "suggested_checks": ["Conferir produto e lote com o cadastro da unidade."],
            },
            "expiry": {
                "urgency": "requires_date_confirmation",
                "expiry_note": "A classificação FEFO depende da data confirmada.",
                "recommended_action": "Confira a data na embalagem original.",
            },
        },
        "requires_human_confirmation": True,
        "engine": "paddleocr",
    }



def _normalise_catalog_text(value: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


def _apply_context_agents(result: dict[str, Any], existing_products: list[dict[str, str]] | None) -> None:
    """Add deterministic stock-catalog and expiry checks; never writes operational data."""
    agents = result.setdefault("agents", {})
    stock = agents.setdefault("stock", {})
    expiry = agents.setdefault("expiry", {})

    product = _normalise_catalog_text(result.get("product"))
    lot = _normalise_catalog_text(result.get("lot"))
    catalog = existing_products or []
    if not product or existing_products is None:
        stock.update({
            "duplicate_risk": "not_assessed",
            "stock_note": "Não foi possível comparar: produto não identificado ou catálogo indisponível.",
            "suggested_checks": ["Conferir produto e lote manualmente no estoque da unidade."],
        })
    else:
        matches = []
        for item in catalog[:150]:
            known_product = _normalise_catalog_text(item.get("product"))
            known_lot = _normalise_catalog_text(item.get("lot"))
            known_expiry = str(item.get("expiry_date") or "").strip()
            same_product = product == known_product
            same_lot = bool(lot and known_lot and lot == known_lot)
            same_expiry = bool(result.get("expiry_date") and known_expiry == result["expiry_date"])
            if same_product and (same_lot or same_expiry):
                matches.append(item)
        if matches:
            risk = "possible_duplicate"
            note = "Produto já aparece no catálogo com lote ou validade coincidente; confira antes de cadastrar."
        else:
            risk = "no_match_found"
            note = "Nenhuma correspondência exata de produto com lote/validade foi encontrada no catálogo enviado."
        stock.update({
            "duplicate_risk": risk,
            "stock_note": note,
            "suggested_checks": ["Confirmar se o lote já está cadastrado antes de criar novo registro."],
            "catalog_items_checked": min(len(catalog), 150),
        })

    expiry_date = result.get("expiry_date")
    if not expiry_date:
        expiry.update({
            "urgency": "requires_date_confirmation",
            "days_remaining": None,
            "expiry_note": "A validade não foi identificada com segurança.",
            "recommended_action": "Confira a data na embalagem original.",
        })
        return
    try:
        days = (date.fromisoformat(expiry_date) - date.today()).days
    except (TypeError, ValueError):
        expiry.update({
            "urgency": "requires_date_confirmation",
            "days_remaining": None,
            "expiry_note": "A data reconhecida não pôde ser validada.",
            "recommended_action": "Confira a data na embalagem original.",
        })
        return
    if days < 0:
        urgency, action = "expired", "Segregar o lote e seguir o procedimento da unidade."
    elif days <= 3:
        urgency, action = "critical_0_3_days", "Priorizar conferência imediata e aplicar FEFO."
    elif days <= 7:
        urgency, action = "warning_4_7_days", "Programar uso conforme FEFO e procedimento da unidade."
    elif days <= 30:
        urgency, action = "upcoming_8_30_days", "Acompanhar o lote no controle de validade."
    else:
        urgency, action = "ok_over_30_days", "Manter acompanhamento normal."
    expiry.update({
        "urgency": urgency,
        "days_remaining": days,
        "expiry_note": f"Validade reconhecida para {expiry_date}; classificação calculada a partir da data atual.",
        "recommended_action": action,
    })


def analyse_image(
    image_base64: str,
    mime_type: str,
    engine: OCREngine,
    enhanced_image_base64: str | None = None,
    existing_products: list[dict[str, str]] | None = None,
    decoded_original_image: Image.Image | None = None,
    decoded_enhanced_image: Image.Image | None = None,
) -> dict[str, Any]:
    started_at = perf_counter()
    timings: dict[str, float] = {}
    # The API may pass already-validated Pillow images so each upload is decoded
    # only once. Keep base64 inputs for backwards compatibility with unit tests.
    # The enhanced image is the default OCR input. Most clear labels need only
    # one model pass; the original is analyzed only when product or expiry is
    # missing/uncertain, preserving a conservative fallback for difficult photos.
    decode_started = perf_counter()
    primary_image = (
        decoded_enhanced_image if enhanced_image_base64 and decoded_enhanced_image is not None
        else decoded_original_image if not enhanced_image_base64 and decoded_original_image is not None
        else decode_image(enhanced_image_base64 or image_base64, mime_type)
    )
    timings["image_selection_ms"] = round((perf_counter() - decode_started) * 1000, 2)
    ocr_started = perf_counter()
    try:
        primary_lines = engine.read(primary_image)
    finally:
        primary_image.close()
    primary = extract_fields(primary_lines)
    del primary_lines
    timings["primary_ocr_ms"] = round((perf_counter() - ocr_started) * 1000, 2)
    needs_fallback = (
        not primary.get("product")
        or float(primary.get("product_confidence", 0)) < 0.65
        or not primary.get("expiry_date")
        or float(primary.get("expiry_confidence", 0)) < 0.90
    )
    if not enhanced_image_base64 or not needs_fallback:
        if enhanced_image_base64:
            primary["image_variants_compared"] = 1
        context_started = perf_counter()
        _apply_context_agents(primary, existing_products)
        timings["catalog_and_expiry_ms"] = round((perf_counter() - context_started) * 1000, 2)
        timings["total_analysis_ms"] = round((perf_counter() - started_at) * 1000, 2)
        primary["timings_ms"] = timings
        return primary

    fallback_decode_started = perf_counter()
    original_image = decoded_original_image or decode_image(image_base64, mime_type)
    timings["fallback_image_decode_ms"] = round((perf_counter() - fallback_decode_started) * 1000, 2)
    fallback_ocr_started = perf_counter()
    try:
        fallback_lines = engine.read(original_image)
    finally:
        original_image.close()
    original = extract_fields(fallback_lines)
    del fallback_lines
    timings["fallback_ocr_ms"] = round((perf_counter() - fallback_ocr_started) * 1000, 2)
    warnings = [value for value in [primary.get("notes"), original.get("notes")] if value]
    for field, confidence_field, threshold in [
        ("product", "product_confidence", 0.65),
        ("lot", "lot_confidence", 0.72),
        ("manufacture_date", "manufacture_confidence", 0.85),
        ("expiry_date", "expiry_confidence", 0.90),
    ]:
        left, right = primary.get(field), original.get(field)
        if left and right and left == right:
            primary[confidence_field] = round(min(
                float(primary.get(confidence_field, 0)),
                float(original.get(confidence_field, 0)),
            ), 4)
        elif left and right and left != right:
            primary[field] = None
            primary[confidence_field] = 0.0
            warnings.append(f"As duas leituras divergiram no campo {field}; confirme manualmente.")
        elif left or right:
            candidate = primary if left else original
            if float(candidate.get(confidence_field, 0)) >= threshold:
                primary[field] = candidate[field]
                primary[confidence_field] = candidate[confidence_field]
            else:
                primary[field] = None
                primary[confidence_field] = 0.0

    primary["confidence"] = round(min(
        float(primary.get("confidence", 0)),
        float(original.get("confidence", 0)),
    ), 4)
    primary["notes"] = " ".join(dict.fromkeys(warnings))
    primary["agents"]["label_verifier"]["conflicts"] = list(dict.fromkeys(
        primary["agents"]["label_verifier"].get("conflicts", [])
        + original["agents"]["label_verifier"].get("conflicts", [])
        + [w for w in warnings if "divergiram" in w]
    ))
    primary["requires_human_confirmation"] = True
    primary["image_variants_compared"] = 2
    context_started = perf_counter()
    _apply_context_agents(primary, existing_products)
    timings["catalog_and_expiry_ms"] = round((perf_counter() - context_started) * 1000, 2)
    timings["total_analysis_ms"] = round((perf_counter() - started_at) * 1000, 2)
    primary["timings_ms"] = timings
    return primary

