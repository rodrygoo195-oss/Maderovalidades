# OCR Básico Assistido — Plano de QA

## Objetivo
Entregar leitura determinística e assistida de etiquetas. O OCR apenas transcreve; regras locais extraem campos. Nenhum dado é salvo automaticamente.

## Campos
- Produto: texto da linha de descrição, sem confundir marca, fornecedor, código ou metadados.
- Lote: somente valor associado ao rótulo LOTE/LOT.
- Validade: somente data associada a VALIDADE/VENCIMENTO. Datas de fabricação, recebimento e apontamento nunca substituem validade.
- Código: quando disponível, usar como chave preferencial para consulta do catálogo central.
- Quantidade/unidade: apresentar para conferência; não inferir se ausentes.

## Política de segurança
- Data/lote ambíguos ou divergentes: retornar campo vazio e pedir conferência.
- Não corrigir automaticamente dígitos parecidos (3/5, 1/7, 0/8).
- Exigir confirmação humana antes de salvar.
- O leitor não grava estoque, lote ou inventário.
- Não usar confiança geral para substituir confiança específica de cada campo.

## Casos reais recebidos em 24/12/2026
1. Alface americana 5 KG - CX
   - Lote impresso: 151226-1T
   - Validade impressa: 24/11/2027
   - Código impresso: 10602138000400
2. Pão brioche cortado 75 UN - CX
   - Lote impresso: 24273801001
   - Validade impressa: 16/03/2027
   - Código impresso: 10401240008600

As fotos são difíceis: perspectiva/inclinação, baixo contraste e caracteres pequenos. OCR de referência local confundiu dígitos nas datas. Por isso estes campos são casos de regressão, não prova de que o serviço remoto já os reconheça.

## Critérios de aceite
- 100% de bloqueio de datas sem rótulo explícito.
- 100% de bloqueio quando fabricação/recebimento é confundido com validade.
- Divergência entre leituras deve deixar o campo vazio.
- Nenhum lançamento automático.
- Testar no mínimo 20 etiquetas reais de diferentes fornecedores antes de habilitar como fluxo padrão.
