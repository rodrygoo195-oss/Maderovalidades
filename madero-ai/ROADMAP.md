# Madero AI — roadmap de construção

## Objetivo
Construir uma inteligência operacional própria para apoiar as unidades Madero Control, priorizando precisão, rastreabilidade, privacidade e custo zero de licença/API na primeira fase.

## Princípios obrigatórios
- O sistema deve funcionar sem API paga de LLM na primeira versão.
- Modelos locais/open-source e regras determinísticas são preferidos; qualquer serviço externo precisa ser opcional, substituível e aprovado antes de gerar custo.
- Nenhuma sugestão da IA grava, altera ou exclui dados operacionais sem confirmação explícita de um usuário autorizado.
- Toda consulta e ação deve respeitar unidade, vínculo ativo e permissões no servidor.
- Coordenadores podem consultar indicadores, mas não alterá-los.
- Dados operacionais permanecem centralizados no Supabase e sincronizados entre dispositivos autorizados.
- Não registrar tokens, segredos, imagens confidenciais ou dados pessoais nos logs.
- Falhas do modelo não podem impedir o fluxo manual existente.

## Arquitetura-alvo
1. **Madero AI Gateway**: camada de orquestração autenticada; valida JWT, vínculo ativo à unidade, escopo da ação e limites.
2. **Ferramentas determinísticas**: cálculos, regras de validade, reconciliação, limites e validações implementados em código testável.
3. **Modelos locais opcionais**: OCR para etiquetas e, em fases posteriores, modelos compactos para classificação/extração. Sem dependência obrigatória de provedor pago.
4. **Supabase**: fonte central dos dados; RLS e permissões existentes continuam sendo a autoridade. A IA recebe apenas o mínimo necessário.
5. **Aprovação humana**: propostas estruturadas, com justificativa e origem dos dados; gravação só ocorre por ação separada e autorizada.
6. **Auditoria**: registrar usuário, unidade, ferramenta, resultado, aprovação e referência dos dados, sem armazenar segredos.

## Fases de implementação

### Fase 0 — Base segura (parcialmente concluída)
- [x] API privada e OCR conservador de etiquetas.
- [x] Proxy Supabase existente para OCR com autenticação e validação de unidade (ainda sem implantação/configuração de host e secrets).
- [x] Testes automatizados, imagem limitada e tratamento de ambiguidades.
- [ ] Hospedagem HTTPS, secrets e piloto com imagens reais autorizadas.

### Fase 1 — Núcleo sem LLM pago
- [x] Catálogo de ferramentas tipadas e lista de ações permitidas (somente leitura; intenções exatas; sem SQL livre).
- [x] Motor de regras determinísticas para validade, duplicidade, estoque e desperdício.
- [x] Edge Function Supabase `madero-ai-tools` implantada com `verify_jwt=true`.
- [x] RLS e privilégio SELECT somente para leitura de lotes da unidade autorizada; nenhum privilégio de INSERT/UPDATE/DELETE concedido.
- [ ] Testes de autorização e isolamento por unidade com contas de teste reais.
- [x] Conectar a interface do app ao gateway com a sessão autenticada (aba Madero AI; chamadas via sessão Supabase; quatro ferramentas somente leitura).
- [ ] Ligar desperdício à tabela operacional correta após confirmar seu schema e permissões.
- [ ] Respostas padronizadas com fatos, cálculos, fontes e incertezas.
- [ ] Interface de aprovação humana.

### Fase 2 — Assistente operacional
- Consultas em linguagem natural convertidas em intenções estruturadas.
- Relatórios e explicações usando somente consultas autorizadas.
- Respostas com período, unidade, filtros e origem dos números.
- Sem SQL livre gerado pelo modelo e sem execução arbitrária de comandos.

### Fase 3 — Módulos operacionais
- Estoque e divergências.
- Validades e alertas.
- Desperdício e motivos.
- Recebimento e conferência.
- Indicadores e relatórios gerenciais.
- Cada módulo passa por testes próprios e revisão das permissões antes de integração.

### Fase 4 — Modelos adicionais
- Avaliar modelo local/open-source para interpretação de linguagem e classificação.
- Benchmark com perguntas reais anonimizadas e gabarito revisado.
- Medir precisão, latência, memória, custo total e taxa de abstenção.
- Integração com API comercial somente se houver aprovação explícita de orçamento; manter fallback sem provedor.

### Fase 5 — Piloto e produção
- Hospedagem HTTPS adequada, sem cobrança não autorizada.
- Testes integrados em unidade de homologação.
- Piloto com dados e imagens autorizados.
- Monitoramento, plano de rollback e aprovação do responsável antes de qualquer implantação produtiva.

## Critérios de qualidade
- Zero acesso cruzado entre unidades nos testes.
- Zero gravação sem aprovação explícita.
- Zero permissão de edição de indicadores para coordenadores.
- Toda resposta numérica deve indicar período, unidade, filtros e fonte.
- Casos ambíguos devem pedir revisão ou se abster; nunca inventar dados.
- A suíte automatizada deve passar antes de cada marco.
- Precisão de OCR deve ser medida em conjunto real rotulado; testes sintéticos não contam como validação operacional.

## Fora do escopo automático
- Criar contas em provedores, inserir dados de identidade/cartão, ativar serviços pagos ou aceitar upgrades.
- Implantar alterações de banco/produção sem revisão de segurança e plano de rollback.
- Enviar mensagens externas ou alterar registros operacionais sem autorização específica.
