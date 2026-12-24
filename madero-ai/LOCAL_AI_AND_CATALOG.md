# IA local e catálogo de produtos — Madero Control

## O que foi implementado

- O PaddleOCR continua responsável por transcrever a etiqueta e extrair somente campos identificados por rótulos.
- A identificação do produto compara código e nome OCR com candidatos do catálogo recebidos pelo serviço privado.
- Se a correspondência determinística não for segura, pode consultar um modelo local compatível com a API Ollama.
- A resposta do modelo nunca cria produto: SKU e nome precisam corresponder exatamente a um candidato do catálogo fornecido pelo servidor.
- Se o modelo não estiver configurado, indisponível ou não atingir confiança mínima, o resultado fica como revisão humana.
- O agrupamento usa produto + unidade exatamente igual; não converte CX em UN nem KG em G. Quantidades são somadas no resumo, mas cada lote, fabricação e validade permanece em sua própria linha.
- A fila de etiquetas no app só mantém dados temporariamente. Nada é gravado até o usuário clicar em “Confirmar e registrar lotes separados”.

## Modelo local recomendado para avaliação

Primeiro candidato: `qwen2.5:1.5b` em quantização Q4, servido por Ollama. É pequeno o bastante para iniciar um teste CPU; a qualidade precisa ser medida com etiquetas reais antes de habilitar como padrão. Para servidor com pelo menos 8 GB de RAM disponível para inferência, comparar também `qwen2.5:3b` Q4. PaddleOCR e o modelo de linguagem compartilham memória, portanto medir pico de RAM, latência e concorrência no Railway.

O modelo recebe somente texto OCR e uma lista limitada de produtos candidatos, nunca a fotografia. Sua função é escolher um candidato, não ler datas nem substituir a conferência determinística.

## Configuração opcional no serviço Railway

- `MADERO_LOCAL_AI_URL`: URL interna do serviço Ollama, por exemplo `http://ollama.railway.internal:11434`.
- `MADERO_LOCAL_AI_MODEL`: nome do modelo instalado, padrão `qwen2.5:1.5b`.

No serviço Ollama, baixar o modelo escolhido antes do piloto. Não expor a porta Ollama à internet pública; permitir acesso somente pela rede privada do Railway. Não colocar URL, credenciais ou segredos no app.

Sem essas variáveis, o serviço usa correspondência determinística e encaminha os casos incertos para revisão humana. Isso evita dependência de API paga, mas não significa que o modelo local já esteja instalado ou ativo.

## Fonte do catálogo e limitação atual

A Edge Function deixou de aceitar catálogo enviado pelo navegador e passou a consultar, com o JWT do usuário, o snapshot central da unidade em `mc_operational_state` (módulos `batches` e `inventory`). A consulta é somente leitura e respeita RLS.

O banco atual ainda não possui uma tabela mestre dedicada de produtos. Se os módulos de lotes e inventário da unidade estiverem vazios, a identificação retorna `catalog_empty` e exige revisão. A planilha `mata 21.12.xlsx` deve ser validada como fonte oficial e ter o escopo por unidade confirmado antes de importar seus produtos para uma tabela central.

## Critérios de aceite antes de produção

1. Configurar Ollama privado e medir uso de memória/CPU com PaddleOCR ativo.
2. Testar no mínimo 20 etiquetas reais de fornecedores diferentes e comparar OCR, SKU sugerido e dados confirmados.
3. Confirmar que itens de outra unidade nunca entram nos candidatos.
4. Testar produtos iguais em KG e CX: não podem ser somados juntos.
5. Testar dois lotes do mesmo produto/unidade: resumo soma quantidades, mas cada lote e suas datas são gravados separadamente somente após confirmação.
6. Validar Android/câmera e fluxo de confirmação no dispositivo.

## Custo unitário médio por produto

No recebimento, o campo financeiro representa o **valor total pago pelo lote**, não o custo unitário. O sistema calcula o custo unitário daquela compra dividindo o total pela quantidade recebida. Exemplo: R$ 80,00 / 20 unidades = R$ 4,00 por unidade.

O cadastro de custo do produto usa **média ponderada** por SKU e unidade: soma dos valores totais das entradas dividida pela soma das quantidades recebidas. Unidades diferentes (por exemplo, KG e UN) permanecem em cadastros de custo separados; não há conversão implícita. Cada entrada mantém seu valor total, quantidade e custo unitário históricos. O desperdício consulta o custo médio atualizado do produto na unidade ativa.

Dados antigos sem quantidade ou valor total confiável não entram na média; se não houver entradas suficientes, o custo exige conferência manual. A planilha mata 21.12.xlsx não será importada até confirmar a semântica das colunas de quantidade e custo.