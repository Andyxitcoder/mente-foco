"""Testes rápidos: python -m unittest -v"""
import time
import unittest
import uuid
from unittest.mock import Mock, patch

import app as appmod
import chat
import escuta
import logic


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
        self.assertFalse(self.post("/api/moderar", {"text": "queria morrer de rir"})["risk"])
        self.assertFalse(self.post("/api/moderar", {"text": "tenho vontade de morrer de rir"})["risk"])
        self.assertFalse(self.post("/api/moderar", {"text": "matei a prova"})["risk"])

    def test_risco(self):
        relatos = (
            "Às vezes eu QUERO morrer",
            "Tenho vontade de me matar",
            "Estou pensando em me suicidar",
            "Planejo me matar",
            "Penso em tirar a própria vida",
            "Quero acabar comigo",
            "Não tenho vontade de viver",
            "Estou pensando em automutilação",
            "Não vejo sentido em continuar",
            "Quero deixar de existir",
            "Vou acabar com a minha vida",
        )
        for texto in relatos:
            with self.subTest(texto=texto):
                r = self.post("/api/moderar", {"text": texto})
                self.assertTrue(r["risk"])
                self.assertFalse(r["blocked"])
                self.assertIn("188", r["reply"])

    def test_incentivo_ao_suicidio_e_bloqueado(self):
        frases = (
            "Se mata",
            "Vai se matar",
            "Devia se matar",
            "Tomara que você morra",
            "Ninguém vai sentir sua falta",
        )
        for texto in frases:
            with self.subTest(texto=texto):
                self.assertTrue(self.post("/api/moderar", {"text": texto})["blocked"])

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

    def test_respostas_dos_personagens_percorrem_todo_o_banco(self):
        for personagem in range(len(logic.FB)):
            for papel in ("estudante", "ouvinte"):
                respostas = logic.FB[personagem][papel]
                self.assertGreater(len(respostas), 3)
                self.assertEqual(logic.fallback(personagem, papel, len(respostas) - 1),
                                 respostas[-1])
                self.assertEqual(logic.fallback(personagem, papel, len(respostas)),
                                 respostas[0])

    def test_respostas_ao_estudante_consideram_o_tema_da_mensagem(self):
        prova = self.post("/api/responder", {
            "ch": 0, "role": "estudante", "n": 0,
            "text": "Estou muito preocupado com as provas.",
        })
        amizade = self.post("/api/responder", {
            "ch": 0, "role": "estudante", "n": 0,
            "text": "Briguei com uma amiga e fiquei chateado.",
        })
        self.assertIn("escola", prova["text"])
        self.assertIn("amizade", amizade["text"])
        self.assertNotEqual(prova["text"], amizade["text"])

    def test_respostas_ao_ouvinte_consideram_a_pergunta(self):
        r = self.post("/api/responder", {
            "ch": 1, "role": "ouvinte", "n": 0,
            "text": "Como posso te ajudar?",
        })
        self.assertIn("me ouvir", r["text"])

        r = self.post("/api/responder", {
            "ch": 2, "role": "ouvinte", "n": 0,
            "text": "O que aconteceu?",
        })
        self.assertIn("provas", r["text"])

    def test_resposta_como_personagem_ouvinte_nao_inverte_os_papeis(self):
        r = self.post("/api/responder", {
            "ch": 0, "role": "estudante", "n": 0,
            "text": "Como posso te ajudar?",
        })
        self.assertIn("te ouvir", r["text"])
        self.assertIn("me contando", r["text"])

    def test_responder_preserva_recurso_de_apoio_em_mensagem_de_risco(self):
        r = self.post("/api/responder", {
            "ch": 0, "role": "estudante", "n": 0,
            "text": "Não quero mais viver.",
        })
        self.assertIn("188", r["text"])

    def test_responder_nao_processa_ofensas(self):
        response = self.c.post("/api/responder", json={
            "ch": 0, "role": "estudante", "n": 0,
            "text": "Você é um idiota.",
        })
        self.assertEqual(response.status_code, 400)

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

    def test_reflexao_gera_resumo_qualitativo_sem_valores(self):
        ans = {"humor": ["2", "1", None, None, None], "sens": ["1", "0"]}
        resultado = self.post("/api/reflexao", {"answers": ans})
        resumo = resultado["summary"]
        topicos = {topic["key"]: topic["text"] for topic in resultado["summary_topics"]}
        self.assertEqual(topicos["humor"], "mudanças em muitos dias")
        self.assertEqual(
            topicos["sens"],
            "pensamentos de não querer estar aqui ou de se machucar em alguns dias",
        )
        self.assertLessEqual(len(resumo), appmod.MAX_MSG)
        for valor in ("0", "1", "2", "3"):
            self.assertNotIn(valor, resumo)
        respostas_completas = {
            dominio["k"]: ["3"] * len(dominio["q"]) for dominio in logic.Q
        }
        resumo_completo = logic.resumir(respostas_completas)
        self.assertLessEqual(len(resumo_completo["text"]), appmod.MAX_MSG)
        self.assertEqual(len(resumo_completo["topics"]), len(logic.Q))

    def test_resumo_reflexao_e_entregue_com_topicos_estruturados(self):
        estudante, ouvinte = self.parear()
        resumo = logic.resultado({"humor": ["2"], "escola": ["1"]})
        envio = self.c.post("/api/chat/enviar", json={
            "token": estudante["token"],
            "text": resumo["summary"],
            "kind": "reflection_summary",
            "topics": resumo["summary_topics"],
        })
        self.assertEqual(envio.status_code, 200)
        mensagens = self.c.get(
            "/api/chat/mensagens?depois=0",
            headers={"X-Token": ouvinte["token"]},
        ).get_json()["mensagens"]
        self.assertEqual(mensagens[0]["kind"], "reflection_summary")
        self.assertEqual(mensagens[0]["topics"], resumo["summary_topics"])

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

    def test_pagina_inclui_treinamento_e_orientacoes_de_escuta(self):
        pagina = self.c.get("/")
        self.assertEqual(pagina.status_code, 200)
        html = pagina.get_data(as_text=True)
        self.assertIn("Treinamento rápido de escuta", html)
        self.assertIn("Você é colega ouvinte, não profissional de saúde.", html)

    def test_nota_e_feedback_de_avaliacao_sao_salvos_no_supabase(self):
        rating_id = str(uuid.uuid4())
        with patch.object(appmod, "_supabase_request", return_value=[{"id": rating_id}]) as save:
            response = self.c.post("/api/chat/avaliar", json={"nota": 2})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json(), {"ok": True, "id": rating_id})
            save.assert_called_once_with(
                "POST", "avaliacoes", {"nota": 2}, prefer="return=representation"
            )

        with patch.object(appmod, "_supabase_request", return_value=[{"id": rating_id}]) as save:
            response = self.c.post("/api/chat/feedback", json={
                "id": rating_id, "texto": "A navegação poderia ser mais simples.",
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json(), {"ok": True})
            self.assertEqual(save.call_args.args[0], "PATCH")
            self.assertEqual(save.call_args.args[2], {
                "sugestao": "A navegação poderia ser mais simples.",
            })

    def test_feedback_de_avaliacao_valida_nota_e_resposta(self):
        rating_id = str(uuid.uuid4())
        for dados in (
            {"id": "inválido", "texto": "Gostei."},
            {"id": rating_id, "texto": "   "},
            {"id": rating_id, "texto": "x" * 1001},
        ):
            with self.subTest(dados=dados):
                response = self.c.post("/api/chat/feedback", json=dados)
                self.assertEqual(response.status_code, 400)

    def test_abertura_com_tema(self):
        r = self.post("/api/abertura", {"ch": 0, "role": "estudante", "ctx": {"areas": ["sono"]}})
        self.assertIn("o sono e o corpo", r["text"])

    def test_config_e_pagina(self):
        cfg = self.c.get("/api/config").get_json()
        self.assertEqual([p["n"] for p in cfg["personas"]], ["Akiles", "André", "Ytalo"])
        self.assertEqual(self.c.get("/").status_code, 200)
        for persona in cfg["personas"]:
            for chave in ("img", "breath_in", "breath_out"):
                response = self.c.get(persona[chave])
                self.assertEqual(response.status_code, 200)
                response.close()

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

    def test_incentivo_ao_suicidio_bloqueado_no_chat(self):
        estudante, ouvinte = self.parear()
        r = self.c.post("/api/chat/enviar", json={
            "token": estudante["token"], "text": "Se mata"
        }).get_json()
        self.assertTrue(r["blocked"])
        recebidas = self.c.get(
            "/api/chat/mensagens?depois=0",
            headers={"X-Token": ouvinte["token"]},
        ).get_json()["mensagens"]
        self.assertEqual(recebidas, [])

    def test_mensagem_de_risco_devolve_contato_cvv(self):
        estudante, ouvinte = self.parear()
        r = self.c.post("/api/chat/enviar", json={
            "token": estudante["token"], "text": "Não quero existir."
        }).get_json()
        self.assertTrue(r["risk"])
        self.assertNotIn("seq", r)
        self.assertIn("não foi enviada para o colega", r["reply"])
        self.assertIn("188", r["reply"])
        self.assertIn("cvv.org.br", r["reply"])
        recebidas = self.c.get(
            "/api/chat/mensagens?depois=0",
            headers={"X-Token": ouvinte["token"]},
        ).get_json()["mensagens"]
        self.assertEqual(recebidas, [])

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
        with patch.object(appmod, "_supabase_request", return_value=[{"id": str(uuid.uuid4())}]):
            r = self.c.post("/api/chat/avaliar", json={"nota": 5})
            self.assertEqual(r.status_code, 200)
        media = self.c.get("/api/chat/avaliacao").get_json()
        self.assertEqual(media, {"media": 5.0, "quantidade": 1})
        self.assertEqual(chat.avaliacoes, {"soma": 5, "quantidade": 1})
        self.assertNotIn("id", chat.avaliacoes)
        self.assertNotIn("token", chat.avaliacoes)

    def test_supabase_usa_chave_secreta_somente_no_backend(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=None)
        response.read.return_value = b"[]"
        with patch.dict(appmod.app.config, {
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SECRET_KEY": "sb_secret_server-secret",
        }):
            with patch.object(appmod.urllib.request, "urlopen", return_value=response) as urlopen:
                appmod._supabase_request("POST", "avaliacoes", {"nota": 4})

        req = urlopen.call_args.args[0]
        self.assertEqual(req.full_url, "https://example.supabase.co/rest/v1/avaliacoes")
        self.assertEqual(req.get_header("Apikey"), "sb_secret_server-secret")
        self.assertIsNone(req.get_header("Authorization"))

    def test_avaliacao_retorna_indisponivel_sem_supabase_configurado(self):
        with patch.object(appmod, "_supabase_request", side_effect=appmod.SupabaseNotConfigured):
            response = self.c.post("/api/chat/avaliar", json={"nota": 4})
        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
