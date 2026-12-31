"""Valida a camada editorial site/dossies.json (v0.4).

Regras editoriais verificadas:
- estrutura mínima de cada dossiê-piloto;
- selo válido e honesto: dossiê nunca usa o selo 100% IA;
- palavras-chave de associação presentes e em minúsculas sem acento
  (o front normaliza o texto da notícia antes de comparar).
"""
import json
import pathlib
import unicodedata
import urllib.parse
import unittest

CAMINHO = pathlib.Path(__file__).resolve().parent.parent / "site" / "dossies.json"

CAMPOS = ["slug", "titulo", "resumo_curto", "selo", "atualizado_em", "paises",
          "palavras_chave", "contexto_chave", "resumo", "por_que_importa",
          "confirmado", "alegado", "linha_do_tempo", "atores", "observar",
          "cenarios", "glossario", "fontes", "nota_metodo"]


def sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFKD", texto)
                   if not unicodedata.combining(c)).lower()


class TestDossies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dados = json.loads(CAMINHO.read_text(encoding="utf-8"))
        cls.dossies = cls.dados["dossies"]

    def test_tres_pilotos(self):
        self.assertEqual([d["slug"] for d in self.dossies],
                         ["eua-cuba", "russia-ucrania", "china-taiwan"])

    def test_campos_obrigatorios(self):
        for d in self.dossies:
            for campo in CAMPOS:
                self.assertIn(campo, d, f"{d.get('slug')}: falta {campo}")
                self.assertTrue(d[campo], f"{d['slug']}: {campo} vazio")

    def test_selo_honesto(self):
        # dossiê/contexto sensível nunca vai ao ar como 100% IA
        for d in self.dossies:
            self.assertIn(d["selo"], ("revisado", "em-revisao"), d["slug"])

    def test_palavras_chave_normalizadas(self):
        # central (palavras_chave) + contexto da crise (contexto_chave):
        # a associação exige os dois, para não ligar notícia genérica
        for d in self.dossies:
            for campo in ("palavras_chave", "contexto_chave"):
                self.assertTrue(d[campo], f"{d['slug']}.{campo}")
                for palavra in d[campo]:
                    self.assertEqual(palavra, sem_acento(palavra),
                                     f"{d['slug']}.{campo}: {palavra!r} deveria estar sem acento/minúscula")

    def test_fontes_com_link_conferivel(self):
        # fonte é {texto, url} clicável; só http/https (nada de javascript:)
        for d in self.dossies:
            self.assertTrue(d["fontes"], d["slug"])
            for fonte in d["fontes"]:
                self.assertIsInstance(fonte, dict, f"{d['slug']}: {fonte!r}")
                self.assertTrue(fonte.get("texto"), f"{d['slug']}: fonte sem texto")
                url = fonte.get("url", "")
                self.assertTrue(url.startswith(("https://", "http://")),
                                f"{d['slug']}: url inválida {url!r}")

    # Domínios de veículos/órgãos reconhecíveis. Fonte de dossiê com selo
    # de revisado não pode apontar para republicação em domínio estranho
    # (ex.: servidor de desenvolvimento): o leitor tem que reconhecer
    # quem publicou. Para usar um domínio novo, adicione aqui de propósito,
    # depois de conferir que é o veículo/órgão original.
    DOMINIOS_FONTES = {
        "bbc.com", "reuters.com", "noticias.uol.com.br", "cnn.com",
        "theguardian.com", "nexojornal.com.br", "wsj.com",
        "mnd.gov.tw", "peoplesdaily.pdnews.cn", "thefinn.fi", "tass.com",
        "globalsecurity.org", "usatoday.com",
        # El País: veículo original espanhol (apelo do Papa, 30/12/2026)
        "elpais.com",
        # The Times: veículo original britânico (trégua/troca, 31/12/2026);
        # Korea JoongAng Daily: veículo original sul-coreano (PORCUPINE Act,
        # 31/12/2026); gov.cn: site oficial do governo chinês, rotulado
        # como fonte oficial de Pequim no texto da fonte (discurso de Xi)
        "thetimes.com", "koreajoongangdaily.com", "gov.cn",
        # republicações identificadas no texto da fonte (original não
        # indexado): AP via Netscape/Military.com, Reuters via TBS News
        "wmconnect.com", "military.com", "tbsnews.net", "isp.netscape.com",
        # portal ucraniano citando autoridades regionais/Força Aérea
        "my.ua",
        "pt.euronews.com", "euronews.com", "g1.globo.com", "dw.com",
        "focustaiwan.tw", "agenciabrasil.ebc.com.br",
    }

    def test_fontes_em_dominios_reconheciveis(self):
        for d in self.dossies:
            for fonte in d["fontes"]:
                host = urllib.parse.urlparse(fonte["url"]).hostname or ""
                ok = any(host == dom or host.endswith("." + dom)
                         for dom in self.DOMINIOS_FONTES)
                self.assertTrue(ok, f"{d['slug']}: domínio não reconhecido "
                                    f"{host!r} em {fonte['url']!r} — use o "
                                    f"veículo original ou revise a lista")

    def test_pares_bem_formados(self):
        for d in self.dossies:
            for campo in ("linha_do_tempo", "atores", "cenarios", "glossario"):
                for par in d[campo]:
                    self.assertEqual(len(par), 2, f"{d['slug']}.{campo}: {par!r}")
                    self.assertTrue(all(isinstance(x, str) and x for x in par))


if __name__ == "__main__":
    unittest.main()
