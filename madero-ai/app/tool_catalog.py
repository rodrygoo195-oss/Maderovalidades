"""Allowlisted, read-only tool metadata for the Madero AI gateway.

This catalog is not an authorization boundary. The gateway must authenticate the
JWT, verify an active store membership, enforce role permissions, and load
store-scoped records before invoking any operation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class ToolSpec:
    name: str
    intent: str
    description: str
    required_inputs: tuple[str, ...]
    writes_data: bool = False
    requires_human_approval: bool = False


TOOLS: Final[dict[str, ToolSpec]] = {
    "classify_expiry": ToolSpec(
        name="classify_expiry",
        intent="expiry.classify",
        description="Classifica uma validade informada usando uma data ISO.",
        required_inputs=("expiry_date",),
    ),
    "find_possible_duplicates": ToolSpec(
        name="find_possible_duplicates",
        intent="inventory.find_duplicate",
        description="Procura correspondência exata normalizada de produto e lote no catálogo da unidade.",
        required_inputs=("product", "lot", "catalog"),
    ),
    "compare_inventory": ToolSpec(
        name="compare_inventory",
        intent="inventory.compare_count",
        description="Calcula divergência entre quantidade esperada e contada.",
        required_inputs=("expected", "counted"),
    ),
    "summarize_waste": ToolSpec(
        name="summarize_waste",
        intent="waste.summarize",
        description="Agrupa quantidade e custo de desperdício por motivo.",
        required_inputs=("records",),
    ),
}

# Only explicit, deterministic intent identifiers are accepted. No free-form
# SQL, dynamic imports, arbitrary function names, or inferred write actions.
INTENT_TO_TOOL: Final[dict[str, str]] = {
    spec.intent: spec.name for spec in TOOLS.values()
}


def get_tool(name: str) -> ToolSpec | None:
    """Return metadata only for a known allowlisted tool."""
    return TOOLS.get(name)


def resolve_intent(intent: str) -> ToolSpec | None:
    """Resolve an exact intent identifier; unknown/ambiguous intents abstain."""
    tool_name = INTENT_TO_TOOL.get(intent)
    return TOOLS.get(tool_name) if tool_name else None


def validate_tool_inputs(name: str, inputs: object) -> dict:
    """Validate the outer input shape and required keys without executing."""
    spec = get_tool(name)
    if spec is None:
        raise ValueError("Ferramenta não permitida.")
    if not isinstance(inputs, dict):
        raise ValueError("Os parâmetros da ferramenta devem ser um objeto.")
    missing = [key for key in spec.required_inputs if key not in inputs]
    if missing:
        raise ValueError("Parâmetros obrigatórios ausentes: " + ", ".join(missing))
    return dict(inputs)
