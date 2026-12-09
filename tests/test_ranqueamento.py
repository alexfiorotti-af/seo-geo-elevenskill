"""Testes do motor de ranqueamento (modo J): rank_plan.py, serp_gap.py, internal_links.py e
_page_extract.py. Só biblioteca padrão, servidor HTTP local, sem internet.

Rodar a partir da raiz do repositório:
  python3 -m unittest discover -s tests -v
"""
import datetime as dt
import functools
import http.server
import os
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
FIX = os.path.join(ROOT, "tests", "fixtures")
sys.path.insert(0, SCRIPTS)

import _page_extract  # noqa: E402
import internal_links  # noqa: E402
import rank_plan  # noqa: E402
import serp_gap  # noqa: E402
from gsc_opportunities import load as load_gsc  # noqa: E402

RANK = os.path.join(FIX, "rank")


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


SERP = os.path.join(FIX, "serp")


class TestPageExtract(unittest.TestCase):
    HTML = ("<html lang='pt-BR'><head><title>T</title><script type='application/ld+json'>"
            "{\"@type\":\"Service\",\"dateModified\":\"2026-10-01\"}</script></head><body>"
            "<div role='navigation'><a href='/a'>Menu</a><div><a href='/b'>B</a></div></div>"
            "<main><h1>Limpeza</h1><p>Texto <a href='/x'>pele oleosa</a>.</p><h2>Quanto custa?</h2>"
            "<table><tr><td>1</td></tr></table></main><footer><a href='/c'>C</a></footer></body></html>")

    def test_zones_and_counts(self):
        r = _page_extract.extract(self.HTML)
        zones = {l["href"]: l["zona"] for l in r["links"]}
        self.assertEqual(zones, {"/a": "nav", "/b": "nav", "/x": "corpo", "/c": "footer"})
        self.assertEqual(r["h1"], ["Limpeza"])
        self.assertEqual(r["contagens"]["table"], 1)
        self.assertEqual(r["schema_tipos"], ["Service"])
        self.assertEqual(r["datas"], ["2026-10-01"])
        self.assertNotIn("Menu", r["texto"])

    def test_terms_and_fold(self):
        self.assertEqual(_page_extract.fold("Extração É ÓTIMA!"), "extracao e otima")
        t = _page_extract.terms("Quanto custa a limpeza de pele?")
        self.assertIn("limpeza", t)
        self.assertNotIn("quanto", t)

    def test_page_type(self):
        art = _page_extract.extract(read(os.path.join(SERP, "minha.html")))
        svc = _page_extract.extract(read(os.path.join(SERP, "concorrente1.html")))
        self.assertEqual(_page_extract.guess_page_type(art), "artigo")
        self.assertEqual(_page_extract.guess_page_type(svc), "servico")


class TestRankPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load_gsc(os.path.join(RANK, "atual.csv"))
        cls.prev = load_gsc(os.path.join(RANK, "anterior.csv"))
        cls.mapa = rank_plan.load_map(os.path.join(RANK, "mapa.csv"))
        cls.vol = rank_plan.load_volume(os.path.join(RANK, "volume.csv"))
        cls.r = rank_plan.plan(cls.rows, ["aurora"], 100, 50, cls.mapa, cls.vol, "limpeza de pele")

    def test_bands(self):
        self.assertEqual(rank_plan.band_of(2.0)[0], "1-3")
        self.assertEqual(rank_plan.band_of(14.2)[0], "11-20")
        self.assertEqual(rank_plan.band_of(34.0)[0], "21-50")
        self.assertEqual(rank_plan.band_of(85.3)[0], "51-100")
        self.assertEqual(rank_plan.band_of(120)[0], "100+")

    def test_curve_uses_own_site_and_excludes_brand(self):
        self.assertAlmostEqual(self.r["ctr_na_posicao_3"], 0.12, places=3)
        # a consulta de marca (pos. 1, CTR 50%) não pode inflar a posição 1
        self.assertAlmostEqual(self.r["curva_ctr_do_site"]["1"], 0.30, places=3)
        self.assertFalse(any("aurora" in it["consulta"] for it in self.r["sprint"]))

    def test_striking_estimate(self):
        it = next(i for i in self.r["sprint"] if i["consulta"] == "limpeza de pele vitoria"
                  and i["pagina"].endswith("/servicos/limpeza-de-pele/"))
        self.assertEqual(it["faixa"], "11-20")
        expected = round((0.12 - 6 / 900) * 900)
        self.assertEqual(it["cliques_extras_estimados"], expected)

    def test_deep_position_uses_volume_and_priority(self):
        it = next(i for i in self.r["sprint"] if i["consulta"] == "limpeza de pele preço")
        self.assertEqual(it["faixa"], "51-100")
        self.assertEqual(it["cliques_extras_estimados"], 120)  # 1000 × 12%
        self.assertEqual(it["peso"], 3.0)
        self.assertEqual(self.r["sprint"][0]["consulta"], "limpeza de pele preço")

    def test_low_ctr_top3(self):
        it = next(i for i in self.r["sprint"] if i["consulta"] == "limpeza de pele")
        self.assertEqual(it["faixa"], "1-3")
        self.assertIsNotNone(it["cliques_extras_estimados"])

    def test_wrong_page_and_cannibalization(self):
        self.assertTrue(any(w["consulta"] == "limpeza de pele preço" and w["url_que_ranqueia"].endswith("/blog/pele-oleosa/")
                            for w in self.r["pagina_errada"]))
        self.assertTrue(any(c["consulta"] == "limpeza de pele vitoria" and len(c["paginas"]) == 2
                            for c in self.r["canibalizacao"]))

    def test_decomposition_is_exact(self):
        d = rank_plan.decompose(self.rows, self.prev, ["aurora"], 100, 50)
        home = next(p for p in d["paginas"] if p["pagina"] == "https://ex.com.br/")
        self.assertEqual(home["total"], -50)
        self.assertEqual(home["ctr_mesma_posicao"], -50)
        svc = next(p for p in d["paginas"] if p["pagina"].endswith("/servicos/limpeza-de-pele/"))
        self.assertEqual(svc["posicao"], 3)
        for p in d["paginas"]:
            parts = p["demanda"] + p["posicao"] + p["ctr_mesma_posicao"] + p["sumiram"] + p["novas"]
            self.assertAlmostEqual(parts, p["total"], places=0)
        self.assertEqual(d["mais_subiram"][0]["consulta"], "limpeza de pele vitoria")
        self.assertEqual(d["mais_cairam"], [])

    def test_same_url(self):
        self.assertTrue(rank_plan.same_url("https://ex.com.br/", "/"))
        self.assertFalse(rank_plan.same_url("https://ex.com.br/blog/x/", "/"))
        self.assertTrue(rank_plan.same_url("https://www.ex.com.br/servicos/a/", "/servicos/a/"))
        self.assertFalse(rank_plan.same_url("https://ex.com.br/a/b/", "/b/"))

    def test_window_warnings(self):
        w = rank_plan.window_warnings([("janela anterior", (dt.date(2026, 4, 1), dt.date(2026, 4, 28)))])
        self.assertTrue(any("anomalia de impressões" in x for x in w))
        w2 = rank_plan.window_warnings([("janela atual", (dt.date(2026, 11, 1), dt.date(2026, 11, 28)))])
        self.assertTrue(any("novembro de 2026" in x for x in w2))

    def test_cli(self):
        out = subprocess.run([sys.executable, os.path.join(SCRIPTS, "rank_plan.py"), os.path.join(RANK, "atual.csv"),
                              "--marca", "aurora", "--anterior", os.path.join(RANK, "anterior.csv")],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Sprint", out.stdout)
        self.assertIn("Informe --janela", out.stdout)


class TestSerpGap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mine = serp_gap.get_page(os.path.join(SERP, "minha.html"))
        mine["tipo"] = _page_extract.guess_page_type(mine)
        comps = []
        for i in range(1, 6):
            c = serp_gap.get_page(os.path.join(SERP, f"concorrente{i}.html"))
            c["tipo"] = _page_extract.guess_page_type(c)
            comps.append(c)
        cls.r = serp_gap.analyze("limpeza de pele vitoria", mine, comps, 0.4, today=dt.date(2026, 12, 8))

    def test_type_mismatch(self):
        self.assertEqual(self.r["tipo"]["dominante"], "servico")
        self.assertEqual(self.r["tipo"]["consenso"], "forte")
        self.assertEqual(self.r["achados"][0]["nivel"], "ERRO")

    def test_gaps_and_questions(self):
        found = {g["termo"] for g in self.r["lacunas"]}
        self.assertIn("contraindicacoes", found)
        self.assertIn("extracao", found)
        self.assertNotIn("funciona", found)
        self.assertIn("Quanto custa a limpeza de pele?", self.r["perguntas"])

    def test_formats_freshness_keyword(self):
        msgs = " ".join(f["mensagem"] for f in self.r["achados"])
        self.assertIn("tabela", msgs)
        self.assertIn("Frescor", msgs)
        self.assertIn("title", msgs)
        self.assertIn("Service", self.r["schema_comum"])

    def test_cli_with_txt_list(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
            fh.write("\n".join(os.path.join(SERP, f"concorrente{i}.html") for i in range(1, 6)))
            path = fh.name
        try:
            out = subprocess.run([sys.executable, os.path.join(SCRIPTS, "serp_gap.py"), "limpeza de pele vitoria",
                                  os.path.join(SERP, "minha.html"), path], capture_output=True, text=True)
        finally:
            os.unlink(path)
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("Tipo de página divergente", out.stdout)

    def test_needs_three_competitors(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
            fh.write(os.path.join(SERP, "concorrente1.html"))
            path = fh.name
        try:
            out = subprocess.run([sys.executable, os.path.join(SCRIPTS, "serp_gap.py"), "x",
                                  os.path.join(SERP, "minha.html"), path], capture_output=True, text=True)
        finally:
            os.unlink(path)
        self.assertEqual(out.returncode, 2)


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class TestInternalLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = functools.partial(_QuietHandler, directory=os.path.join(FIX, "site_links"))
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pages = internal_links.crawl(cls.base + "/", 50, 0)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_target_and_opportunities(self):
        target = self.base + "/servicos/limpeza-de-pele/"
        r = internal_links.analyze(self.pages, self.base + "/", target, ["limpeza de pele"], 3, 20)
        self.assertEqual(r["alvo"]["links_contextuais"], 1)
        self.assertEqual(r["alvo"]["profundidade"], 1)
        donors = [o["pagina_doadora"] for o in r["oportunidades"]]
        self.assertEqual(donors[0], self.base + "/blog/pele-oleosa/")
        self.assertIn(self.base + "/sobre/", donors)
        self.assertNotIn(self.base + "/blog/acne/", donors)  # já linka no texto
        msgs = " ".join(f["mensagem"] for f in r["achados"])
        self.assertIn("Âncoras genéricas", msgs)
        self.assertIn("contextual", msgs)

    def test_external_links_reorder_donors(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as fh:
            fh.write(f"Páginas com mais links,Sites com links\n{self.base}/sobre/,12\n")
            path = fh.name
        try:
            ext = internal_links.load_external(path)
        finally:
            os.unlink(path)
        r = internal_links.analyze(self.pages, self.base + "/", self.base + "/servicos/limpeza-de-pele/",
                                   ["limpeza de pele"], 3, 20, ext)
        self.assertEqual(r["oportunidades"][0]["pagina_doadora"], self.base + "/sobre/")

    def test_weak_pages_without_target(self):
        r = internal_links.analyze(self.pages, self.base + "/", None, [], 3, 20)
        weak = {w["url"] for w in r["fracas"]}
        self.assertIn(self.base + "/sobre/", weak)
        self.assertNotIn(self.base + "/", weak)


if __name__ == "__main__":
    unittest.main()


class TestDiagnosticoDeDominio(unittest.TestCase):
    def _rows(self, positions):
        return [{"consulta": f"consulta {i}", "pagina": f"https://ex.com/p{i % 3}/", "cliques": 0,
                 "impressoes": 40, "ctr": 0.0, "posicao": p} for i, p in enumerate(positions)]

    def test_site_inteiro_alem_da_50_vira_diagnostico_de_dominio(self):
        r = rank_plan.plan(self._rows([85, 90, 72, 95, 60, 88, 91, 77, 99, 15]), [], 20, 25)
        self.assertIsNotNone(r["diagnostico"])
        self.assertEqual(r["diagnostico"]["tipo"], "dominio")
        self.assertAlmostEqual(r["diagnostico"]["parcela_alem_da_50"], 0.9)
        md = rank_plan.to_md(r)
        self.assertIn("Diagnóstico do conjunto", md)
        self.assertIn("Por página", md)
        # o texto longo do trabalho aparece uma vez por faixa; os demais itens apontam para ele
        self.assertEqual(md.count("Quase sempre a página não é a resposta"), 1)
        self.assertIn("(como no item 1)", md)

    def test_site_com_top20_nao_dispara(self):
        r = rank_plan.plan(self._rows([5, 8, 12, 15, 30, 60]), [], 20, 25)
        self.assertIsNone(r["diagnostico"])
        pag = {p["pagina"]: p for p in r["paginas"]}
        self.assertIn("posicao_media", next(iter(pag.values())))
