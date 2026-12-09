# Motor de ranqueamento: subir uma página da posição 85 para a primeira página (modo J)

Os 11 pilares deixam o site **elegível**: rastreável, indexável, rápido, bem marcado e confiável.
Este módulo é o passo seguinte: escolher a página, descobrir **por que ela está onde está** e fazer
o trabalho que fecha a distância para quem está acima, em ciclos medidos.

Leia junto: pilar 9 (`06-palavras-chave-conteudo.md`), pilar 10b (`10-autoridade-links-mencoes.md`)
e pilar 11 (`08-medicao-governanca.md`).

## 1. A verdade antes de prometer

- **Posição é relativa.** Subir significa ficar melhor que as páginas que estão acima *para aquela
  consulta*. Ninguém controla o ranqueamento; a skill controla o que está ao alcance: página certa,
  intenção certa, cobertura, experiência, links internos e autoridade conquistada.
- **Posição 85 quase nunca é problema de detalhe.** Uma página no fim da 9ª página costuma ser a
  página errada para a consulta, o tipo de página errado, um site sem autoridade no tema ou uma
  consulta que a página só menciona. Ajuste de title não resolve; reposicionamento resolve.
- **Prazos realistas.** Mudança em página que já ranqueia entre 4 e 20: semanas. Reforma ou página
  nova (21 a 100): meses, porque o Google precisa reprocessar a página, o cluster e os links.
  Consulta competitiva com concorrentes de muita autoridade: trimestres, e depende de links.
- **Nunca garanta posição a cliente.** Garanta o processo, as entregas e a medição. Quem vende
  "1º lugar garantido" vende risco (pilar 11, políticas de spam).

## 2. Ler a posição certa

- Use **consulta + página** do Search Console (não só a aba Consultas). Sem a página, você não
  sabe se é a página certa que aparece.
- Posição média é média de todas as exibições: uma consulta em 85 com picos em 30 está mais perto
  do que parece. Olhe a série no tempo antes de concluir.
- **Acima da posição 20 as impressões não medem a demanda**: quase ninguém vê a página 3 em diante.
  Para estimar o que a consulta vale, use volume de busca de ferramenta (`rank_plan.py --volume`).
- **Não compare impressões, CTR e posição atravessando 27/04/2026.** Um erro de registro fez o
  Search Console informar impressões erradas de 13/05/2025 a 27/04/2026 (cliques não foram
  afetados). Compare cliques ou mantenha as duas janelas do mesmo lado da data.
- **Não julgue durante uma core update.** Rollouts levam cerca de duas semanas; uma janela que cruza
  a atualização mistura o efeito do seu trabalho com o do algoritmo. `rank_plan.py --janela`
  avisa quando isso acontece (lista em `data/atualizacoes-google.json`).

## 3. Diagnóstico: por que a página está aqui (8 perguntas, nesta ordem)

Pare na primeira resposta "não": ela é o gargalo. Trabalhar as de baixo antes de resolver a de
cima desperdiça esforço.

| # | Pergunta | Como verificar | Se "não" |
|---|---|---|---|
| 1 | A página está indexada e o conteúdo está no HTML? | Inspeção de URL no Search Console; `audit_page.py`, `check_server.py` (2 MB), `check_agents.py` | Pilares 2 a 5 primeiro. Nada abaixo funciona sem isso |
| 2 | É a página certa que aparece para a consulta? | `rank_plan.py --mapa` ("página errada ranqueando") | Reforce a página certa com links internos e conteúdo, ou assuma a que o Google escolheu e ajuste o mapa |
| 3 | Só uma página do site disputa a consulta? | `rank_plan.py` (canibalização) | Escolha uma dona; leve o que presta da outra para ela; 301 ou mudança de foco da outra |
| 4 | O tipo de página bate com o que a SERP mostra? | `serp_gap.py` (consenso de tipo) | Crie/adapte a página do tipo dominante. Artigo não ganha onde a SERP mostra serviço, e vice-versa |
| 5 | A página cobre o que o topo cobre? | `serp_gap.py` (subtemas, perguntas, formatos, frescor) | Acrescente o que falta (mudança mínima nas posições 4 a 20; reescrita a partir de 21) |
| 6 | A página tem algo que as outras não têm? | Frase de ganho de informação no brief | Dado próprio, caso real, ferramenta, resposta mais clara. Sem isso, você empata no máximo |
| 7 | O próprio site empurra a página? | `internal_links.py --alvo --termo` | 3 a 5 links contextuais de páginas fortes; cluster de apoio |
| 8 | A página tem autoridade de fora comparável à do topo? | Comparação de domínios de referência **da página** (não do domínio) contra as 3 a 5 que estão acima | Plano de autoridade do pilar 10b, focado na página |

Leitura do gargalo de links (pergunta 8), adaptada da prática de link building:

