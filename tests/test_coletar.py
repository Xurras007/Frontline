#!/usr/bin/env python3
"""Testes do coletar.py — só biblioteca padrão, sem rede.

Rodar:  python -m unittest discover -s tests -v
"""
import gzip
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import coletar

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
AGORA = datetime(2026, 12, 28, 15, 0, tzinfo=timezone.utc)

FONTE = {"nome": "Fonte Teste", "lang": "pt", "tipo": "teste", "escopo": "geral",
         "cor": "#123456", "urls": ["https://exemplo.com/feed.xml"]}
FONTE_BRASIL = dict(FONTE, nome="Senado Teste", escopo="brasil")
FONTE_MUNDO = dict(FONTE, nome="Fonte Atom", lang="en", escopo="mundo")


def fixture(nome):
    with open(os.path.join(FIXTURES, nome), "rb") as f:
        return f.read()


class TestInterpretar(unittest.TestCase):
    def test_rss_normal(self):
        itens = coletar.interpretar(FONTE, fixture("rss_normal.xml"), AGORA)
        self.assertEqual(len(itens), 2)
        acordo = itens[0]
        self.assertEqual(acordo["imagem"], "https://exemplo.com/foto-grande.jpg")  # a maior
        self.assertEqual(acordo["tema"], "mundo")  # China no título
        self.assertEqual(acordo["paises"], ["BR", "CN"])  # multi-país
        self.assertIn("categoria", acordo)
        self.assertTrue(acordo["data"].startswith("2026-12-28T13:00"))  # -0300 -> UTC

    def test_sem_imagem_e_data_em_portugues(self):
        itens = coletar.interpretar(FONTE_BRASIL, fixture("rss_sem_imagem.xml"), AGORA)
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]["imagem"], "")
        self.assertEqual(itens[0]["paises"], ["BR"])  # escopo brasil garante BR
        self.assertIsNotNone(itens[0]["data"])  # "28 Dez 2026" parseou

    def test_html_e_entidades_sao_limpos(self):
        itens = coletar.interpretar(FONTE, fixture("rss_html_entidades.xml"), AGORA)
        self.assertEqual(len(itens), 1)
        self.assertNotIn("<script>", itens[0]["titulo"])
        self.assertNotIn("alert(1)", itens[0]["titulo"])
        self.assertNotIn("<b>", itens[0]["resumo"])
        self.assertNotIn("alert(2)", itens[0]["resumo"])
        self.assertIn("ação", itens[0]["resumo"])

    def test_atom(self):
        itens = coletar.interpretar(FONTE_MUNDO, fixture("atom.xml"), AGORA)
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]["link"], "https://exemplo.com/atom-1")
        self.assertEqual(set(itens[0]["paises"]), {"UA", "RU"})

    def test_malformado_levanta_parse_error(self):
        with self.assertRaises(ET.ParseError):
            coletar.interpretar(FONTE, fixture("malformado.xml"), AGORA)

    def test_esporte_fica_fora(self):
        self.assertEqual(coletar.interpretar(FONTE, fixture("rss_esporte.xml"), AGORA), [])

    def test_trecho_do_veiculo_limitado_a_300(self):
        # trecho curto (~300 caracteres), corte em palavra inteira
        longo = ("palavra " * 200).strip()
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><item>
<title>China e Brasil fecham acordo</title>
<link>https://exemplo.com/longo</link>
<description>{longo}</description>
<pubDate>Mon, 28 Dec 2026 13:00:00 -0300</pubDate>
</item></channel></rss>""".encode("utf-8")
        itens = coletar.interpretar(FONTE, xml, AGORA)
        self.assertEqual(len(itens), 1)
        self.assertLessEqual(len(itens[0]["resumo"]), 301)  # 300 + reticências
        self.assertTrue(itens[0]["resumo"].endswith("…"))

    def test_classifica_antes_de_cortar_o_trecho(self):
        # termo decisivo (China) só depois dos 300 caracteres: a notícia
        # continua no feed e marcada, mas o trecho exibido segue ~300
        longo = ("palavra " * 60).strip() + " China fecha acordo comercial"
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><item>
<title>Acordo comercial é fechado</title>
<link>https://exemplo.com/classifica-antes</link>
<description>{longo}</description>
<pubDate>Mon, 28 Dec 2026 13:00:00 -0300</pubDate>
</item></channel></rss>""".encode("utf-8")
        itens = coletar.interpretar(FONTE, xml, AGORA)
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]["tema"], "mundo")
        self.assertIn("CN", itens[0]["paises"])
        self.assertLessEqual(len(itens[0]["resumo"]), 301)
        self.assertNotIn("China", itens[0]["resumo"])

    def test_item_antigo_fica_fora(self):
        velho = fixture("rss_normal.xml").replace(b"28 Dec 2026", b"01 Dec 2026")
        self.assertEqual(coletar.interpretar(FONTE, velho, AGORA), [])


