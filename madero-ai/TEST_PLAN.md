# Madero AI — plano de validação para testes controlados

Este plano prepara a validação funcional e operacional. Os testes automatizados do repositório não substituem a validação com embalagens reais.

## 1. Pré-requisitos para o teste integrado

- [ ] Serviço privado de OCR publicado em HTTPS, sem acesso público direto ao cliente.
- [ ] Segredo forte `MADERO_AI_API_KEY` configurado no serviço.
- [ ] Segredos `MADERO_AI_URL` e `MADERO_AI_API_KEY` configurados na Edge Function.
- [ ] Edge Function `read-label` implantada com verificação JWT habilitada.
- [ ] Usuário autenticado com vínculo ativo à unidade de teste.
- [ ] Uma unidade de homologação e um catálogo de produtos/lotes de teste.
- [ ] Confirmar que nenhum teste usará ou alterará lotes reais de produção.

## 2. Matriz de imagens

Criar um conjunto controlado de pelo menos 50 imagens, sem dados pessoais e com autorização para uso. Guardar as imagens fora do repositório e registrar o gabarito em local restrito.

| Grupo | Quantidade mínima | Variações |
|---|---:|---|
| Etiqueta nítida | 10 | Texto impresso, boa iluminação |
| Rotação / ângulo | 10 | Inclinação leve e foto de lado |
| Reflexo / brilho | 10 | Plástico, flash e superfícies brilhantes |
| Baixa qualidade | 10 | Pouca luz, impressão fraca, foco ruim |
| Casos ambíguos | 10 | Mais de uma data, lote ausente, rótulos próximos |

Para cada imagem, anotar manualmente: produto, lote, fabricação, validade e campos ausentes. Não inserir imagens confidenciais no GitHub.

## 3. Casos funcionais

- [ ] Reconhecer validade explicitamente rotulada.
- [ ] Reconhecer fabricação sem confundi-la com validade.
- [ ] Reconhecer lote quando houver rótulo explícito.
- [ ] Não inventar produto, lote ou data ausentes.
- [ ] Rejeitar datas impossíveis, conflitantes ou ambíguas.
- [ ] Comparar original e imagem melhorada; divergências devem exigir revisão.
- [ ] Detectar possível duplicidade apenas quando produto + lote ou validade coincidirem.
- [ ] Classificar validade vencida, crítica (0–3 dias), alerta (4–7), próxima (8–30) e normal (>30).
- [ ] Exibir as observações de estoque e validade na interface.
- [ ] Exigir confirmação humana antes de qualquer gravação.

## 4. Segurança e permissões

- [ ] Sem JWT: negar acesso.
- [ ] JWT inválido/expirado: negar acesso.
- [ ] Usuário sem vínculo ativo com a unidade: negar acesso.
- [ ] Usuário com vínculo a outra unidade: negar acesso à unidade de teste.
- [ ] Usuário autorizado: permitir análise.
- [ ] Chave interna incorreta: serviço privado deve negar acesso.
- [ ] Segredos nunca aparecem no navegador, logs, resposta ou APK.
- [ ] Catálogo acima do limite e formatos de imagem não suportados devem ser rejeitados.
- [ ] A função não deve gravar nem alterar estoque, lotes ou indicadores.

## 5. Critérios para aprovar o piloto

Metas iniciais propostas para o piloto, a confirmar com o responsável operacional:

- Datas de validade: pelo menos 98% de correspondência exata nas imagens legíveis.
- Lotes: pelo menos 95% de correspondência exata nas imagens legíveis.
- Falsos preenchimentos de data: zero no conjunto de validação.
- Casos ilegíveis/ambíguos: encaminhados para revisão manual, sem adivinhação.
- 100% dos testes de permissão e isolamento entre unidades aprovados.
- Nenhuma gravação automática pelo OCR.

Se as metas não forem atingidas, manter o preenchimento manual e ajustar o modelo/regras antes de ampliar o piloto.

## 6. Registro de cada execução

Registrar versão/commit, unidade de homologação, data, quantidade de imagens, resultados por campo, falsos positivos, casos recusados, erros de API e aprovador. Não registrar tokens, chaves, imagens privadas ou dados pessoais nos logs.

## 7. Situação atual

A base OCR, a API privada, o proxy de autenticação e os testes automatizados estão no branch de desenvolvimento. O piloto integrado ainda depende de hospedagem HTTPS, configuração dos segredos e implantação da Edge Function. O conjunto de 50 imagens reais ainda precisa ser fornecido/curado e validado pelo responsável da operação.
