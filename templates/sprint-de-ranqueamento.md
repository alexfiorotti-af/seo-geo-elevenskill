# Sprint de ranqueamento: [consulta-alvo] → [página]

Um sprint = uma página × uma consulta-alvo (mais as consultas da mesma intenção).
Método: `references/14-ranqueamento.md`. Não mexa na página entre a publicação e a medição.

## Identificação
- **Site:**
- **Página (URL):**
- **Consulta-alvo:**
- **Consultas da mesma intenção:**
- **Prioridade de negócio (alta/média/baixa) e por quê:**
- **Responsável:**

## Linha de base (antes de mexer)
| Data da coleta | Janela (AAAA-MM-DD a AAAA-MM-DD) | Posição | Impressões | Cliques | CTR | Página que aparece |
|---|---|---|---|---|---|---|
| | | | | | | |

Saída do `rank_plan.py` usada (arquivo em `relatorios/`):
Volume de busca da consulta (ferramenta e data), se a posição for maior que 20:

## Diagnóstico (pare na primeira resposta "não")
| # | Pergunta | Resposta | Evidência (script, URL, trecho) |
|---|---|---|---|
| 1 | Indexada e com conteúdo no HTML? | | |
| 2 | É a página certa para a consulta? | | |
| 3 | Só uma página disputa a consulta? | | |
| 4 | Tipo de página igual ao da SERP? | | |
| 5 | Cobre o que o topo cobre? | | |
| 6 | Tem ganho de informação? | | |
| 7 | Recebe 3+ links contextuais de páginas fortes? | | |
| 8 | Autoridade da página comparável à do topo? | | |

**Gargalo (uma frase):**

**Ganho de informação (o que esta página terá que nenhuma do topo tem):**

## Mudanças
| Data | O que mudou (só o que ataca o gargalo) | Onde (URL/arquivo/commit) |
|---|---|---|
| | | |

- [ ] Links internos adicionados (páginas doadoras e âncoras):
- [ ] Sitemap com `lastmod` real, IndexNow enviado, indexação pedida uma vez
- [ ] Data da próxima medição (3 a 4 semanas depois da publicação):

## Medição
| Data | Janela | Posição | Impressões | Cliques | CTR | Core/spam update na janela? |
|---|---|---|---|---|---|---|
| | | | | | | |

Leitura do `rank_plan.py --anterior` (demanda × posição × CTR na mesma posição):

## Decisão
- [ ] Subiu: próxima alavanca (normalmente links internos → autoridade da página)
- [ ] Não subiu na 1ª rodada: segunda rodada de conteúdo com o que o diagnóstico ainda aponta
- [ ] Não subiu em 2 rodadas: parar de editar; o limite é intenção (tipo de página) ou autoridade
- [ ] Trocar de estratégia: página dedicada nova / consolidar com outra página

**Próximo passo e data:**