class TestDatas(unittest.TestCase):
    def test_formatos(self):
        casos = [
            "Mon, 28 Dec 2026 10:00:00 -0300",   # RFC 822
            "2026-12-28T10:00:00-03:00",          # ISO com fuso
            "2026-12-28T13:00:00Z",               # ISO Z
            "28 Dez 2026 10:00:00 -0300",         # mês em português
            "28 Fev 2026 10:00:00 -0300",
        ]
        for s in casos:
            with self.subTest(s=s):
                self.assertIsNotNone(coletar.data_de(s))
        self.assertIsNone(coletar.data_de("data inventada"))
        self.assertIsNone(coletar.data_de(""))
        self.assertIsNone(coletar.data_de(None))


class TestPaises(unittest.TestCase):
    def test_multi_pais(self):
        self.assertEqual(coletar.paises_de("Brasil e China fecham acordo", "em Brasília"),
                         ["BR", "CN"])

    def test_palavra_inteira_sem_falso_positivo(self):
        self.assertEqual(coletar.paises_de("Medida irregular preocupa", "situação cubana"), ["CU"])
        self.assertEqual(coletar.paises_de("Irregularidades no contrato", ""), [])

    def test_variantes(self):
        self.assertIn("CU", coletar.paises_de("Governo cubano anuncia reforma", "Havana"))
        self.assertIn("IR", coletar.paises_de("Iran denies attack", "Tehran"))
        self.assertEqual(set(coletar.paises_de("Coreia do Sul e Coreia do Norte", "Seul")),
                         {"KR", "KP"})
        self.assertIn("US", coletar.paises_de("United States announces tariffs", "Washington"))


class TestDeduplicacao(unittest.TestCase):
    def item(self, fonte, titulo, link):
        return {"fonte": fonte, "titulo": titulo, "link": link}

    def test_url_canonica(self):
        a = self.item("A", "Manchete um", "https://exemplo.com/x?utm_source=rss#topo")
        b = self.item("A", "Manchete um (atualizada)", "https://EXEMPLO.com/x/")
        unicos, removidas = coletar.deduplicar([a, b])
        self.assertEqual((len(unicos), removidas), (1, 1))

    def test_mesmo_titulo_mesma_fonte(self):
        a = self.item("A", "Mesma manchete!", "https://exemplo.com/1")
        b = self.item("A", "Mesma manchete", "https://exemplo.com/2")
        self.assertEqual(len(coletar.deduplicar([a, b])[0]), 1)

    def test_mesmo_fato_fontes_diferentes_fica(self):
        a = self.item("A", "Ataque atinge capital", "https://a.com/1")
        b = self.item("B", "Ataque atinge capital", "https://b.com/1")
        self.assertEqual(len(coletar.deduplicar([a, b])[0]), 2)

    def test_canonicalizar(self):
        self.assertEqual(
            coletar.canonicalizar("HTTPS://Exemplo.COM/Path/?utm_medium=x&id=3#frag"),
            "https://exemplo.com/Path?id=3")