| O que você vê | O que significa | Faça |
|---|---|---|
| As páginas acima têm várias vezes mais domínios de referência, de sites do tema | Lacuna de autoridade | Autoridade para essa página (pilar 10b) |
| Número de links parecido e elas ainda ganham | Lacuna de conteúdo, intenção ou frescor | Volte às perguntas 4 a 6 |
| Elas ranqueiam com poucos links | Consulta pouco disputada | Conteúdo melhor e links internos devem bastar |
| O seu site tem pouquíssimos links em qualquer página | Lacuna de base | Perfis, parceiros, recuperação de menções antes de prospecção |

Sinais do site inteiro (avalie se várias páginas estão presas ao mesmo tempo): muitas páginas finas
ou quase iguais, conteúdo produzido em escala sem valor, temas fora da especialidade do negócio
(sinal fraco de autoridade tópica), autoria sem credencial em tema de saúde, dinheiro ou direito.
Isso puxa o site todo para baixo e não se resolve página por página (pilar 11).

**Site inteiro além da posição 50 (diagnóstico de domínio).** Quando 80% ou mais das impressões estão
em 51-100 em todas as páginas ao mesmo tempo, o problema não é o texto de uma página: é o domínio.
`rank_plan.py` mostra isso na seção "Diagnóstico do conjunto". Confirme no Search Console, nesta
ordem: (1) há quantos dias o site tem dados (Desempenho, 16 meses, por dia); (2) relatório **Links →
Links externos** (zero ou quase zero é o gargalo); (3) Indexação → "Detectada, mas não indexada"
(páginas que o Google nem rastreou: falta de links internos e de confiança no domínio); (4) negócio
local: perfil da empresa no Google verificado em cada cidade-alvo. Ordem de trabalho: corrigir
indexação → base de autoridade (perfil da empresa, citações, parceiros, clientes que creditam o
site) → consultas de cauda longa e nicho onde a concorrência é menor → só então as consultas
principais. Página de cidade sem endereço nem prova local na cidade raramente chega ao top 10 da
consulta principal ("web design austin"): use-a para a cauda longa e para o nicho do negócio.

## 4. O trabalho por faixa de posição

`rank_plan.py` classifica cada par consulta × página e ordena o sprint por cliques extras estimados
(pela curva de CTR **do próprio site**) e pela prioridade de negócio do mapa.

| Faixa | Nome | Trabalho | Prazo típico |
|---|---|---|---|
| 1 a 3 | Proteger | CTR abaixo da curva do site: mude só title e description (mudança isolada, atribuível). Mantenha fatos atualizados | 2 a 4 semanas |
| 4 a 10 | Empurrar para o top 3 | Resposta direta nas duas primeiras frases; a seção que falta; formato que a busca pede (lista, tabela, passos); frescor; links internos | 3 a 6 semanas |
| 11 a 20 | Quase lá | Lacuna contra o top 3 (`serp_gap.py`); consulta no title/H1 se soar natural; 3 a 5 links contextuais de páginas fortes. Mudança mínima que fecha a lacuna, não reescrita | 3 a 8 semanas |
| 21 a 50 | Reforma | Confirmar intenção e tipo; reescrever/expandir com as lacunas; 2 a 4 conteúdos de apoio do mesmo tema linkando para ela; depois, autoridade da página | 2 a 4 meses |
| 51 a 100 | Reposicionar | Quase sempre a página não é a resposta. Decida: página dedicada nova (intenção diferente) ou reconstrução. Monte o cluster e a autoridade | 3 a 6 meses |
| Fora do top 100 | Página nova | Trate como modo C: a página que responde a essa consulta ainda não existe | 3 a 6 meses |

**Regra das posições 4 a 20:** página que já ranqueia tem sinais que valem a pena preservar.
Acrescente; não reescreva do zero. **Regra de 21 em diante:** acrescentar não basta; a página
precisa mudar de proposta.

## 5. Sprint de ranqueamento (o ciclo)

Use `templates/sprint-de-ranqueamento.md`. Um sprint = uma página × uma consulta-alvo (com as
consultas da mesma intenção juntas).

1. **Linha de base.** Data, posição, impressões, cliques e CTR da consulta-alvo **e da página**,
   com a janela de datas. Sem linha de base não existe resultado para mostrar.
2. **Diagnóstico** (seção 3). Escreva o gargalo em uma frase.
3. **Mudança** que ataca o gargalo, e só ela: se o problema é tipo de página, não mexa em title.
4. **Links internos** de entrada (`internal_links.py`), em toda mudança de conteúdo.
5. **Publicar:** sitemap com `lastmod` real, IndexNow, pedido de indexação **uma vez** no Search
   Console. Pedir de novo não acelera.
6. **Esperar 3 a 4 semanas** sem mexer na página. Mudanças empilhadas impedem saber o que funcionou.
7. **Medir** com `rank_plan.py --anterior` (posição por consulta e página; separa demanda,
   posição e CTR) e com `--janela` para avisos de core update.
8. **Decidir:** subiu → próxima alavanca (normalmente autoridade). Não subiu após **duas rodadas**
   de conteúdo → pare de editar: o limite é intenção (pergunta 4) ou autoridade (pergunta 8).

Ritmo de uma agência: 3 a 5 sprints em paralelo por site, um por página, revisão quinzenal da fila
e mensal dos resultados.

