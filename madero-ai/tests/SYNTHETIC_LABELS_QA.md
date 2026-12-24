# Etiquetas sintéticas de QA — 2.000 casos

Gerador: `python -m tests.generate_synthetic_labels`

O gerador cria `tests/fixtures/synthetic_labels_2000.jsonl` com 2.000 etiquetas fictícias marcadas como QA-SIMULADA. A distribuição esperada é 1.600 casos com validade legível, 200 com validade conflitante e 200 com data corrompida. Os 400 casos ambíguos devem permanecer sem validade automática e seguir para conferência manual.

**Segurança e escopo:** fixtures sintéticas, sem escrita no estoque. Os testes medem extração determinística de texto OCR já fornecido; não medem o reconhecimento de fotografias pelo PaddleOCR. 100% de aprovação significa apenas que todas as expectativas desta bateria sintética passaram, não que o OCR tenha 100% de precisão no mundo real.
