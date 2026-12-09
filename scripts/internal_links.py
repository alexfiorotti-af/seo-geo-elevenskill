#!/usr/bin/env python3
"""Links internos para ranquear: quanto apoio a página-alvo recebe do próprio site e de onde tirar
mais (modo J, references/14-ranqueamento.md).

Link interno contextual (no corpo do texto, com âncora que descreve o destino) é a alavanca de
ranqueamento mais barata e a mais esquecida: não depende de ninguém de fora e é o caminho pelo qual
a autoridade das páginas fortes do site chega à página que você quer subir.

Rastreia o site pelos links internos (sem JavaScript, respeitando o robots.txt) e separa link do
corpo de link de menu, cabeçalho, rodapé e barra lateral.

Com --alvo e --termo:
  - links contextuais que a página-alvo recebe hoje, de quais páginas e com quais âncoras;
  - profundidade (cliques desde a página inicial);
  - OPORTUNIDADES: páginas que já falam do termo no corpo e não linkam para a página-alvo,
    ordenadas pela força da página doadora (links internos que ela recebe), com o trecho onde
    o link entra e a âncora sugerida;
  - âncoras repetidas demais (mesma âncora exata em quase todos os links) e âncoras genéricas.

Sem --alvo: páginas indexáveis com menos de --min-contextuais links contextuais de entrada e as
páginas que mais recebem links (doadoras naturais).

Uso:
  python3 internal_links.py https://seusite.com.br --alvo https://seusite.com.br/limpeza-de-pele/ \
      --termo "limpeza de pele" --termo "pele oleosa"
  python3 internal_links.py https://seusite.com.br --max-paginas 800 --format json
  python3 internal_links.py https://seusite.com.br --alvo URL --termo "x" --links-externos Paginas-mais-linkadas.csv

Com --links-externos (exportação "Páginas com mais links" do Search Console, em Links), as doadoras
são ordenadas primeiro pelos sites externos que linkam para elas: é por elas que entra autoridade
de fora, e o link interno é o que leva essa autoridade até a página-alvo.

Saída: 0 ok; 1 se a página-alvo tem menos links contextuais que o mínimo; 2 falha de uso ou rede.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
from collections import Counter, defaultdict, deque
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _page_extract import extract, fold  # noqa: E402
from _seo_common import fetch, find_column, host_key, read_csv  # noqa: E402
from check_robots import parse_robots, robots_url, select_group  # noqa: E402
from crawl_site import NON_HTML_EXT, UA_TOKEN, allowed, clean, is_internal  # noqa: E402

GENERIC_ANCHORS = {"clique aqui", "aqui", "saiba mais", "leia mais", "veja mais", "confira", "acesse", "link",
                   "click here", "here", "read more", "learn more", "more", "ver mais", "mais"}


def norm_url(url: str) -> str:
    u = clean(url)
    parts = urllib.parse.urlsplit(u)
    path = parts.path or "/"
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc.lower(), path, parts.query, ""))


def crawl(start: str, max_pages: int, delay: float, respect_robots: bool = True) -> Dict[str, Dict[str, Any]]:
    site = host_key(start)
    rules = None
    if respect_robots:
        try:
            rf = fetch(robots_url(start))
            if rf.status == 200:
                groups, _ = parse_robots(rf.text())
                rules = select_group(groups, UA_TOKEN)
        except OSError:
            pass
    start_n = norm_url(start)
    pages: Dict[str, Dict[str, Any]] = {}
    queue = deque([(start_n, 0)])
    seen = {start_n}
    while queue and len(pages) < max_pages:
        url, depth = queue.popleft()
        if rules is not None and not allowed(rules, url):
            continue
        if delay:
            time.sleep(delay)
        try:
            f = fetch(url)
        except OSError as err:
            pages[url] = {"url": url, "status": None, "erro": str(err), "profundidade": depth}
            continue
        final = norm_url(f.final_url or url)
        rec = {"url": url, "final": final, "status": f.status, "profundidade": depth}
        pages[url] = rec
        if final != url:
            rec["redireciona"] = True
            if not is_internal(final, site) or final in pages:
                continue
            url = final
            rec = {"url": url, "final": final, "status": f.status, "profundidade": depth}
            pages[url] = rec
            seen.add(url)
        if f.status != 200 or "html" not in f.headers.get("content-type", "").lower():
            continue
        info = extract(f.text())
        canon = info["canonical"]
        rec.update(html=True, title=info["title"], noindex=info["noindex"], blocos=info["blocos"],
                   texto=fold(info["texto"]),
                   canonical=norm_url(urllib.parse.urljoin(url, canon)) if canon else None, links=[])
        for link in info["links"]:
            href = link["href"].strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
                continue
            target = norm_url(urllib.parse.urljoin(url, href))
            if not is_internal(target, site):
                continue
            rec["links"].append({"destino": target, "ancora": link["texto"], "zona": link["zona"],
                                 "nofollow": "nofollow" in link["rel"].lower()})
            if target not in seen and not urllib.parse.urlsplit(target).query \
                    and not NON_HTML_EXT.search(urllib.parse.urlsplit(target).path):
                seen.add(target)
                queue.append((target, depth + 1))
    return pages


def build_graph(pages: Dict[str, Dict[str, Any]]):
    redirects = {u: p["final"] for u, p in pages.items() if p.get("redireciona")}
    inbound: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for u, p in pages.items():
        for link in p.get("links", []):
            dest = redirects.get(link["destino"], link["destino"])
            if dest == u:
                continue
            inbound[dest].append({"origem": u, **link})
    return inbound


def indexable(p: Dict[str, Any]) -> bool:
    return bool(p.get("html")) and not p.get("noindex") and (not p.get("canonical") or p["canonical"] == p["url"])


def snippet(block: str, term: str) -> str:
    fb = fold(block)
    i = fb.find(term)
    if i < 0:
        return block[:160]
    start = max(0, i - 70)
    return ("…" if start else "") + block[start:start + 180].strip() + ("…" if start + 180 < len(block) else "")


def load_external(path: str) -> Dict[str, int]:
    """Exportação de Links do Search Console (páginas mais linkadas): URL + sites/links de entrada."""
    rows = read_csv(path)
    ucol = find_column(rows, ["páginas com mais links", "paginas com mais links", "página de destino", "url", "pagina",
                              "página", "top linked pages", "target page", "page"], want_url=True)
    ncol = find_column(rows, ["sites com links", "sites que fazem link", "linking sites", "links de entrada",
                              "links externos", "incoming links", "links"])
    if not ucol or not ncol:
        raise ValueError("o CSV de links externos precisa da URL e do número de sites/links")
    out: Dict[str, int] = {}
    for r in rows:
        u = (r.get(ucol) or "").strip()
        raw = re.sub(r"[^\d]", "", r.get(ncol) or "")
        if u:
            out[norm_url(u)] = int(raw) if raw else 0
    return out


def analyze(pages, start: str, alvo: Optional[str], termos: List[str], min_ctx: int, top: int,
            external: Optional[Dict[str, int]] = None) -> Dict[str, Any]:
    external = external or {}
    inbound = build_graph(pages)
    html_pages = {u: p for u, p in pages.items() if p.get("html")}
    strength = {u: len({l["origem"] for l in inbound.get(u, [])}) for u in html_pages}
    strength_ctx = {u: len({l["origem"] for l in inbound.get(u, []) if l["zona"] == "corpo"}) for u in html_pages}

    def ctx_in(u: str) -> List[Dict[str, Any]]:
        return [l for l in inbound.get(u, []) if l["zona"] == "corpo"]

    result: Dict[str, Any] = {"inicio": start, "paginas_lidas": len(html_pages)}
    findings: List[Dict[str, Any]] = []

    def add(level, msg, items=None):
        findings.append({"nivel": level, "mensagem": msg, "itens": items or []})

    if alvo:
        target = norm_url(alvo)
        tp = html_pages.get(target)
        ctx = ctx_in(target)
        ctx_sources = sorted({l["origem"] for l in ctx})
        all_sources = sorted({l["origem"] for l in inbound.get(target, [])})
        anchors = Counter(l["ancora"].strip() for l in ctx if l["ancora"].strip())
        result["alvo"] = {
            "url": target, "encontrada_no_rastreio": tp is not None,
            "profundidade": tp["profundidade"] if tp else None,
            "links_contextuais": len(ctx_sources), "links_totais": len(all_sources),
            "origens_contextuais": ctx_sources, "ancoras": anchors.most_common(),
        }
        if tp is None:
            add("ERRO", "A página-alvo não foi encontrada pelos links internos (órfã para o robô) ou está além do "
                        "limite de páginas do rastreio. Link a página a partir da home ou de uma página de serviço.")
        elif tp.get("noindex"):
            add("ERRO", "A página-alvo tem noindex: ela não vai ranquear enquanto isso não sair.")
        if tp and tp["profundidade"] > 3:
            add("AVISO", f"A página-alvo está a {tp['profundidade']} cliques da página inicial. Aproxime: link a "
                         "partir de uma página de nível 1 ou 2.")
        if len(ctx_sources) < min_ctx:
            add("AVISO", f"A página-alvo recebe {len(ctx_sources)} link(s) contextual(is) no corpo do texto "
                         f"(mínimo recomendado: {min_ctx}). Links só de menu/rodapé dizem pouco sobre o assunto.")
        generic = [a for a in anchors if fold(a) in GENERIC_ANCHORS]
        if generic:
            add("AVISO", "Âncoras genéricas apontando para a página-alvo (troque por texto que descreva o destino):",
                generic)
        total_anchor = sum(anchors.values())
        if total_anchor >= 5:
            a, k = anchors.most_common(1)[0]
            if k / total_anchor > 0.8:
                add("INFO", f"A mesma âncora exata (\"{a}\") em {k} de {total_anchor} links. Varie com sinônimos e "
                            "frases naturais; dentro do próprio site isso não é penalizado, mas âncora variada cobre "
                            "mais formas de buscar o assunto.")
        # oportunidades
        folded_terms = [fold(t) for t in termos if fold(t)]
        opps = []
        if folded_terms:
            linking = set(ctx_sources)  # quem só linka pelo menu ainda pode ganhar um link no texto
            for u, p in html_pages.items():
                if u == target or u in linking or not indexable(p):
                    continue
                hit_term = next((t for t in folded_terms if f" {t} " in f" {p.get('texto', '')} "), None)
                if not hit_term:
                    continue
                block = next((b for b in p.get("blocos", []) if hit_term in fold(b)), "")
                opps.append({"pagina_doadora": u, "titulo": p.get("title", ""), "forca": strength.get(u, 0),
                             "forca_contextual": strength_ctx.get(u, 0), "links_externos": external.get(u),
                             "profundidade": p["profundidade"], "termo": hit_term,
                             "trecho": snippet(block, hit_term) if block else "",
                             "ancora_sugerida": hit_term})
            opps.sort(key=lambda o: (-(o["links_externos"] or 0), -o["forca_contextual"], -o["forca"], o["profundidade"]))
        result["oportunidades"] = opps[:top]
        if opps:
            add("AVISO", f"{len(opps)} página(s) já falam do assunto e não linkam para a página-alvo. Comece pelas mais fortes:",
                [f"{o['pagina_doadora']} (recebe {o['forca_contextual']} links no texto, {o['forca']} no total) · \"{o['trecho'][:120]}\"" for o in opps[:10]])
        elif folded_terms:
            add("INFO", "Nenhuma página do site menciona os termos sem linkar para a página-alvo. Se ainda faltam links, "
                        "crie conteúdo de apoio do mesmo tema (cluster) que linke para ela.")
    else:
        weak = sorted([(u, len({l['origem'] for l in ctx_in(u)})) for u, p in html_pages.items()
                       if indexable(p) and u != norm_url(start)], key=lambda x: x[1])
        weak = [w for w in weak if w[1] < min_ctx]
        result["fracas"] = [{"url": u, "links_contextuais": n} for u, n in weak[:top]]
        if weak:
            add("AVISO", f"{len(weak)} página(s) indexável(is) com menos de {min_ctx} links contextuais de entrada:",
                [f"{u} ({n})" for u, n in weak[:20]])
    hubs = sorted(html_pages, key=lambda u: (-strength_ctx.get(u, 0), -strength.get(u, 0)))[:10]
    result["mais_fortes"] = [{"url": u, "links_internos_recebidos": strength.get(u, 0),
                              "links_contextuais_recebidos": strength_ctx.get(u, 0)} for u in hubs]
    result["achados"] = findings
    return result


def to_md(r: Dict[str, Any]) -> str:
    out = [f"# Links internos ({r['paginas_lidas']} páginas lidas a partir de {r['inicio']})", ""]
    if "alvo" in r:
        a = r["alvo"]
        out += [f"Página-alvo: {a['url']}",
                f"Profundidade: {a['profundidade'] if a['profundidade'] is not None else 'não encontrada'} · "
                f"links contextuais de {a['links_contextuais']} página(s) · links totais de {a['links_totais']}", ""]
        if a["ancoras"]:
            out += ["Âncoras atuais: " + "; ".join(f"\"{t}\" ×{k}" for t, k in a["ancoras"][:10]), ""]
    for f in r["achados"]:
        out.append(f"## {f['nivel']}: {f['mensagem']}")
        out += [f"- {i}" for i in f["itens"]] + [""]
    if r.get("oportunidades"):
        out += ["## Onde colocar os links (do mais forte para o mais fraco)", "",
                "| Página doadora | Links que recebe (texto/total) | Âncora sugerida | Trecho |", "|---|---|---|---|"]
        for o in r["oportunidades"]:
            ext = f" · {o['links_externos']} sites" if o.get("links_externos") else ""
            out.append(f"| {o['pagina_doadora']} | {o['forca_contextual']}/{o['forca']}{ext} | {o['ancora_sugerida']} | {o['trecho'][:110].replace('|', '/')} |")
        out.append("")
    out += ["Páginas que mais recebem links internos (doadoras naturais): " +
            ", ".join(f"{h['url']} ({h['links_contextuais_recebidos']} no texto, {h['links_internos_recebidos']} no total)"
                      for h in r["mais_fortes"][:5])]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inicio", help="URL inicial (normalmente a home)")
    ap.add_argument("--alvo", help="URL da página que você quer subir")
    ap.add_argument("--termo", action="append", default=[], help="assunto/consulta da página-alvo (pode repetir)")
    ap.add_argument("--max-paginas", type=int, default=300)
    ap.add_argument("--atraso", type=float, default=0.2)
    ap.add_argument("--min-contextuais", type=int, default=3)
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--links-externos", help="CSV do Search Console com as páginas mais linkadas (URL + sites)")
    ap.add_argument("--ignorar-robots", action="store_true")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    args = ap.parse_args()
    if not args.inicio.lower().startswith(("http://", "https://")):
        print("erro: informe a URL inicial com http(s)://", file=sys.stderr)
        sys.exit(2)
    try:
        external = load_external(args.links_externos) if args.links_externos else None
    except (OSError, ValueError) as err:
        print(f"erro: {err}", file=sys.stderr)
        sys.exit(2)
    try:
        pages = crawl(args.inicio, args.max_paginas, args.atraso, not args.ignorar_robots)
    except OSError as err:
        print(f"erro de rede: {err}", file=sys.stderr)
        sys.exit(2)
    if not any(p.get("html") for p in pages.values()):
        print("erro: nenhuma página HTML lida (bloqueio, erro de rede ou site só com JavaScript)", file=sys.stderr)
        sys.exit(2)
    r = analyze(pages, args.inicio, args.alvo, args.termo, args.min_contextuais, args.top, external)
    print(json.dumps(r, ensure_ascii=False, indent=2) if args.format == "json" else to_md(r))
    if args.alvo and r["alvo"]["links_contextuais"] < args.min_contextuais:
        sys.exit(1)


if __name__ == "__main__":
    main()