## 6. Autoridade tópica: o cluster que sustenta a página

Uma página isolada raramente vence numa consulta disputada. O Google e as IAs avaliam se o site é
uma referência no assunto (e o query fan-out das IAs procura as subperguntas).

- Página principal (a que você quer subir) + 3 a 8 conteúdos de apoio, cada um respondendo a uma
  subpergunta real (preço, como funciona, para quem é, cuidados, comparativos, casos).
- Agrupe por SERP, não por palavra parecida: `cluster_serp.py` junta termos que mostram as mesmas
  URLs no top 10 (mesma intenção = mesma página; intenções diferentes = páginas diferentes).
- Cada apoio linka para a principal com âncora descritiva e variada; a principal linka para os
  apoios onde o assunto aparece. Os apoios linkam entre si quando houver relação real.
- Sem páginas-porta: cada apoio precisa de conteúdo próprio e útil (regra 2 da skill).

## 7. Links internos: a alavanca mais barata

- **Contextuais** (no corpo do texto) pesam mais que menu e rodapé. `internal_links.py` separa os dois.
- **Doadoras certas:** páginas que já recebem links externos (exportação "Páginas com mais links"
  do Search Console em `--links-externos`) e páginas com tráfego. O link interno é o caminho pelo
  qual a autoridade que entra pela home ou por um artigo popular chega à página-alvo.
- **Âncora** descritiva ("limpeza de pele para pele oleosa"), variada, nunca "clique aqui".
- **Profundidade:** página-alvo a no máximo 3 cliques da home.
- **Página nova nasce com 3+ links de entrada** de páginas indexadas e relevantes.

## 8. CTR e snippet (posições 1 a 10)

- Mude title e description **sozinhos** quando o CTR estiver abaixo da curva do site na mesma
  posição; assim a variação é atribuível (pilar 8, `lint_meta.py`).
- O Google pode reescrever o título exibido; title que descreve bem a página e casa com o H1 é
  reescrito menos.
- Se o CTR caiu **na mesma posição** (`rank_plan.py --anterior`, coluna "CTR na mesma posição"),
  olhe a SERP antes de mexer: AI Overview, vídeos, mapa ou anúncios novos tiram clique sem culpa
  do snippet. Nesse caso, o trabalho é ser citado na resposta de IA (pilar 10a).

## 9. Conteúdo que decai

Página que já esteve no top e perdeu posições aos poucos: compare com o topo atual (`serp_gap.py`).
Normalmente faltam fatos novos, uma seção que virou padrão ou o formato mudou. Atualize de verdade
(dados, exemplos, preços, capturas) e só então mude `dateModified`. Trocar só a data é truque e
não funciona (regra 4 da skill).

## 10. O que nunca fazer para subir

- Comprar links, trocar links em esquema, PBN, automação de backlinks (pilar 10b, regra 7).
- Gerar dezenas de páginas quase iguais com IA para "cobrir palavras" (conteúdo em escala).
- Encher o texto da palavra-chave, esconder texto, servir versão diferente para robô.
- Trocar só a data de publicação; inventar estatística, avaliação ou depoimento.
- Apagar ou redirecionar página com tráfego ou links sem plano e sem a aprovação do dono.
- Mexer em várias coisas da mesma página ao mesmo tempo e chamar a melhora de "resultado".

## 11. Checklist de página nova (nasce pronta para competir)

- [ ] Tipo de página igual ao que a SERP mostra para a consulta (`serp_gap.py`)
- [ ] Frase de ganho de informação escrita no brief
- [ ] Resposta direta nas duas primeiras frases
- [ ] Title, description e H1 com a consulta (lint sem erro)
- [ ] Conteúdo no HTML entregue pelo servidor, sem `noindex`, canonical para si mesma
- [ ] JSON-LD do tipo certo, só com dado visível e verdadeiro
- [ ] 3+ links contextuais de entrada de páginas fortes e relevantes
- [ ] No sitemap, IndexNow enviado, indexação pedida uma vez
- [ ] Linha de base registrada no sprint e data da próxima medição (3 a 4 semanas)

## Fontes

- Anomalias de dados no Search Console (erro de impressões de 13/05/2025 a 27/04/2026):
  https://support.google.com/webmasters/answer/6211453
- Core updates e o que fazer: https://developers.google.com/search/docs/appearance/core-updates
- Conteúdo útil e confiável: https://developers.google.com/search/docs/fundamentals/creating-helpful-content
- Boas práticas de links (rastreáveis, âncoras): https://developers.google.com/search/docs/crawling-indexing/links-crawlable
- Políticas de spam (links, conteúdo em escala, abuso de reputação): https://developers.google.com/search/docs/essentials/spam-policies
- Inspirações de método (projetos abertos; ideias reimplementadas, nenhum código copiado): análise de SERP por tipo de página (SXO) do
  claude-seo; curva de CTR do próprio site e decomposição de tráfego do amazing-seo-skill;
  "rankings push" e leitura do gargalo de links do marketingskills. Ver README.
