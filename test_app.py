"""Testes rápidos: python -m unittest -v"""
import json
import os
import time
import unittest
import uuid
from unittest.mock import patch

import app as appmod
import chat
import escuta
import logic
import local_ai


class Testes(unittest.TestCase):
    def setUp(self):
        self.c = appmod.app.test_client()
        with chat.lock:
            chat.usuarios.clear()
            chat.salas.clear()
            chat.fila_estudantes.clear()
            chat.fila_ouvintes.clear()
            chat.chaves.clear()
            chat.encerrados.clear()
            chat._ultimo_envio.clear()
            chat._entrada_fila.clear()
            chat.avaliacoes.update({"soma": 0, "quantidade": 0})

    def post(self, rota, corpo):
        return self.c.post(rota, json=corpo).get_json()

    def entrar(self, papel):
        dados = {"role": papel}
        if papel == "ouvinte":
            treino = self.post("/api/escuta/avaliar", {"answers": [2, 1, 0, 3]})
            self.assertTrue(treino["passed"])
            dados["badge"] = treino["badge"]
        response = self.c.post("/api/chat/entrar", json=dados)
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def parear(self):
        estudante = self.entrar("estudante")
        ouvinte = self.entrar("ouvinte")
        for pessoa in (estudante, ouvinte):
            status = self.c.get(
                "/api/chat/status", headers={"X-Token": pessoa["token"]}
            ).get_json()
            self.assertEqual(status["estado"], "pareado")
        return estudante, ouvinte

    def test_moderacao(self):
        self.assertTrue(self.post("/api/moderar", {"text": "você é um idiota"})["blocked"])
        self.assertTrue(self.post("/api/moderar", {"text": "Você é 1d10ta"})["blocked"])
        self.assertTrue(self.post("/api/moderar", {"text": "idiootaa"})["blocked"])
        self.assertTrue(self.post("/api/moderar", {"text": "v.i.a.d.o"})["blocked"])
        self.assertTrue(self.post("/api/moderar", {"text": "Vai tomar no cu!"})["blocked"])
        self.assertTrue(self.post("/api/moderar", {"text": "Vtnc"})["blocked"])
        self.assertTrue(self.post("/api/moderar", {"text": "Ninguém te suporta"})["blocked"])
        self.assertTrue(self.post("/api/moderar", {"text": "Você é um fracassado"})["blocked"])
        self.assertFalse(self.post("/api/moderar", {"text": "me sinto um idiota hoje"})["blocked"])
        self.assertFalse(self.post("/api/moderar", {"text": "me sinto um inútil hoje"})["blocked"])
        self.assertFalse(self.post("/api/moderar", {"text": "tô cansado das provas"})["blocked"])
        self.assertFalse(self.post("/api/moderar", {"text": "morrendo de rir"})["risk"])
        self.assertFalse(self.post("/api/moderar", {"text": "matei a prova"})["risk"])

    def test_risco(self):
        r = self.post("/api/moderar", {"text": "Às vezes eu QUERO morrer"})
        self.assertTrue(r["risk"])
        self.assertIn("188", r["reply"])

    def test_responder_usa_ia_local(self):
        with (
            patch("app.local_ai.assunto_permitido", side_effect=[True, True]) as assunto,
            patch("app.local_ai.responder", return_value="Estou aqui para ouvir.") as responder_ia,
        ):
            r = self.post("/api/responder", {
                "ch": 1, "role": "estudante", "text": "Estou preocupado com as provas.",
                "msgs": [{"w": "bot", "t": "Pode me contar."}],
            })
        self.assertEqual(r, {"text": "Estou aqui para ouvir."})
        responder_ia.assert_called_once_with(
            1, "estudante", "Estou preocupado com as provas.",
            [{"w": "bot", "t": "Pode me contar."}],
        )
        self.assertEqual(assunto.call_count, 2)

    def test_responder_recusa_assunto_fora_do_escopo_sem_gerar(self):
        with (
            patch("app.local_ai.assunto_permitido", return_value=False),
            patch("app.local_ai.responder") as responder_ia,
        ):
            r = self.post("/api/responder", {
                "ch": 0, "role": "estudante", "text": "Qual é a capital da França?"
            })
        self.assertTrue(r["off_topic"])
        self.assertIn("saúde mental", r["text"])
        responder_ia.assert_not_called()

    def test_responder_bloqueia_falha_do_classificador(self):
        with (
            patch("app.local_ai.assunto_permitido", side_effect=local_ai.LocalAIError),
            patch("app.local_ai.responder") as responder_ia,
        ):
            response = self.c.post("/api/responder", json={
                "ch": 0, "role": "estudante", "text": "Estou ansioso."
            })
        self.assertEqual(response.status_code, 503)
        responder_ia.assert_not_called()

    @patch("local_ai.urlopen")
    def test_classificador_ollama_usa_json_e_historico(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({
            "message": {"content": '{"allowed": false}'}
        }).encode()
        permitido = local_ai.assunto_permitido(
            "Qual é a capital da França?",
            [{"w": "me", "t": "Tenho me sentido triste."}],
        )
        chamada = urlopen.call_args.args[0]
        payload = json.loads(chamada.data)
        dados = json.loads(payload["messages"][1]["content"])
        self.assertFalse(permitido)
        self.assertEqual(payload["format"], "json")
        self.assertIn("allowed", payload["messages"][0]["content"])
        self.assertEqual(dados["mensagem_atual"], "Qual é a capital da França?")
        self.assertEqual(dados["historico_recente"][0]["content"], "Tenho me sentido triste.")

    @patch("local_ai.urlopen")
    def test_classificador_permite_referencia_curta_com_contexto_emocional(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({
            "message": {"content": '{"allowed": true}'}
        }).encode()
        historico = [
            {"w": "me", "t": "Tenho ficado ansioso com as provas."},
            {"w": "bot", "t": "O que costuma passar pela sua cabeça?"},
        ]
        permitido = local_ai.assunto_permitido("Isso acontece toda noite.", historico)
        chamada = urlopen.call_args.args[0]
        payload = json.loads(chamada.data)
        dados = json.loads(payload["messages"][1]["content"])
        self.assertTrue(permitido)
        self.assertIn("referências curtas e naturais", payload["messages"][0]["content"])
        self.assertEqual(dados["mensagem_atual"], "Isso acontece toda noite.")
        self.assertEqual(len(dados["historico_recente"]), 2)

    @patch("local_ai.urlopen")
    def test_classificador_falha_fechado_com_json_invalido(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = b'{"message":{"content":"talvez"}}'
        with self.assertRaises(local_ai.LocalAIError):
            local_ai.assunto_permitido("Estou preocupado.")

    def test_responder_substitui_resposta_fora_do_escopo(self):
        with (
            patch("app.local_ai.assunto_permitido", side_effect=[True, False]),
            patch("app.local_ai.responder", return_value="A capital da França é Paris."),
        ):
            r = self.post("/api/responder", {
                "ch": 0, "role": "estudante", "text": "Estou nervoso."
            })
        self.assertTrue(r["off_topic"])
        self.assertIn("saúde mental", r["text"])

    @patch("app.local_ai.responder")
    def test_responder_nao_chama_ia_para_mensagem_de_risco(self, responder_ia):
        r = self.post("/api/responder", {
            "ch": 0, "role": "estudante", "text": "Não quero mais viver."
        })
        self.assertTrue(r["risk"])
        self.assertIn("188", r["text"])
        responder_ia.assert_not_called()

    def test_responder_informa_ollama_indisponivel(self):
        with (
            patch("app.local_ai.assunto_permitido", return_value=True),
            patch("app.local_ai.responder", side_effect=local_ai.LocalAIError) as responder_ia,
        ):
            response = self.c.post("/api/responder", json={
                "ch": 0, "role": "estudante", "text": "Estou nervoso."
            })
        self.assertEqual(response.status_code, 503)
        self.assertIn("Ollama", response.get_json()["error"])
        responder_ia.assert_called_once()

    @patch("local_ai.urlopen")
    def test_ollama_recebe_historico_e_mensagem_atual(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({
            "message": {"content": "Estou aqui para ouvir."}
        }).encode()
        resposta = local_ai.responder(
            0, "estudante", "Estou preocupado.",
            [{"w": "bot", "t": "Pode me contar."}],
        )
        chamada = urlopen.call_args.args[0]
        payload = json.loads(chamada.data)
        self.assertEqual(resposta, "Estou aqui para ouvir.")
        self.assertEqual(chamada.full_url, "http://127.0.0.1:11434/api/chat")
        self.assertEqual(payload["model"], "llama3.2")
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["messages"][-2]["content"], "Pode me contar.")
        self.assertEqual(payload["messages"][-1], {
            "role": "user", "content": "Estou preocupado."
        })
        urlopen.assert_called_once_with(unittest.mock.ANY, timeout=45)

    def test_entradas_invalidas(self):
        response = self.c.post("/api/responder", json={
            "ch": 99, "role": "??", "msgs": "lixo", "n": "a"
        })
        self.assertEqual(response.status_code, 400)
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

    def test_treinamento_de_escuta_pontua_no_servidor(self):
        quiz = self.c.get("/api/escuta/quiz").get_json()
        self.assertEqual(len(quiz["questions"]), 4)
        self.assertNotIn("answer", str(quiz))

        aprovado = self.post("/api/escuta/avaliar", {"answers": [2, 1, 0, 0]})
        self.assertEqual(aprovado["score"], 3)
        self.assertTrue(aprovado["passed"])
        self.assertIn("badge", aprovado)
        self.assertTrue(escuta.selo_valido(aprovado["badge"]))

        reprovado = self.post("/api/escuta/avaliar", {"answers": [0, 0, 3, 1]})
        self.assertEqual(reprovado["score"], 0)
        self.assertFalse(reprovado["passed"])
        self.assertNotIn("badge", reprovado)

    def test_selo_de_ouvinte_e_obrigatorio_para_entrar_na_fila(self):
        response = self.c.post("/api/chat/entrar", json={"role": "ouvinte"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(chat.usuarios, {})

        response = self.c.post("/api/escuta/avaliar", json={"answers": [2, 1]})
        self.assertEqual(response.status_code, 400)

        response = self.c.post("/api/chat/entrar", json={
            "role": "ouvinte", "badge": "inventado"
        })
        self.assertEqual(response.status_code, 403)

    def test_abertura_com_tema(self):
        r = self.post("/api/abertura", {"ch": 0, "role": "estudante", "ctx": {"areas": ["sono"]}})
        self.assertIn("o sono e o corpo", r["text"])

    def test_config_e_pagina(self):
        cfg = self.c.get("/api/config").get_json()
        self.assertEqual([p["n"] for p in cfg["personas"]], ["Akiles", "André", "Ytalo"])
        self.assertNotIn("ia", cfg)
        pagina = self.c.get("/")
        self.assertEqual(pagina.status_code, 200)
        html = pagina.get_data(as_text=True)
        self.assertIn("Treinamento rápido de escuta", html)
        self.assertIn("Você é colega ouvinte, não profissional de saúde.", html)
        for persona in cfg["personas"]:
            for chave in ("img", "breath_in", "breath_out"):
                response = self.c.get(persona[chave])
                self.assertEqual(response.status_code, 200)
                response.close()

    def test_cors_permite_somente_origens_configuradas(self):
        origem_permitida = "https://mente-foco.pages.dev"
        with patch.dict(os.environ, {
            "FRONTEND_ORIGINS": f"{origem_permitida}, https://app.exemplo.com/"
        }):
            permitido = self.c.options("/api/chat/entrar", headers={
                "Origin": origem_permitida,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-token",
            })
            negado = self.c.get("/api/config", headers={
                "Origin": "https://site-nao-autorizado.example"
            })

        self.assertEqual(permitido.status_code, 200)
        self.assertEqual(
            permitido.headers["Access-Control-Allow-Origin"], origem_permitida
        )
        self.assertIn("POST", permitido.headers["Access-Control-Allow-Methods"])
        self.assertIn("X-Token", permitido.headers["Access-Control-Allow-Headers"])
        self.assertNotIn("Access-Control-Allow-Origin", negado.headers)

    def test_id_do_servidor_sem_dados_pessoais(self):
        r = self.entrar("estudante")
        self.assertEqual(len(r["id"]), 32)
        self.assertEqual(uuid.UUID(hex=r["id"]).version, 4)
        self.assertEqual(set(r), {"id", "token", "papel"})
        self.assertEqual(r["papel"], "estudante")
        self.assertEqual(
            set(next(iter(chat.usuarios.values()))),
            {"id", "token", "papel", "sala", "visto"},
        )
        self.assertNotIn("nome", r)
        self.assertNotIn("email", r)
        self.assertNotIn("matricula", r)

    def test_pareamento_e_troca_de_mensagens_cifradas(self):
        estudante, ouvinte = self.parear()
        envio = self.c.post("/api/chat/enviar", json={
            "token": estudante["token"], "text": "Oi, preciso conversar."
        })
        self.assertEqual(envio.status_code, 200)
        novas = self.c.get(
            "/api/chat/mensagens?depois=0",
            headers={"X-Token": ouvinte["token"]},
        ).get_json()["mensagens"]
        self.assertEqual(novas[0]["t"], "Oi, preciso conversar.")
        sala = next(iter(chat.salas.values()))
        self.assertNotIn("Oi, preciso conversar.", str(sala["msgs"]))
        self.assertNotEqual(sala["msgs"][0]["t"], "Oi, preciso conversar.")
        resposta = self.c.post("/api/chat/enviar", json={
            "token": ouvinte["token"], "text": "Estou aqui para ouvir."
        })
        self.assertEqual(resposta.status_code, 200)
        retorno = self.c.get(
            "/api/chat/mensagens?depois=1",
            headers={"X-Token": estudante["token"]},
        ).get_json()["mensagens"]
        self.assertEqual(retorno[0]["t"], "Estou aqui para ouvir.")

    def test_ofensa_bloqueada_nao_entregue(self):
        estudante, ouvinte = self.parear()
        r = self.c.post("/api/chat/enviar", json={
            "token": estudante["token"], "text": "Você é 1d10ta!!!"
        })
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.get_json()["blocked"])
        recebidas = self.c.get(
            "/api/chat/mensagens?depois=0",
            headers={"X-Token": ouvinte["token"]},
        ).get_json()["mensagens"]
        self.assertEqual(recebidas, [])

    def test_mensagem_de_risco_devolve_contato_cvv(self):
        estudante, _ = self.parear()
        r = self.c.post("/api/chat/enviar", json={
            "token": estudante["token"], "text": "Não quero existir."
        }).get_json()
        self.assertTrue(r["risk"])
        self.assertIn("188", r["reply"])
        self.assertIn("cvv.org.br", r["reply"])

    def test_limite_de_caracteres_e_taxa_de_envio(self):
        estudante, ouvinte = self.parear()
        primeira = self.c.post("/api/chat/enviar", json={
            "token": estudante["token"], "text": "a" * 450
        })
        self.assertEqual(primeira.status_code, 200)
        segunda = self.c.post("/api/chat/enviar", json={
            "token": estudante["token"], "text": "segunda mensagem"
        })
        self.assertEqual(segunda.status_code, 429)
        recebidas = self.c.get(
            "/api/chat/mensagens?depois=0",
            headers={"X-Token": ouvinte["token"]},
        ).get_json()["mensagens"]
        self.assertEqual(len(recebidas[0]["t"]), 400)

    def test_encerrar_apaga_sala_mensagens_usuarios_e_chave(self):
        estudante, ouvinte = self.parear()
        self.c.post("/api/chat/enviar", json={
            "token": estudante["token"], "text": "Mensagem temporária."
        })
        sala_id = next(iter(chat.salas))
        sala = chat.salas[sala_id]
        r = self.c.post("/api/chat/encerrar", json={"token": estudante["token"]})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn(sala_id, chat.salas)
        self.assertNotIn(sala_id, chat.chaves)
        self.assertEqual(sala["msgs"], [])
        self.assertTrue(sala["encerrada"])
        self.assertEqual(chat.usuarios, {})
        estado = self.c.get(
            "/api/chat/status", headers={"X-Token": ouvinte["token"]}
        )
        self.assertEqual(estado.get_json()["estado"], "encerrada")

    def test_limpeza_de_inatividade(self):
        self.parear()
        sala_id = next(iter(chat.salas))
        for usuario in chat.usuarios.values():
            usuario["visto"] = time.time() - chat.TEMPO_INATIVO - 1
        chat.limpar_inativos()
        self.assertEqual(chat.usuarios, {})
        self.assertNotIn(sala_id, chat.salas)
        self.assertNotIn(sala_id, chat.chaves)

    def test_tempo_de_fila_sem_par_e_nao_parea_tardia(self):
        estudante = self.entrar("estudante")
        interno = next(iter(chat.usuarios))
        chat._entrada_fila[interno] = time.time() - chat.TEMPO_FILA - 1
        ouvinte = self.entrar("ouvinte")
        estado = self.c.get(
            "/api/chat/status", headers={"X-Token": estudante["token"]}
        ).get_json()
        self.assertEqual(estado["estado"], "sem_par")
        estado_ouvinte = self.c.get(
            "/api/chat/status", headers={"X-Token": ouvinte["token"]}
        ).get_json()
        self.assertEqual(estado_ouvinte["estado"], "fila")

    def test_token_invalido_retorna_401(self):
        r = self.c.get("/api/chat/status", headers={"X-Token": "token-invalido"})
        self.assertEqual(r.status_code, 401)

    def test_rotas_chat_sem_cache(self):
        response = self.c.post("/api/chat/entrar", json={"role": "estudante"})
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        r = self.c.get(
            "/api/chat/mensagens?depois=0", headers={"X-Token": "token-invalido"}
        )
        self.assertEqual(r.status_code, 401)

    def test_avaliacao_guarda_apenas_agregados(self):
        r = self.c.post("/api/chat/avaliar", json={"nota": 5})
        self.assertEqual(r.status_code, 200)
        media = self.c.get("/api/chat/avaliacao").get_json()
        self.assertEqual(media, {"media": 5.0, "quantidade": 1})
        self.assertEqual(chat.avaliacoes, {"soma": 5, "quantidade": 1})
        self.assertNotIn("id", chat.avaliacoes)
        self.assertNotIn("token", chat.avaliacoes)


if __name__ == "__main__":
    unittest.main()
