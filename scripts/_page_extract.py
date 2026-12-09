"""Extração de conteúdo de página para os scripts de ranqueamento (serp_gap.py e internal_links.py).

Só biblioteca padrão. Separa o que está no conteúdo principal do que está em menu, cabeçalho,
rodapé e barra lateral, porque link e texto de template pesam diferente do texto do corpo.
"""
from __future__ import annotations

import json
import re
import unicodedata
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Set

TEMPLATE_ZONES = {"nav", "header", "footer", "aside"}
SKIP_TAGS = {"script", "style", "noscript", "template", "svg"}
BLOCK_TAGS = {"p", "li", "td", "th", "dd", "dt", "blockquote", "figcaption", "h1", "h2", "h3", "h4", "h5", "h6"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

STOPWORDS = set("""
a o as os um uma uns umas de do da dos das em no na nos nas por para pra com sem sob sobre entre ate até
e ou mas que se como qual quais quando onde quem porque por que é são ser foi era está estão ter tem têm
seu sua seus suas meu minha nosso nossa este esta isso isto esse essa aquele aquela mais menos muito
muita muitos muitas já não sim também ao aos à às pelo pela pelos pelas lhe eles elas ele ela você vocês
the a an of to in on for with without by from and or but is are was were be been being it its this that
these those your you our we they their how what why when where which who can should does do vs
quanto quanta quantos quantas pode posso devo fazer faz sobre aqui veja saiba confira clique
funciona tudo guia completo completa dicas saber precisa precisam existe existem
""".split())


def fold(text: str) -> str:
    """Minúsculas, sem acento, espaços normalizados (para comparar termos)."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s-]", " ", text)).strip()


def terms(text: str, max_n: int = 2) -> Set[str]:
    """Unigramas (4+ letras) e bigramas sem stopwords nas pontas."""
    words = [w for w in fold(text).split() if not w.isdigit()]
    out: Set[str] = set()
    for i, w in enumerate(words):
        if len(w) >= 4 and w not in STOPWORDS:
            out.add(w)
        if max_n >= 2 and i + 1 < len(words):
            a, b = w, words[i + 1]
            if a not in STOPWORDS and b not in STOPWORDS and len(a) >= 3 and len(b) >= 3:
                out.add(f"{a} {b}")
    return out


class PageExtract(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.lang = ""
        self.canonical = ""
        self.robots = ""
        self.metas: Dict[str, str] = {}
        self.headings: List[Dict[str, Any]] = []
        self.links: List[Dict[str, str]] = []
        self.blocks: List[str] = []           # parágrafos/itens do conteúdo principal
        self.body_parts: List[str] = []       # todo texto do conteúdo principal
        self.template_parts: List[str] = []   # texto de menu/rodapé/cabeçalho
        self.jsonld_raw: List[str] = []
        self.counts = {"table": 0, "ul": 0, "ol": 0, "img": 0, "video": 0, "form_inputs": 0, "details": 0}
        self._stack: List[Any] = []  # (tag, zona efetiva)
        self._skip = 0
        self._in_title = False
        self._heading: Optional[List[Any]] = None
        self._link: Optional[Dict[str, Any]] = None
        self._block: Optional[List[str]] = None
        self._jsonld: Optional[List[str]] = None

    # -- zona atual ---------------------------------------------------------------------------
    def zone(self) -> str:
        for _tag, eff in reversed(self._stack):
            if eff in TEMPLATE_ZONES:
                return eff
        return "corpo"

    def handle_starttag(self, tag: str, attrs_list) -> None:
        attrs = {k.lower(): (v or "") for k, v in attrs_list}
        if tag == "script" and attrs.get("type", "").lower() == "application/ld+json":
            self._jsonld = []
        if tag in SKIP_TAGS:
            self._skip += 1
            return
        role = attrs.get("role", "").lower()
        effective = tag
        if role in ("navigation",):
            effective = "nav"
        elif role in ("banner",):
            effective = "header"
        elif role in ("contentinfo",):
            effective = "footer"
        elif role in ("complementary",):
            effective = "aside"
        if tag not in VOID:
            self._stack.append((tag, effective))
        if tag == "html":
            self.lang = attrs.get("lang", "")
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = (attrs.get("name") or attrs.get("property") or "").lower()
            if key:
                self.metas[key] = attrs.get("content", "")
                if key in ("robots", "googlebot"):
                    self.robots += " " + attrs.get("content", "")
        elif tag == "link" and "canonical" in attrs.get("rel", "").lower().split():
            self.canonical = attrs.get("href", "")
        elif tag in ("h1", "h2", "h3", "h4"):
            self._heading = [tag, []]
        elif tag == "a" and attrs.get("href"):
            self._link = {"href": attrs["href"], "rel": attrs.get("rel", ""), "zona": self.zone(), "texto": []}
        elif tag in ("table", "ul", "ol", "img", "details"):
            if self.zone() == "corpo":
                self.counts[tag] += 1
        elif tag in ("video", "iframe"):
            src = attrs.get("src", "")
            if tag == "video" or re.search(r"youtube|vimeo|wistia|loom", src, re.I):
                self.counts["video"] += 1
        elif tag in ("input", "select", "textarea"):
            if attrs.get("type", "").lower() not in ("hidden", "submit", "button", "search"):
                self.counts["form_inputs"] += 1
        if tag in BLOCK_TAGS and self.zone() == "corpo":
            self._block = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._jsonld is not None:
            self.jsonld_raw.append("".join(self._jsonld))
            self._jsonld = None
        if tag in SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
            return
        if tag == "title":
            self._in_title = False
        if self._heading is not None and tag == self._heading[0]:
            text = re.sub(r"\s+", " ", "".join(self._heading[1])).strip()
            if text:
                self.headings.append({"nivel": tag, "texto": text, "zona": self.zone()})
            self._heading = None
        if tag == "a" and self._link is not None:
            self._link["texto"] = re.sub(r"\s+", " ", "".join(self._link["texto"])).strip()
            self.links.append(self._link)
            self._link = None
        if tag in BLOCK_TAGS and self._block is not None:
            text = re.sub(r"\s+", " ", "".join(self._block)).strip()
            if text:
                self.blocks.append(text)
            self._block = None
        if tag not in VOID:
            # fecha até a tag correspondente (HTML malformado é comum)
            for i in range(len(self._stack) - 1, -1, -1):
                if self._stack[i][0] == tag:
                    del self._stack[i:]
                    break

    def handle_data(self, data: str) -> None:
        if self._jsonld is not None:
            self._jsonld.append(data)
            return
        if self._skip:
            return
        if self._in_title:
            self.title += data
            return
        if self._heading is not None:
            self._heading[1].append(data)
        if self._link is not None:
            self._link["texto"].append(data)
        if self._block is not None:
            self._block.append(data)
        if self.zone() == "corpo":
            self.body_parts.append(data)
        else:
            self.template_parts.append(data)

    # -- resultados ---------------------------------------------------------------------------
    def body_text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self.body_parts)).strip()

    def schema(self) -> Dict[str, Any]:
        types: List[str] = []
        dates: List[str] = []

        def walk(node: Any) -> None:
            if isinstance(node, dict):
                t = node.get("@type")
                if isinstance(t, str):
                    types.append(t)
                elif isinstance(t, list):
                    types.extend(str(x) for x in t)
                for key in ("dateModified", "datePublished"):
                    if isinstance(node.get(key), str):
                        dates.append(node[key])
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        for raw in self.jsonld_raw:
            try:
                walk(json.loads(raw))
            except ValueError:
                continue
        return {"tipos": sorted(set(types)), "datas": dates}


def extract(html: str) -> Dict[str, Any]:
    p = PageExtract()
    p.feed(html)
    p.close()
    sch = p.schema()
    body = p.body_text()
    dates = list(sch["datas"])
    for key in ("article:modified_time", "article:published_time", "og:updated_time"):
        if p.metas.get(key):
            dates.append(p.metas[key])
    return {
        "title": re.sub(r"\s+", " ", p.title).strip(),
        "lang": p.lang,
        "canonical": p.canonical,
        "noindex": bool(re.search(r"\b(noindex|none)\b", p.robots.lower())),
        "description": p.metas.get("description", ""),
        "h1": [h["texto"] for h in p.headings if h["nivel"] == "h1"],
        "headings": [h for h in p.headings if h["zona"] == "corpo"],
        "links": p.links,
        "blocos": p.blocks,
        "texto": body,
        "palavras": len(body.split()),
        "contagens": dict(p.counts),
        "schema_tipos": sch["tipos"],
        "datas": sorted({d[:10] for d in dates if re.match(r"\d{4}-\d{2}-\d{2}", d)}),
    }


PRODUCT_RE = re.compile(r"\b(adicionar ao carrinho|comprar agora|add to cart|buy now|em estoque|in stock)\b", re.I)
LIST_RE = re.compile(r"\b(vs\.?|versus|melhores|top \d+|\d+ melhores|best|alternativas?|alternatives?|comparativo|comparação|ranking)\b", re.I)
TOOL_RE = re.compile(r"\b(calculadora|simulador|calculator|gerador|generator|ferramenta gratuita|free tool)\b", re.I)
SERVICE_RE = re.compile(r"\b(orçamento|orcamento|agende|agendar|contrate|contratar|solicite|fale conosco|"
                        r"atendimento|get a quote|book a call|free estimate|schedule)\b|wa\.me/|whatsapp", re.I)

PAGE_TYPES = ["produto", "categoria", "comparativo/lista", "ferramenta", "local", "servico", "artigo", "outro"]


def guess_page_type(info: Dict[str, Any]) -> str:
    """Classificação heurística do tipo de página. Use a coluna 'tipo' do CSV para corrigir à mão."""
    types = {t.lower() for t in info.get("schema_tipos", [])}
    head = " ".join([info.get("title", "")] + info.get("h1", []))
    text = info.get("texto", "")
    hrefs = " ".join(l.get("href", "") for l in info.get("links", []))
    if "product" in types or (PRODUCT_RE.search(text) and "offer" in types):
        return "produto"
    if PRODUCT_RE.search(text) and len(re.findall(r"R\$\s?\d|US\$\s?\d|\$\d", text)) >= 6:
        return "categoria"
    if LIST_RE.search(head) or "itemlist" in types:
        return "comparativo/lista"
    if TOOL_RE.search(head) or info.get("contagens", {}).get("form_inputs", 0) >= 3:
        return "ferramenta"
    if types & {"localbusiness", "dentist", "physician", "attorney", "restaurant", "store", "homeandconstructionbusiness",
                "plumber", "electrician", "roofingcontractor", "generalcontractor", "medicalclinic", "realestateagent"}:
        return "local"
    if types & {"article", "blogposting", "newsarticle"}:
        return "artigo"
    if "service" in types or SERVICE_RE.search(text + " " + hrefs):
        return "servico" if info.get("palavras", 0) < 1500 else "artigo"
    if info.get("palavras", 0) >= 700:
        return "artigo"
    return "outro"