class TestBaixarEColetar(unittest.TestCase):
    def test_gzip_sem_aviso(self):
        bruto = gzip.compress(fixture("rss_normal.xml"))
        resposta = mock.MagicMock()
        resposta.read.return_value = bruto
        resposta.__enter__ = mock.Mock(return_value=resposta)
        resposta.__exit__ = mock.Mock(return_value=False)
        with mock.patch("urllib.request.urlopen", return_value=resposta):
            self.assertEqual(coletar.baixar("https://exemplo.com/feed"), fixture("rss_normal.xml"))

    def test_fonte_que_falha_vira_erro_sem_excecao(self):
        chamadas = []

        def falha_depois_ok(url):
            chamadas.append(url)
            if len(chamadas) == 1:
                raise urllib.error.URLError("timed out")
            return fixture("rss_normal.xml")

        # baixar de verdade, com urlopen falhando 1x: usa coletar via mock de baixar
        with mock.patch.object(coletar, "baixar", side_effect=falha_depois_ok):
            itens, erro, estado, _ = coletar.coletar(FONTE, AGORA)
        # sem retry aqui (baixar mockado levanta): estado de erro, sem exceção
        self.assertEqual(estado, "erro")
        self.assertEqual(itens, [])

    def test_baixar_repete_e_recupera(self):
        ok = mock.MagicMock()
        ok.read.return_value = fixture("rss_normal.xml")
        ok.__enter__ = mock.Mock(return_value=ok)
        ok.__exit__ = mock.Mock(return_value=False)
        with mock.patch("urllib.request.urlopen",
                        side_effect=[urllib.error.URLError("timed out"), ok]), \
             mock.patch.object(coletar.time, "sleep", lambda s: None):
            self.assertIn(b"<rss", coletar.baixar("https://exemplo.com/feed"))

    def test_http_403_nao_repete_e_vira_erro_resumido(self):
        erro403 = urllib.error.HTTPError("u", 403, "Forbidden", None, None)
        with mock.patch.object(coletar, "baixar", side_effect=erro403):
            itens, erro, estado, duracao = coletar.coletar(FONTE, AGORA)
        self.assertEqual((itens, erro, estado), ([], "HTTP 403", "erro"))
        self.assertIsInstance(duracao, int)

    def test_feed_invalido_vira_erro_resumido(self):
        with mock.patch.object(coletar, "baixar", return_value=fixture("malformado.xml")):
            _, erro, estado, _ = coletar.coletar(FONTE, AGORA)
        self.assertEqual(estado, "erro")
        self.assertIn("inválido", erro)

    def test_sem_noticias_recentes(self):
        with mock.patch.object(coletar, "baixar", return_value=fixture("rss_esporte.xml")):
            itens, erro, estado, _ = coletar.coletar(FONTE, AGORA)
        self.assertEqual((itens, erro, estado), ([], None, "sem-noticias"))


class TestMain(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.destino = os.path.join(self.dir, "noticias.json")
        patchers = [
            mock.patch.object(coletar, "icone", return_value=""),
            mock.patch.object(coletar, "MIN_FONTES_OK", 1),
            mock.patch.object(coletar, "MIN_MATERIAS", 1),
        ]
        for p in patchers:
            p.start()
            self.addCleanup(p.stop)

    def test_schema_e_status(self):
        with mock.patch.object(coletar, "baixar", return_value=fixture("rss_normal.xml")):
            dados = coletar.main(self.destino, fontes=[FONTE], agora=AGORA)
        self.assertEqual(dados["schema_version"], coletar.SCHEMA_VERSION)
        self.assertEqual(dados["generated_at"], dados["atualizado"])  # compat.
        self.assertEqual(len(dados["itens"]), 2)
        status = dados["fontes"][0]
        self.assertEqual(status["estado"], "ok")
        self.assertEqual(status["quantidade"], 2)
        self.assertEqual(status["ultima_coleta_ok"], dados["generated_at"])
        with open(self.destino, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["schema_version"], coletar.SCHEMA_VERSION)

    def test_fonte_fora_do_ar_nao_derruba_e_preserva_ultima_ok(self):
        anterior = {"fontes": [{"nome": "Fonte Teste", "ultima_coleta_ok": "2026-12-28T10:00:00+00:00"}],
                    "itens": []}
        with open(self.destino, "w", encoding="utf-8") as f:
            json.dump(anterior, f)
        fonte_boa = dict(FONTE, nome="Fonte Boa")
        respostas = {"https://exemplo.com/feed.xml": urllib.error.HTTPError("u", 503, "x", None, None)}

        def baixar(url):
            if url in respostas:
                raise respostas[url]
            return fixture("rss_normal.xml")

        fonte_boa["urls"] = ["https://boa.com/feed.xml"]
        with mock.patch.object(coletar, "baixar", side_effect=baixar):
            dados = coletar.main(self.destino, fontes=[FONTE, fonte_boa], agora=AGORA)
        status = {s["nome"]: s for s in dados["fontes"]}
        self.assertEqual(status["Fonte Teste"]["estado"], "erro")
        self.assertEqual(status["Fonte Teste"]["erro"], "HTTP 503")
        self.assertEqual(status["Fonte Teste"]["ultima_coleta_ok"], "2026-12-28T10:00:00+00:00")
        self.assertEqual(status["Fonte Boa"]["estado"], "ok")
        self.assertEqual(len(dados["itens"]), 2)

    def test_coleta_fraca_nao_sobrescreve_anterior(self):
        with open(self.destino, "w", encoding="utf-8") as f:
            f.write('{"anterior": true}')
        with mock.patch.object(coletar, "MIN_FONTES_OK", 10), \
             mock.patch.object(coletar, "baixar", return_value=fixture("rss_normal.xml")):
            with self.assertRaises(SystemExit):
                coletar.main(self.destino, fontes=[FONTE], agora=AGORA)
        with open(self.destino, encoding="utf-8") as f:
            self.assertEqual(f.read(), '{"anterior": true}')


if __name__ == "__main__":
    unittest.main()
