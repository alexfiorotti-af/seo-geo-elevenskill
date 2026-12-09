#!/usr/bin/env python3
"""Plano de ranqueamento a partir do Search Console: que página empurrar, com que tipo de trabalho
e quanto clique isso vale (modo J; referência references/14-ranqueamento.md).

Entrada: exportação de Desempenho com CONSULTA E PÁGINA na mesma linha (API do Search Console,
Looker Studio, extensões de exportação). Colunas em português ou inglês: consulta/query,
página/page, cliques/clicks, impressões/impressions, CTR, posição/position. Também aceita só
consulta (sem página), com menos análises.

O que entrega:
  - curva de CTR DO PRÓPRIO SITE por posição (1 a 20), medida nas consultas sem marca; nunca uma
    tabela "da indústria";
  - cada par consulta × página classificado por faixa de posição, com o tipo de trabalho:
      1-3   proteger e melhorar o clique (title/description);
      4-10  empurrar para o top 3 (seção que falta, formato do snippet, links internos);
      11-20 "quase lá": lacuna contra o top 3 (serp_gap.py) + links internos de páginas fortes;
      21-50 reforma: intenção, lacunas da SERP, conteúdo de apoio (cluster) e links internos;
      51-100 reposicionar: quase sempre a página não é a resposta (tipo errado, página errada,
            consulta só mencionada): página dedicada ou reconstrução + cluster + autoridade;
  - cliques extras estimados se a consulta chegasse à posição 3 (pela curva do site). Acima da
    posição 20 as impressões SUBESTIMAM a demanda (quase ninguém vê a página 3 em diante):
    informe o volume de busca com --volume para estimar o potencial dessas consultas;
  - página errada ranqueando (com --mapa: a consulta-alvo do mapa aparece com outra URL);
  - canibalização (a mesma consulta dividida entre duas ou mais páginas);
  - com --anterior: o que mudou entre as duas janelas, página por página, dividido em
    demanda (mais ou menos gente buscando), posição (subiu/desceu) e CTR na mesma posição
    (snippet, recursos da SERP, IA), além das consultas que mais subiram e caíram;
  - com --janela/--janela-anterior (AAAA-MM-DD:AAAA-MM-DD): avisa se a comparação atravessa uma
    core update ou spam update (data/atualizacoes-google.json) ou a anomalia de impressões do
    Search Console (13/05/2025 a 27/04/2026).

Uso:
  python3 rank_plan.py consultas-paginas.csv --marca "aurora"
  python3 rank_plan.py atual.csv --anterior anterior.csv --janela 2026-11-01:2026-11-28 \
      --janela-anterior 2026-10-04:2026-10-31 --mapa mapa.csv --volume volumes.csv
  python3 rank_plan.py atual.csv --alvo "limpeza de pele vitoria"
  python3 rank_plan.py atual.csv --format json

Saída: 0 ok, 2 falha de uso.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _seo_common import find_column, normalize, read_csv  # noqa: E402
from google_updates import load_events, parse_date, parse_number  # noqa: E402
from gsc_opportunities import load as load_gsc  # noqa: E402

BANDS = [
    (3.5, "1-3", "proteger e melhorar o clique",
     "Mexa só em title e description (mudança isolada) se o CTR estiver abaixo da curva do site; "
     "mantenha o conteúdo atualizado."),
    (10.5, "4-10", "empurrar para o top 3",
     "Compare com os 3 primeiros (serp_gap.py): seção que falta, resposta direta no início, "
     "formato que a busca pede (lista, tabela, passos), frescor e links internos de páginas fortes."),
    (20.5, "11-20", "quase lá (striking distance)",
     "Lacuna contra o top 3 com serp_gap.py, consulta no title/H1 se soar natural, 3 a 5 links "
     "internos contextuais de páginas fortes (internal_links.py). Mudança mínima que fecha a lacuna."),
    (50.5, "21-50", "reforma",
     "Confirme intenção e tipo de página (SERP); reescreva/expanda com as lacunas; crie 2 a 4 "
     "conteúdos de apoio do mesmo tema linkando para ela; depois, links externos para a página."),
    (100.5, "51-100", "reposicionar",
     "Quase sempre a página não é a resposta: tipo de página errado, página errada ranqueando ou "
     "consulta só mencionada. Decida entre página dedicada nova e reconstrução; monte o cluster; "
     "autoridade da página. Prazo de meses, não semanas."),
]
ANOMALY = (dt.date(2025, 5, 13), dt.date(2026, 4, 27))


def band_of(pos: float) -> Tuple[str, str, str]:
    for limit, name, action, how in BANDS:
        if pos < limit:
            return name, action, how
    return "100+", "reposicionar", BANDS[-1][3]


def is_brand(query: str, brand: List[str]) -> bool:
    q = normalize(query)
    return any(b and b in q for b in brand)


def ctr_curve(rows: List[Dict[str, Any]], brand: List[str], min_imp: int) -> Dict[int, Optional[float]]:
    """CTR agregado (cliques/impressões) por posição arredondada 1-20, só consultas sem marca."""
    imp: Dict[int, float] = defaultdict(float)
    clk: Dict[int, float] = defaultdict(float)
    for r in rows:
        if r["consulta"] and is_brand(r["consulta"], brand):
            continue
        p = int(round(r["posicao"]))
        if 1 <= p <= 20:
            imp[p] += r["impressoes"]
            clk[p] += r["cliques"] or r["ctr"] * r["impressoes"]
    return {p: (round(clk[p] / imp[p], 4) if imp[p] >= min_imp else None) for p in range(1, 21)}


def curve_at(curve: Dict[int, Optional[float]], pos: int) -> Optional[float]:
    if curve.get(pos) is not None:
        return curve[pos]
    # posição mais próxima com dado; no empate, a pior posição (estimativa conservadora)
    known = sorted((abs(p - pos), -p, v) for p, v in curve.items() if v is not None)
    return known[0][2] if known else None


def load_map(path: str) -> Dict[str, Dict[str, str]]:
    rows = read_csv(path)
    kcol = find_column(rows, ["palavra_principal", "palavra-chave", "palavra", "keyword", "consulta", "query"])
    ucol = find_column(rows, ["url", "pagina", "página", "page"], want_url=True)
    pcol = find_column(rows, ["prioridade", "priority", "valor", "value"])
    if not kcol or not ucol:
        raise ValueError("o mapa precisa das colunas palavra_principal e url")
    out = {}
    for r in rows:
        k = normalize(r.get(kcol, ""))
        if k:
            out[k] = {"url": (r.get(ucol) or "").strip(), "prioridade": (r.get(pcol) or "").strip() if pcol else ""}
    return out


def load_volume(path: str) -> Dict[str, float]:
    rows = read_csv(path)
    kcol = find_column(rows, ["palavra", "palavra-chave", "keyword", "consulta", "query"])
    vcol = find_column(rows, ["volume", "volume de busca", "search volume", "buscas mensais"])
    if not kcol or not vcol:
        raise ValueError("o CSV de volume precisa das colunas palavra e volume")
    return {normalize(r.get(kcol, "")): parse_number(r.get(vcol, "")) or 0 for r in rows if r.get(kcol)}


PRIORITY_WEIGHT = {"alta": 3.0, "high": 3.0, "media": 2.0, "média": 2.0, "medium": 2.0, "baixa": 1.0, "low": 1.0}


def priority_weight(value: str) -> float:
    if not value:
        return 1.0
    v = value.strip().lower()
    if v in PRIORITY_WEIGHT:
        return PRIORITY_WEIGHT[v]
    num = parse_number(v)
    return num if num and num > 0 else 1.0


def same_url(a: str, b: str) -> bool:
    """Compara URLs ignorando protocolo, www, barra final, query e fragmento. Caminho relativo do
    mapa ("/servicos/x/") casa com a URL completa do Search Console."""
    def k(u: str) -> str:
        u = u.split("#")[0].split("?")[0].lower()
        u = u.replace("https://", "").replace("http://", "").replace("www.", "")
        return u.rstrip("/")

    if not a or not b:
        return False
    ka, kb = k(a), k(b)
    if ka == kb:
        return True
    rel_a, rel_b = a.startswith("/"), b.startswith("/")
    if rel_a == rel_b:
        return False
    full, rel = (ka, kb) if rel_b else (kb, ka)
    path = full.split("/", 1)[1] if "/" in full else ""
    return path.rstrip("/") == rel.lstrip("/")


def plan(rows, brand, min_imp, top, mapa=None, volume=None, alvo=None) -> Dict[str, Any]:
    has_pages = any(r["pagina"] for r in rows)
    curve = ctr_curve(rows, brand, max(50, min_imp))
    c3 = curve_at(curve, 3)
    items = []
    for r in rows:
        if not r["consulta"] or is_brand(r["consulta"], brand):
            continue
        name, action, how = band_of(r["posicao"])
        q = normalize(r["consulta"])
        vol = (volume or {}).get(q)
        extra = None
        base = None
        if r["posicao"] >= 3.5 and c3 is not None:
            if r["posicao"] <= 20.5:
                extra = max(0.0, (c3 - r["ctr"]) * r["impressoes"])
                base = "impressões atuais × (CTR do site na posição 3 − CTR atual)"
            elif vol:
                extra = max(0.0, c3 * vol - r["cliques"])
                base = "volume informado × CTR do site na posição 3 (estimativa)"
        elif r["posicao"] < 3.5:
            ref = curve_at(curve, int(round(r["posicao"])))
            if ref and r["impressoes"] >= min_imp and r["ctr"] < 0.5 * ref:
                extra = (ref - r["ctr"]) * r["impressoes"]
                base = "CTR abaixo da metade do CTR do site na mesma posição"
        m = (mapa or {}).get(q)
        weight = priority_weight(m["prioridade"]) if m else 1.0
        items.append({
            "consulta": r["consulta"], "pagina": r["pagina"], "posicao": round(r["posicao"], 1),
            "impressoes": int(r["impressoes"]), "cliques": int(r["cliques"]), "ctr": round(r["ctr"], 4),
            "faixa": name, "trabalho": action, "como": how,
            "cliques_extras_estimados": round(extra) if extra is not None else None,
            "base_da_estimativa": base, "volume": vol, "peso": weight,
            "url_do_mapa": m["url"] if m else None,
        })

    # página errada: consulta-alvo do mapa aparecendo com outra URL (e não com a do mapa)
    wrong = []
    if mapa and has_pages:
        by_q: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for it in items:
            by_q[normalize(it["consulta"])].append(it)
        for q, m in mapa.items():
            seen = by_q.get(q, [])
            if seen and m["url"] and not any(same_url(s["pagina"], m["url"]) for s in seen):
                best = min(seen, key=lambda s: s["posicao"])
                wrong.append({"consulta": best["consulta"], "url_do_mapa": m["url"],
                              "url_que_ranqueia": best["pagina"], "posicao": best["posicao"]})

    # canibalização
    cannibal = []
    if has_pages:
        groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for it in items:
            groups[normalize(it["consulta"])].append(it)
        for q, rs in groups.items():
            total = sum(x["impressoes"] for x in rs)
            pages = [x for x in rs if x["impressoes"] >= 0.1 * total]
            if len({x["pagina"] for x in pages}) >= 2 and total >= min_imp:
                cannibal.append({"consulta": rs[0]["consulta"], "impressoes": total,
                                 "paginas": [{"pagina": x["pagina"], "posicao": x["posicao"], "impressoes": x["impressoes"]}
                                             for x in sorted(pages, key=lambda x: -x["impressoes"])]})
        cannibal.sort(key=lambda c: -c["impressoes"])

    # prioridade: cliques extras × peso de negócio; sem estimativa, impressões servem de desempate
    def score(it):
        e = it["cliques_extras_estimados"]
        return ((e if e is not None else 0) * it["peso"], it["impressoes"] * it["peso"])

    eligible = [it for it in items if it["impressoes"] >= min_imp or it["volume"]]
    sprint = sorted([it for it in eligible if it["faixa"] != "1-3" or it["cliques_extras_estimados"]],
                    key=score, reverse=True)[:top]

    by_band: Dict[str, Dict[str, float]] = {}
    for it in items:
        b = by_band.setdefault(it["faixa"], {"consultas": 0, "impressoes": 0, "cliques": 0})
        b["consultas"] += 1
        b["impressoes"] += it["impressoes"]
        b["cliques"] += it["cliques"]

    pages: Dict[str, Dict[str, Any]] = {}
    if has_pages:
        for it in items:
            p = pages.setdefault(it["pagina"], {"pagina": it["pagina"], "consultas": 0, "impressoes": 0, "cliques": 0,
                                                "faixas": defaultdict(int), "melhor_consulta": None})
            p["consultas"] += 1
            p["impressoes"] += it["impressoes"]
            p["_pos_x_imp"] = p.get("_pos_x_imp", 0.0) + it["posicao"] * it["impressoes"]
            p["cliques"] += it["cliques"]
            p["faixas"][it["faixa"]] += 1
            if p["melhor_consulta"] is None or it["impressoes"] > p["melhor_consulta"]["impressoes"]:
                p["melhor_consulta"] = {"consulta": it["consulta"], "posicao": it["posicao"], "impressoes": it["impressoes"]}
        for p in pages.values():
            p["faixas"] = dict(p["faixas"])
            p["posicao_media"] = round(p.pop("_pos_x_imp", 0.0) / p["impressoes"], 1) if p["impressoes"] else None

    # diagnóstico de conjunto: quando quase tudo está além da página 5, o gargalo é o domínio, não a página
    total_imp = sum(b["impressoes"] for b in by_band.values())
    deep = sum(by_band.get(b, {}).get("impressoes", 0) for b in ("51-100", "100+"))
    top20 = sum(by_band.get(b, {}).get("impressoes", 0) for b in ("1-3", "4-10", "11-20"))
    diagnostico = None
    if total_imp and deep / total_imp >= 0.8:
        diagnostico = {
            "tipo": "dominio",
            "parcela_alem_da_50": round(deep / total_imp, 3),
            "parcela_top20": round(top20 / total_imp, 3),
            "texto": ("Quase todas as impressões estão além da posição 50, em todas as páginas ao mesmo tempo. "
                      "Quando o padrão é do site inteiro, o gargalo é o domínio (confiança e autoridade: links "
                      "externos, perfil da empresa no Google, citações, idade), não o texto de uma página. Antes de "
                      "reescrever páginas, confira no Search Console: links externos (relatório Links), páginas "
                      "'detectadas, mas não indexadas' e há quantos dias o site tem dados. Em paralelo, escolha "
                      "consultas de cauda longa e nicho onde a concorrência é menor para ganhar as primeiras "
                      "posições e cliques."),
        }

    focus = None
    if alvo:
        q = normalize(alvo)
        hits = [it for it in items if q in normalize(it["consulta"])]
        focus = {"alvo": alvo, "linhas": sorted(hits, key=lambda x: x["posicao"])}

    return {
        "linhas": len(rows), "tem_pagina": has_pages,
        "curva_ctr_do_site": {str(k): v for k, v in curve.items()},
        "ctr_na_posicao_3": c3,
        "por_faixa": by_band,
        "sprint": sprint,
        "pagina_errada": wrong,
        "canibalizacao": cannibal[:top],
        "paginas": sorted(pages.values(), key=lambda p: -p["impressoes"])[:top],
        "diagnostico": diagnostico,
        "foco": focus,
    }


def decompose(cur, prev, brand, min_imp, top) -> Dict[str, Any]:
    """Divide a variação de cliques de cada página em demanda, posição e CTR na mesma posição."""
    def key(r):
        return (normalize(r["consulta"]), r["pagina"])

    pc = {key(r): r for r in prev if r["consulta"] and not is_brand(r["consulta"], brand)}
    cc = {key(r): r for r in cur if r["consulta"] and not is_brand(r["consulta"], brand)}
    pages: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    moves = []
    for k in set(pc) | set(cc):
        a, b = pc.get(k), cc.get(k)
        page = (b or a)["pagina"] or "(sem página)"
        if a and b:
            ctr_a = a["cliques"] / a["impressoes"] if a["impressoes"] else a["ctr"]
            ctr_b = b["cliques"] / b["impressoes"] if b["impressoes"] else b["ctr"]
            demand = (b["impressoes"] - a["impressoes"]) * ctr_a
            ctr_part = b["impressoes"] * (ctr_b - ctr_a)
            moved = abs(b["posicao"] - a["posicao"]) >= max(0.5, 0.1 * a["posicao"])
            pages[page]["demanda"] += demand
            pages[page]["posicao" if moved else "ctr_mesma_posicao"] += ctr_part
            if max(a["impressoes"], b["impressoes"]) >= min_imp and abs(a["posicao"] - b["posicao"]) >= 0.5:
                moves.append({"consulta": b["consulta"], "pagina": page, "antes": round(a["posicao"], 1),
                              "depois": round(b["posicao"], 1), "variacao": round(a["posicao"] - b["posicao"], 1),
                              "impressoes": int(b["impressoes"])})
        elif a:
            pages[page]["sumiram"] -= a["cliques"]
        else:
            pages[page]["novas"] += b["cliques"]
        pages[page]["total"] += (b["cliques"] if b else 0) - (a["cliques"] if a else 0)
    table = []
    for page, v in pages.items():
        row = {"pagina": page}
        for f in ("total", "demanda", "posicao", "ctr_mesma_posicao", "sumiram", "novas"):
            row[f] = round(v.get(f, 0.0), 1)
        table.append(row)
    table = [t for t in table if any(t[f] for f in ("total", "demanda", "posicao", "ctr_mesma_posicao", "sumiram", "novas"))]
    table.sort(key=lambda r: r["total"])
    down = sorted([m for m in moves if m["variacao"] < 0], key=lambda m: m["variacao"])
    up = sorted([m for m in moves if m["variacao"] > 0], key=lambda m: -m["variacao"])
    return {"paginas": table[:top] + [r for r in table[-top:] if r not in table[:top]],
            "mais_cairam": down[:top], "mais_subiram": up[:top]}


def parse_window(value: Optional[str]) -> Optional[Tuple[dt.date, dt.date]]:
    if not value:
        return None
    try:
        a, b = value.split(":")
        da, db = parse_date(a.strip()), parse_date(b.strip())
    except ValueError:
        raise ValueError(f"janela inválida: {value} (use AAAA-MM-DD:AAAA-MM-DD)")
    if not da or not db:
        raise ValueError(f"janela inválida: {value} (use AAAA-MM-DD:AAAA-MM-DD)")
    return da, db


def window_warnings(windows: List[Tuple[str, Tuple[dt.date, dt.date]]]) -> List[str]:
    warns = []
    try:
        events = load_events()
    except (OSError, ValueError):
        events = []
    for label, (a, b) in windows:
        if a <= ANOMALY[1] and b >= ANOMALY[0]:
            warns.append(f"A {label} toca a anomalia de impressões do Search Console (13/05/2025 a 27/04/2026): "
                         "compare cliques; impressões, CTR e posição dessa época não são comparáveis.")
        for e in events:
            if e.get("tipo") not in ("core", "spam"):
                continue
            s = parse_date(e.get("inicio") or "")
            f = parse_date(e.get("fim") or "") or (s + dt.timedelta(days=21) if s else None)
            if s and f and s <= b and f >= a:
                warns.append(f"A {label} cruza '{e.get('nome')}' ({e.get('inicio')} a {e.get('fim') or 'em andamento'}): "
                             "não atribua a variação ao seu trabalho sem olhar essa atualização.")
    return warns


def fmt_int(v) -> str:
    return "–" if v is None else f"{int(round(v)):,}".replace(",", ".")


def to_md(r: Dict[str, Any]) -> str:
    out = [f"# Plano de ranqueamento ({r['linhas']} linhas)", ""]
    for w in r.get("avisos", []):
        out.append(f"> ⚠ {w}")
    if r.get("avisos"):
        out.append("")
    curve = {k: v for k, v in r["curva_ctr_do_site"].items() if v is not None}
    if curve:
        out += ["CTR do próprio site por posição (sem marca): " + ", ".join(f"{k}: {v:.1%}" for k, v in curve.items()), ""]
    else:
        out += ["Sem volume para medir a curva de CTR do site: as estimativas de cliques ficam vazias (ordem por impressões).", ""]
    out += ["## Onde estão as consultas", "", "| Faixa | Consultas | Impressões | Cliques |", "|---|---|---|---|"]
    order = ["1-3", "4-10", "11-20", "21-50", "51-100", "100+"]
    for b in order:
        if b in r["por_faixa"]:
            v = r["por_faixa"][b]
            out.append(f"| {b} | {v['consultas']} | {fmt_int(v['impressoes'])} | {fmt_int(v['cliques'])} |")
    out.append("")
    if r.get("diagnostico"):
        d = r["diagnostico"]
        out += ["## Diagnóstico do conjunto", "",
                f"{d['parcela_alem_da_50']:.0%} das impressões estão além da posição 50 e {d['parcela_top20']:.0%} no top 20. "
                + d["texto"], ""]
    if r.get("paginas"):
        out += ["## Por página (sem marca)", "", "| Página | Consultas | Impressões | Cliques | Posição média | Consulta principal |",
                "|---|---|---|---|---|---|"]
        for p in r["paginas"]:
            mc = p["melhor_consulta"] or {}
            out.append(f"| {p['pagina'] or '(sem página)'} | {p['consultas']} | {fmt_int(p['impressoes'])} | "
                       f"{fmt_int(p['cliques'])} | {p.get('posicao_media') or '-'} | "
                       f"{mc.get('consulta', '-')} (pos. {mc.get('posicao', '-')}) |")
        out.append("")
    if r.get("foco"):
        f = r["foco"]
        out += [f"## Foco: \"{f['alvo']}\"", ""]
        for it in f["linhas"] or []:
            out.append(f"- {it['consulta']} → {it['pagina'] or '(sem página)'}: pos. {it['posicao']}, "
                       f"{it['impressoes']} impr., {it['cliques']} cliques · {it['trabalho']}")
        if not f["linhas"]:
            out.append("- Nenhuma linha com essa consulta: a página não aparece nem nas 100 primeiras ou a consulta "
                       "tem pouca busca. Trate como página nova (modo C) ou reposicionamento.")
        out.append("")
    out += ["## Sprint: o que trabalhar primeiro", ""]
    if not r["sprint"]:
        out.append("Nada acima do mínimo de impressões. Baixe o --min-impressoes ou use uma janela maior.")
    explained: Dict[str, int] = {}
    for i, it in enumerate(r["sprint"], 1):
        extra = it["cliques_extras_estimados"]
        if not extra:
            gain = ""
        elif it["faixa"] == "1-3":
            gain = f" · +{fmt_int(extra)} cliques/período se o CTR voltar ao padrão do site nessa posição"
        else:
            gain = f" · +{fmt_int(extra)} cliques/período se chegar à posição 3"
        if it["faixa"] in ("21-50", "51-100") and not it["volume"]:
            gain += " · impressões subestimam a demanda nesta faixa (informe --volume)"
        out += [f"{i}. **{it['consulta']}** → {it['pagina'] or '(sem página)'}",
                f"   pos. {it['posicao']} ({it['faixa']}) · {it['impressoes']} impr. · CTR {it['ctr']:.1%}{gain}",
                (f"   Trabalho: {it['trabalho']} (como no item {explained[it['faixa']]})."
                 if it["faixa"] in explained else f"   Trabalho: {it['trabalho']}. {it['como']}")]
        explained.setdefault(it["faixa"], i)
    out.append("")
    if r["pagina_errada"]:
        out += ["## Página errada ranqueando (pelo mapa de palavras-chave)", ""]
        for w in r["pagina_errada"]:
            out.append(f"- \"{w['consulta']}\": o mapa diz {w['url_do_mapa']}, mas quem aparece é {w['url_que_ranqueia']} "
                       f"(pos. {w['posicao']}). Reforce a página certa (links internos com essa âncora, conteúdo) ou "
                       "assuma a que o Google escolheu.")
        out.append("")
    if r["canibalizacao"]:
        out += ["## Canibalização (escolha uma dona por consulta)", ""]
        for c in r["canibalizacao"]:
            pages = " | ".join(f"{p['pagina']} (pos. {p['posicao']}, {p['impressoes']} impr.)" for p in c["paginas"][:4])
            out.append(f"- {c['consulta']}: {pages}")
        out.append("")
    if r.get("comparacao"):
        c = r["comparacao"]
        out += ["## O que mudou entre as janelas (cliques, sem marca)", "",
                "| Página | Total | Demanda | Posição | CTR na mesma posição | Consultas que sumiram | Novas |",
                "|---|---|---|---|---|---|---|"]
        for p in c["paginas"]:
            out.append(f"| {p['pagina']} | {p['total']:+.0f} | {p['demanda']:+.0f} | {p['posicao']:+.0f} | "
                       f"{p['ctr_mesma_posicao']:+.0f} | {p['sumiram']:+.0f} | {p['novas']:+.0f} |")
        out += ["", "Leitura: demanda = mais/menos gente buscando; posição = subiu/desceu; CTR na mesma posição = "
                "snippet, recursos da SERP ou resposta de IA tirando o clique.", ""]
        if c["mais_subiram"]:
            out += ["Mais subiram: " + "; ".join(f"{m['consulta']} ({m['antes']} → {m['depois']})" for m in c["mais_subiram"][:10]), ""]
        if c["mais_cairam"]:
            out += ["Mais caíram: " + "; ".join(f"{m['consulta']} ({m['antes']} → {m['depois']})" for m in c["mais_cairam"][:10]), ""]
    out.append("Registre a linha de base de cada item no templates/sprint-de-ranqueamento.md e espere 3 a 4 semanas "
               "antes de julgar ou mexer de novo.")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", help="exportação atual (consulta + página)")
    ap.add_argument("--anterior", help="exportação da janela anterior, mesmo formato")
    ap.add_argument("--janela", help="datas da exportação atual AAAA-MM-DD:AAAA-MM-DD (para avisos)")
    ap.add_argument("--janela-anterior", help="datas da exportação anterior AAAA-MM-DD:AAAA-MM-DD")
    ap.add_argument("--mapa", help="mapa de palavras-chave (palavra_principal, url, prioridade opcional)")
    ap.add_argument("--volume", help="CSV com palavra e volume de busca (de ferramenta), para posições acima de 20")
    ap.add_argument("--alvo", help="consulta (ou trecho) para examinar em detalhe")
    ap.add_argument("--marca", action="append", default=[], help="termo de marca (pode repetir); fica fora da curva e do plano")
    ap.add_argument("--min-impressoes", type=int, default=50)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--format", choices=["md", "json"], default="md")
    args = ap.parse_args()
    brand = [normalize(b) for b in args.marca]
    try:
        rows = load_gsc(args.csv)
        prev = load_gsc(args.anterior) if args.anterior else None
        mapa = load_map(args.mapa) if args.mapa else None
        volume = load_volume(args.volume) if args.volume else None
        windows = []
        for label, val in (("janela atual", args.janela), ("janela anterior", args.janela_anterior)):
            w = parse_window(val)
            if w:
                windows.append((label, w))
    except (OSError, ValueError) as err:
        print(f"erro: {err}", file=sys.stderr)
        sys.exit(2)
    r = plan(rows, brand, args.min_impressoes, args.top, mapa, volume, args.alvo)
    r["avisos"] = window_warnings(windows)
    if prev is not None:
        r["comparacao"] = decompose(rows, prev, brand, args.min_impressoes, args.top)
        if not windows:
            r["avisos"].append("Informe --janela e --janela-anterior para checar core updates e a anomalia de "
                               "impressões do Search Console (13/05/2025 a 27/04/2026) no período comparado.")
    print(json.dumps(r, ensure_ascii=False, indent=2, default=str) if args.format == "json" else to_md(r))


if __name__ == "__main__":
    main()
