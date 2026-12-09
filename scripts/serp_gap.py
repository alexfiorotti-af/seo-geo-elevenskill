#!/usr/bin/env python3
"""Compara a sua página com as que ranqueiam no topo para a mesma consulta (análise "de trás para
frente" da SERP; modo J, references/14-ranqueamento.md).

Você informa as URLs do top 10 (copiadas de uma busca anônima, de uma ferramenta de SERP ou do
relatório de concorrentes). O script NÃO raspa a página de resultados do Google: só baixa as
páginas listadas (ou lê arquivos HTML salvos) e responde:

  - tipo de página que domina a SERP (consenso > 60% = forte) e se a sua bate. Tipo errado é a
    causa mais comum de página presa no fundo: artigo tentando ranquear onde o Google mostra
    páginas de serviço, ou o contrário;
  - subtemas que a maioria dos concorrentes cobre nos títulos de seção (H2/H3) e que não aparecem
    em lugar nenhum da sua página;
  - perguntas (títulos terminados em "?") que os concorrentes respondem e você não;
  - formatos esperados (tabela, lista, vídeo, ferramenta/formulário, imagens) e tipos de JSON-LD;
  - profundidade (palavras) e frescor (datas) comparados com a mediana: referência, não meta;
  - se a consulta aparece no title e no H1 da sua página.

Ganho de informação não sai de script: depois da lista de lacunas, escreva o que a sua página terá
que nenhuma das outras tem (dado próprio, caso real, ferramenta, resposta mais clara).

Entrada das concorrentes: arquivo CSV com colunas posicao, url e, opcional, tipo (para corrigir a
classificação automática), ou um .txt com uma URL por linha na ordem da SERP. Caminhos de arquivo
HTML locais funcionam no lugar das URLs.

Uso:
  python3 serp_gap.py "limpeza de pele vitoria" https://seusite.com.br/limpeza-de-pele/ serp.csv
  python3 serp_gap.py "consulta" minha-pagina.html concorrentes.txt --top 5 --format json

Saída: 0 sem lacunas graves; 1 com tipo de página divergente ou lacunas; 2 falha de uso.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import statistics
import sys
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _page_extract import PAGE_TYPES, extract, fold, guess_page_type, terms  # noqa: E402
from _seo_common import fetch, find_column, read_csv  # noqa: E402


def load_competitors(path: str) -> List[Dict[str, str]]:
    if path.lower().endswith(".csv"):
        rows = read_csv(path)
        ucol = find_column(rows, ["url", "pagina", "página", "page", "link"], want_url=True)
        pcol = find_column(rows, ["posicao", "posição", "position", "rank", "pos"])
        tcol = find_column(rows, ["tipo", "type", "tipo de pagina", "page type"])
        if not ucol:
            raise ValueError("o CSV de concorrentes precisa da coluna url")
        out = []
        for i, r in enumerate(rows, 1):
            u = (r.get(ucol) or "").strip()
            if u:
                out.append({"url": u, "posicao": (r.get(pcol) or str(i)).strip() if pcol else str(i),
                            "tipo": (r.get(tcol) or "").strip().lower() if tcol else ""})
        return out
    with open(path, encoding="utf-8") as fh:
        urls = [ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")]
    return [{"url": u, "posicao": str(i), "tipo": ""} for i, u in enumerate(urls, 1)]


def get_page(source: str) -> Dict[str, Any]:
    f = fetch(source)
    if f.status and f.status >= 400:
        raise OSError(f"HTTP {f.status}")
    info = extract(f.text())
    info["fonte"] = source
    return info


def has_term(term: str, text_folded: str) -> bool:
    return f" {term} " in f" {text_folded} "


def age_days(dates: List[str], today: dt.date) -> Optional[int]:
    best = None
    for d in dates:
        try:
            day = dt.date.fromisoformat(d[:10])
        except ValueError:
            continue
        age = (today - day).days
        if best is None or age < best:
            best = age
    return best


def analyze(keyword: str, mine: Dict[str, Any], comps: List[Dict[str, Any]], min_share: float,
            today: Optional[dt.date] = None) -> Dict[str, Any]:
    today = today or dt.date.today()
    n = len(comps)
    findings: List[Dict[str, Any]] = []

    def add(level: str, msg: str, items: Optional[List[str]] = None) -> None:
        findings.append({"nivel": level, "mensagem": msg, "itens": items or []})

    # 1. tipo de página
    types = Counter(c["tipo"] for c in comps)
    dominant, dom_count = types.most_common(1)[0]
    share = dom_count / n
    consensus = "forte" if share > 0.6 else ("mista" if share >= 0.4 else "fragmentada")
    my_type = mine["tipo"]
    if consensus != "fragmentada" and my_type != dominant:
        add("ERRO" if consensus == "forte" else "AVISO",
            f"Tipo de página divergente: a sua é '{my_type}', a SERP mostra '{dominant}' em {dom_count} de {n} "
            f"(consenso {consensus}). Sem corrigir isso, otimizar o texto rende pouco: crie ou adapte uma página "
            f"do tipo '{dominant}' para esta consulta.")

    # 2. subtemas (títulos de seção dos concorrentes)
    my_text = fold(" ".join([mine["title"], " ".join(h["texto"] for h in mine["headings"]), mine["texto"]]))
    term_pages: Dict[str, set] = defaultdict(set)
    term_examples: Dict[str, List[str]] = defaultdict(list)
    kw_terms = terms(keyword)
    for i, c in enumerate(comps):
        for h in c["headings"]:
            if h["nivel"] == "h1":
                continue
            for t in terms(h["texto"]):
                if t in kw_terms:
                    continue
                term_pages[t].add(i)
                if len(term_examples[t]) < 3 and h["texto"] not in term_examples[t]:
                    term_examples[t].append(h["texto"])
    need = max(2, int(round(min_share * n)))
    gaps = []
    for t, pages in term_pages.items():
        if len(pages) >= need and not has_term(t, my_text):
            gaps.append({"termo": t, "concorrentes": len(pages), "exemplos": term_examples[t]})
    # bigramas primeiro (mais específicos), depois por cobertura; remove unigrama já contido num bigrama listado
    gaps.sort(key=lambda g: (-g["concorrentes"], -len(g["termo"].split()), g["termo"]))
    chosen: List[Dict[str, Any]] = []
    for g in gaps:
        if " " not in g["termo"] and any(g["termo"] in c["termo"].split() for c in chosen):
            continue
        chosen.append(g)
    gaps = chosen[:25]
    if gaps:
        add("AVISO", f"{len(gaps)} subtema(s) que {need}+ concorrentes tratam em títulos de seção e a sua página não menciona:",
            [f"{g['termo']} ({g['concorrentes']}/{n}) · ex.: \"{g['exemplos'][0]}\"" for g in gaps[:15]])

    # 3. perguntas
    questions: Dict[str, int] = {}
    for c in comps:
        for h in c["headings"]:
            if h["texto"].strip().endswith("?"):
                key = h["texto"].strip()
                tt = [t for t in terms(key) if " " not in t and t not in kw_terms]
                if tt and not all(has_term(t, my_text) for t in tt):
                    questions[key] = questions.get(key, 0) + 1
    q_list = sorted(questions.items(), key=lambda kv: -kv[1])[:12]
    if q_list:
        add("INFO", "Perguntas que concorrentes respondem em títulos e a sua página não cobre (candidatas a H2 com resposta direta):",
            [q for q, _ in q_list])

    # 4. formatos e schema
    fmt_names = {"table": "tabela", "ol": "lista numerada", "video": "vídeo", "form_inputs": "ferramenta/formulário"}
    fmt_rows = []
    for key, label in fmt_names.items():
        with_it = sum(1 for c in comps if c["contagens"].get(key, 0) > 0)
        mine_has = mine["contagens"].get(key, 0) > 0
        fmt_rows.append({"formato": label, "concorrentes": with_it, "sua_pagina": mine_has})
        if with_it / n > 0.5 and not mine_has:
            add("AVISO", f"Formato esperado ausente: {with_it} de {n} concorrentes usam {label}; a sua página não.")
    schema_counts = Counter(t for c in comps for t in set(c["schema_tipos"]))
    common_schema = [t for t, k in schema_counts.most_common() if k / n > 0.5]
    missing_schema = [t for t in common_schema if t not in mine["schema_tipos"]
                      and t not in ("WebSite", "WebPage", "Organization", "BreadcrumbList", "ImageObject", "SiteNavigationElement")]
    if missing_schema:
        add("INFO", "Tipos de JSON-LD que a maioria usa e a sua página não (só marque o que for visível e verdadeiro):",
            missing_schema)

    # 5. profundidade e frescor
    words = [c["palavras"] for c in comps if c["palavras"]]
    med_words = int(statistics.median(words)) if words else 0
    if med_words and mine["palavras"] < 0.5 * med_words:
        add("AVISO", f"Sua página tem {mine['palavras']} palavras; a mediana do topo é {med_words}. Não é meta de "
                     "tamanho: indica que faltam subtemas (veja a lista acima).")
    ages = [a for a in (age_days(c["datas"], today) for c in comps) if a is not None]
    my_age = age_days(mine["datas"], today)
    med_age = int(statistics.median(ages)) if ages else None
    if med_age is not None and len(ages) >= max(2, n // 2) and (my_age is None or my_age > med_age + 180):
        add("AVISO", f"Frescor: metade do topo foi atualizada há até {med_age} dias; a sua "
                     f"{'não declara data' if my_age is None else f'há {my_age} dias'}. Atualize fatos, exemplos "
                     "e a data só se o conteúdo mudar de verdade.")

    # 6. consulta no title e no H1
    kwf = fold(keyword)
    core = [t for t in kwf.split() if len(t) >= 3]
    for label, value in (("title", mine["title"]), ("H1", " ".join(mine["h1"]))):
        vf = fold(value)
        missing = [t for t in core if t not in vf.split()]
        if core and len(missing) > len(core) / 2:
            add("AVISO", f"A consulta não aparece no {label} ('{value or 'vazio'}'). Use-a se soar natural.")

    level_order = {"ERRO": 0, "AVISO": 1, "INFO": 2}
    findings.sort(key=lambda f: level_order[f["nivel"]])
    return {
        "consulta": keyword, "sua_pagina": mine["fonte"], "concorrentes_lidos": n,
        "tipo": {"sua_pagina": my_type, "dominante": dominant, "consenso": consensus,
                 "distribuicao": dict(types)},
        "palavras": {"sua_pagina": mine["palavras"], "mediana_topo": med_words},
        "frescor_dias": {"sua_pagina": my_age, "mediana_topo": med_age},
        "formatos": fmt_rows, "schema_comum": common_schema,
        "lacunas": gaps, "perguntas": [q for q, _ in q_list],
        "achados": findings,
        "proximo_passo": "Escreva em uma frase o ganho de informação da sua página (o que nenhuma das "
                         "concorrentes tem). Sem essa frase, a reescrita tende a virar uma cópia do topo.",
    }


def to_md(r: Dict[str, Any]) -> str:
    t = r["tipo"]
    out = [f"# Lacunas contra a SERP: \"{r['consulta']}\"", "",
           f"Sua página: {r['sua_pagina']} · concorrentes lidos: {r['concorrentes_lidos']}", "",
           f"Tipo de página: a sua é **{t['sua_pagina']}**; domina **{t['dominante']}** (consenso {t['consenso']}; "
           + ", ".join(f"{k}: {v}" for k, v in t["distribuicao"].items()) + ")",
           f"Palavras: {r['palavras']['sua_pagina']} (mediana do topo {r['palavras']['mediana_topo']})", ""]
    for f in r["achados"]:
        out.append(f"## {f['nivel']}: {f['mensagem']}")
        out += [f"- {i}" for i in f["itens"]] + [""]
    out += ["| Formato | Concorrentes | Sua página |", "|---|---|---|"]
    for row in r["formatos"]:
        out.append(f"| {row['formato']} | {row['concorrentes']}/{r['concorrentes_lidos']} | {'sim' if row['sua_pagina'] else 'não'} |")
    out += ["", f"**Próximo passo:** {r['proximo_passo']}"]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("consulta")
    ap.add_argument("pagina", help="URL ou arquivo HTML da sua página")
    ap.add_argument("concorrentes", help="CSV (posicao,url[,tipo]) ou .txt com uma URL por linha, na ordem da SERP")
    ap.add_argument("--top", type=int, default=10, help="quantas concorrentes ler (padrão 10)")
    ap.add_argument("--min-cobertura", type=float, default=0.4,
                    help="fração mínima de concorrentes tratando o subtema para virar lacuna (padrão 0.4)")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    args = ap.parse_args()
    try:
        comp_rows = load_competitors(args.concorrentes)[: args.top]
        mine = get_page(args.pagina)
    except (OSError, ValueError) as err:
        print(f"erro: {err}", file=sys.stderr)
        sys.exit(2)
    mine["tipo"] = guess_page_type(mine)
    comps = []
    skipped = []
    for row in comp_rows:
        try:
            info = get_page(row["url"])
        except (OSError, ValueError) as err:
            skipped.append(f"{row['url']} ({err})")
            continue
        info["tipo"] = row["tipo"] if row["tipo"] in PAGE_TYPES else guess_page_type(info)
        info["posicao"] = row["posicao"]
        comps.append(info)
    if len(comps) < 3:
        print(f"erro: só {len(comps)} concorrente(s) lida(s); são necessárias 3 ou mais. Falhas: {'; '.join(skipped)}",
              file=sys.stderr)
        sys.exit(2)
    r = analyze(args.consulta, mine, comps, args.min_cobertura)
    r["nao_lidas"] = skipped
    print(json.dumps(r, ensure_ascii=False, indent=2) if args.format == "json" else to_md(r))
    if skipped and args.format == "md":
        print("\nNão lidas (bloqueio, erro ou JS): " + "; ".join(skipped))
    sys.exit(1 if any(f["nivel"] in ("ERRO", "AVISO") for f in r["achados"]) else 0)


if __name__ == "__main__":
    main()
