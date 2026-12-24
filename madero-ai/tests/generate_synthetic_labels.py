"""Generate 1,000 deterministic, synthetic OCR label cases for QA.

All records are fictitious and marked QA-SIMULADA. They are not supplier labels
and must never be imported into operational stock.
"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

PRODUCTS = [
    "ALFACE AMERICANA 5 KG - CX", "PAO BRIOCHE CORTADO 75 UN - CX",
    "HAMBURGUER 180 G - CX", "QUEIJO CHEDDAR FATIADO - CX",
    "TOMATE - KG", "CEBOLA ROXA - KG", "BACON FATIADO - CX",
    "MOLHO ESPECIAL - UN", "BATATA CONGELADA - CX", "PEITO DE FRANGO - KG",
    "ALHO DESCASCADO - KG", "MAIONESE - BD", "KETCHUP - BD",
    "MOSTARDA - BD", "ALFACE CRESPA - UN", "PICLES FATIADO - BD",
    "PÃO AUSTRALIANO - CX", "CARNE DESFIADA - KG", "CREME DE LEITE - CX",
    "CHOCOLATE - KG",
]


def build_cases(count: int = 1000, seed: int = 20261224) -> list[dict]:
    rng = random.Random(seed)
    start = date(2027, 1, 1)
    cases = []
    for index in range(count):
        product = PRODUCTS[index % len(PRODUCTS)]
        expiry = start + timedelta(days=rng.randint(1, 1200))
        manufacture = expiry - timedelta(days=rng.randint(5, 90))
        lot = f"QA{index:06d}{rng.choice('ABCDEFGHJKLMNPQRSTUVWXYZ')}"
        lines = [
            {"text": "QA-SIMULADA - NAO USAR EM ESTOQUE", "confidence": 0.99},
            {"text": f"LOTE: {lot}", "confidence": rng.uniform(0.80, 0.99)},
            {"text": f"DATA FABRICACAO: {manufacture:%d/%m/%Y}", "confidence": 0.98},
            {"text": f"VALIDADE: {expiry:%d/%m/%Y}", "confidence": rng.uniform(0.80, 0.99)},
            {"text": "QTDE: 1,0000", "confidence": 0.98},
            {"text": "UN: CX", "confidence": 0.98},
            {"text": f"COD.: {10000000000000 + index}", "confidence": 0.98},
            {"text": product, "confidence": rng.uniform(0.80, 0.99)},
            {"text": f"DT RECEBIMENTO: {manufacture:%d/%m/%Y}", "confidence": 0.98},
        ]
        # 10% contain a second conflicting expiry candidate; safe result is null.
        conflict = index % 10 == 0
        if conflict:
            other = expiry + timedelta(days=1)
            lines.insert(5, {"text": f"DATA VALIDADE: {other:%d/%m/%Y}", "confidence": 0.97})
        # 10% contain an OCR-corrupted date token; safe result is null.
        corrupted = index % 10 == 1
        if corrupted:
            for line in lines:
                if line["text"].startswith("VALIDADE:"):
                    line["text"] = line["text"].replace("/", "O", 1)
                    break
        cases.append({
            "id": f"QA-{index + 1:04d}",
            "synthetic": True,
            "expected_expiry": None if conflict or corrupted else expiry.isoformat(),
            "expected_lot": lot,
            "expected_product": product,
            "expected_status": "manual_review" if conflict or corrupted else "parsed",
            "lines": lines,
        })
    return cases


if __name__ == "__main__":
    output = Path(__file__).with_name("fixtures")
    output.mkdir(exist_ok=True)
    cases = build_cases()
    target = output / "synthetic_labels_1000.jsonl"
    target.write_text("".join(json.dumps(case, ensure_ascii=False) + "\n" for case in cases), encoding="utf-8")
    print(f"{len(cases)} etiquetas sintéticas QA gravadas em {target}")
