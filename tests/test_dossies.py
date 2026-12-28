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
import unittest

CAMINHO = pathlib.Path(__file__).resolve().parent.parent / "site" / "dossies.json"

CAMPOS = ["slug", "titulo", "resumo_curto", "selo", "atualizado_em", "paises",
          "palavras_chave", "resumo", "por_que_importa", "confirmado",
          "alegado", "linha_do_tempo", "atores", "observar", "cenarios",
          "glossario", "fontes", "nota_metodo"]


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
        for d in self.dossies:
            self.assertTrue(d["palavras_chave"], d["slug"])
            for palavra in d["palavras_chave"]:
                self.assertEqual(palavra, sem_acento(palavra),
                                 f"{d['slug']}: {palavra!r} deveria estar sem acento/minúscula")

    def test_pares_bem_formados(self):
        for d in self.dossies:
            for campo in ("linha_do_tempo", "atores", "cenarios", "glossario"):
                for par in d[campo]:
                    self.assertEqual(len(par), 2, f"{d['slug']}.{campo}: {par!r}")
                    self.assertTrue(all(isinstance(x, str) and x for x in par))


if __name__ == "__main__":
    unittest.main()
