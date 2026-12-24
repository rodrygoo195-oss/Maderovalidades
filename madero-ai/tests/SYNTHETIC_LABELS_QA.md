# Etiquetas sintéticas de QA — 1.000 casos

Gerador: `python -m tests.generate_synthetic_labels`

O gerador cria `tests/fixtures/synthetic_labels_1000.jsonl` com 1.000 etiquetas
100% fictícias, marcadas como QA-SIMULADA. Varia produto, lote, datas e confiança
de OCR. 800 casos têm campos legíveis; 100 têm validade conflitante; 100 têm
data corrompida simulando erro de OCR. Os 200 casos ambíguos devem ser enviados
para conferência manual.

**Segurança:** estes dados são apenas fixtures de teste. Não representam
fornecedores, lotes ou datas reais e nunca devem ser importados para o estoque.
Os testes exercitam a extração de texto já reconhecido; não medem a taxa de
acerto do PaddleOCR em fotografias.
