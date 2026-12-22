"""Deterministic operational tools for Madero AI.

These pure functions do not access the database and never write operational data.
Callers must load unit-scoped data through the authenticated application layer.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any


def _normalise(value: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


def classify_expiry(expiry_date: str, as_of: date | None = None) -> dict[str, Any]:
    """Classify an ISO date without guessing or silently accepting invalid dates."""
    try:
        parsed = date.fromisoformat(expiry_date)
    except (TypeError, ValueError) as exc:
        raise ValueError("expiry_date deve estar no formato AAAA-MM-DD.") from exc
    today = as_of or date.today()
    days = (parsed - today).days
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
    return {"expiry_date": parsed.isoformat(), "days_remaining": days,
            "urgency": urgency, "recommended_action": action}


def find_possible_duplicates(
    product: str, lot: str | None, catalog: list[dict[str, Any]], limit: int = 150
) -> dict[str, Any]:
    """Find exact normalized product+lot matches in a caller-supplied unit catalog."""
    if not isinstance(catalog, list) or len(catalog) > limit:
        raise ValueError(f"catalog deve ser uma lista com no máximo {limit} itens.")
    product_key, lot_key = _normalise(product), _normalise(lot)
    if not product_key or not lot_key:
        return {"status": "not_assessed", "matches": [], "items_checked": 0}
    matches = []
    for item in catalog:
        if not isinstance(item, dict):
            raise ValueError("Cada item do catálogo deve ser um objeto.")
        if _normalise(item.get("product")) == product_key and _normalise(item.get("lot")) == lot_key:
            matches.append({"product": item.get("product"), "lot": item.get("lot"),
                            "expiry_date": item.get("expiry_date")})
    return {"status": "possible_duplicate" if matches else "no_match_found",
            "matches": matches, "items_checked": len(catalog)}


def compare_inventory(expected: Any, counted: Any) -> dict[str, Any]:
    """Compare non-negative quantities; zero expected is handled without division."""
    try:
        expected_qty, counted_qty = Decimal(str(expected)), Decimal(str(counted))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("As quantidades devem ser números válidos.") from exc
    if not expected_qty.is_finite() or not counted_qty.is_finite() or expected_qty < 0 or counted_qty < 0:
        raise ValueError("As quantidades devem ser finitas e não negativas.")
    variance = counted_qty - expected_qty
    percentage = None if expected_qty == 0 else (variance / expected_qty * 100)
    return {"expected": str(expected_qty), "counted": str(counted_qty),
            "variance": str(variance),
            "variance_percent": None if percentage is None else str(percentage.quantize(Decimal("0.01"))),
            "status": "balanced" if variance == 0 else ("surplus" if variance > 0 else "shortage")}


def summarize_waste(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate waste quantity and cost by reason; input must already be unit-scoped."""
    if not isinstance(records, list) or len(records) > 5000:
        raise ValueError("records deve ser uma lista com no máximo 5000 itens.")
    totals: dict[str, dict[str, Decimal]] = {}
    for item in records:
        if not isinstance(item, dict):
            raise ValueError("Cada registro de desperdício deve ser um objeto.")
        reason = str(item.get("reason") or "").strip()
        if not reason:
            raise ValueError("Todo registro precisa informar o motivo do desperdício.")
        try:
            quantity, cost = Decimal(str(item.get("quantity"))), Decimal(str(item.get("cost")))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValueError("Quantidade e custo devem ser números válidos.") from exc
        if not quantity.is_finite() or not cost.is_finite() or quantity < 0 or cost < 0:
            raise ValueError("Quantidade e custo devem ser finitos e não negativos.")
        bucket = totals.setdefault(reason, {"quantity": Decimal("0"), "cost": Decimal("0")})
        bucket["quantity"] += quantity
        bucket["cost"] += cost
    by_reason = [{"reason": reason, "quantity": str(values["quantity"]),
                  "cost": str(values["cost"])}
                 for reason, values in sorted(totals.items())]
    return {"records_analysed": len(records),
            "total_quantity": str(sum((v["quantity"] for v in totals.values()), Decimal("0"))),
            "total_cost": str(sum((v["cost"] for v in totals.values()), Decimal("0"))),
            "by_reason": by_reason}
