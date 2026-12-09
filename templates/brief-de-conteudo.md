# Brief de conteúdo: [título de trabalho]

## Identificação
- **URL (slug):** /caminho/
- **Tipo de página:** serviço | produto | artigo | comparativo | preço | local | caso
- **Cluster / página-pilar:** /caminho-da-pilar/
- **Autor (pessoa real, com credencial):**
- **Data prevista de publicação / próxima revisão:**

## Busca
- **Intenção:** informacional | comparativa | transacional | local
- **Palavra principal:**
- **Secundárias e sinônimos (mesma intenção):**
- **O que ranqueia hoje para o termo:** rode `scripts/serp_gap.py` com o top 10
  - Tipo de página dominante (e consenso):
  - Subtemas e perguntas que o topo cobre:
  - Formatos esperados (tabela, lista, vídeo, ferramenta):
  - Mediana de palavras e frescor do topo (referência, não meta):
- **URL existente que já atende essa intenção?** (se sim, atualizar em vez de criar)

## Ganho de informação (obrigatório)
Uma frase: o que esta página terá que **nenhuma** das que ranqueiam tem. "Mais completo" ou
"melhor formatado" não vale. Exemplos válidos: dado próprio, caso real com números autorizados,
ferramenta/calculadora, comparação com critério declarado, experiência de quem executa o serviço.
Se não der para escrever essa frase, não escreva a página: você vai, no máximo, empatar.
- **Ganho de informação:**

## Metadados (pilar 8)
- **Title (≤ ~580 px):**
- **Meta description (≈120 a 155 caracteres):**
- **H1:**
- **Imagem Open Graph (1200×630):**

## Estrutura (pilar 10: cada seção responde uma pergunta)
| H2 (pergunta real) | Resposta direta em 1 a 3 frases | Detalhe, dado próprio ou fonte | Formato (texto, lista, tabela, imagem) |
|---|---|---|---|
| | | | |

Subperguntas do fan-out que precisam estar cobertas (preço, prazo, dor/risco, alternativas,
indicação, cuidados, como escolher):
- 

## Informação original (o que só este site tem)
- Dados próprios:
- Experiência / casos (com autorização):
- Fontes externas a citar (com link):
- Imagens/vídeos próprios:

## Links internos
- **Recebe link de (3 ou mais, contextuais, de páginas fortes; use `scripts/internal_links.py`):**
- **Aponta para (serviço/conversão + satélites relacionados):**

## Dados estruturados (pilar 6)
- Tipos: `WebPage` + `BreadcrumbList` + …
- Campos que dependem de dado real a confirmar:

## Conversão
- **Próximo passo para o leitor (CTA):**
- **Evento de conversão medido:**

## Antes de publicar
- [ ] `scripts/lint_meta.py` sem erros
- [ ] `scripts/audit_page.py` sem erros na versão de homologação
- [ ] Nenhum dado, depoimento ou estatística inventado
- [ ] Links de entrada adicionados nas páginas antigas
- [ ] Linha de base registrada em `templates/sprint-de-ranqueamento.md` (se a página disputa uma consulta)
- [ ] Sitemap atualizado + IndexNow + pedido de indexação no Search Console
