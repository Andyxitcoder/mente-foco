"""Testes rápidos: python -m unittest -v"""
import unittest

import app as appmod
import logic


class Testes(unittest.TestCase):
    def setUp(self):
        self.c = appmod.app.test_client()

    def post(self, rota, corpo):
        return self.c.post(rota, json=corpo).get_json()

    def test_moderacao(self):
        self.assertTrue(self.post("/api/moderar", {"text": "você é um idiota"})["blocked"])
        self.assertFalse(self.post("/api/moderar", {"text": "me sinto um idiota hoje"})["blocked"])
        self.assertFalse(self.post("/api/moderar", {"text": "tô cansado das provas"})["blocked"])

    def test_risco(self):
        r = self.post("/api/moderar", {"text": "Às vezes eu QUERO morrer"})
        self.assertTrue(r["risk"])
        self.assertIn("188", r["reply"])

    def test_responder_com_mensagens_automaticas(self):
        r = self.post("/api/responder", {"ch": 1, "role": "estudante", "n": 0,
                                         "msgs": [{"w": "me", "t": "oi"}]})
        self.assertEqual(r["text"], logic.FB[1]["estudante"][0])
        self.assertEqual(self.post("/api/responder", {
            "ch": 1, "role": "estudante", "n": 0,
            "msgs": [{"w": "me", "t": "mensagem diferente"}],
        })["text"], r["text"])
        self.assertEqual(self.post("/api/responder", {
            "ch": 1, "role": "estudante", "n": 1,
        })["text"], logic.FB[1]["estudante"][1])

    def test_entradas_invalidas(self):
        r = self.post("/api/responder", {"ch": 99, "role": "??", "msgs": "lixo", "n": "a"})
        self.assertIn("text", r)
        self.assertEqual(self.c.post("/api/reflexao", data="nao-json").status_code, 200)

    def test_reflexao_seguranca(self):
        ans = {"sens": ["1", "0"]}
        r = self.post("/api/reflexao", {"answers": ans})
        self.assertTrue(r["safety"])
        self.assertEqual(r["hp"], logic.HP[3])

    def test_reflexao_pular_sensiveis(self):
        r = self.post("/api/reflexao", {"answers": {"sens": ["x", "x"]}})
        self.assertTrue(r["skip"])
        self.assertFalse(r["safety"])

    def test_reflexao_areas(self):
        ans = {"humor": ["3"] * 5, "ansiedade": ["3"] * 4, "sono": ["0"] * 3,
               "escola": [None, "1", "0"], "bem": ["3"] * 5}
        r = self.post("/api/reflexao", {"answers": ans})
        self.assertEqual(r["ctx"]["areas"], ["humor", "ansiedade"])
        self.assertEqual(r["hp"], logic.HP[3])
        self.assertNotIn("0.", str(r["lead"]))

    def test_abertura_com_tema(self):
        r = self.post("/api/abertura", {"ch": 0, "role": "estudante", "ctx": {"areas": ["sono"]}})
        self.assertIn("o sono e o corpo", r["text"])

    def test_config_e_pagina(self):
        cfg = self.c.get("/api/config").get_json()
        self.assertEqual([p["n"] for p in cfg["personas"]], ["Akiles", "André", "Ytalo"])
        self.assertNotIn("ia", cfg)
        self.assertEqual(self.c.get("/").status_code, 200)
        self.assertEqual(self.c.get(cfg["personas"][0]["img"]).status_code, 200)


if __name__ == "__main__":
    unittest.main()
