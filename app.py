"""Mente em Foco: servidor Flask e conversas temporárias em memória."""
import logging
import os

from flask import Flask, jsonify, render_template, request

import chat
import escuta
import logic
import local_ai

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # corpo máximo de 64 KB
logging.getLogger("werkzeug").disabled = True
logging.getLogger("gunicorn.access").disabled = True

MAX_MSG = 400            # mesmo limite do campo de texto


@app.after_request
def sem_cache(resp):
    resp.headers["Cache-Control"] = "no-store"
    if request.path.startswith("/api/"):
        origens = {
            origem.strip().rstrip("/")
            for origem in os.environ.get("FRONTEND_ORIGINS", "").split(",")
            if origem.strip()
        }
        origem = request.headers.get("Origin", "").rstrip("/")
        if origem and origem in origens:
            resp.headers["Access-Control-Allow-Origin"] = origem
            resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Token"
            resp.headers["Access-Control-Max-Age"] = "600"
            resp.headers.add("Vary", "Origin")
    return resp


@app.before_request
def limpar_chat_inativo():
    chat.limpar_inativos()


def _dados():
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}


def _persona(d):
    ch = d.get("ch")
    return ch if isinstance(ch, int) and 0 <= ch < len(logic.PERSONAS) else 0


def _papel(d):
    return "ouvinte" if d.get("role") == "ouvinte" else "estudante"


def _token(d=None):
    d = d or {}
    value = request.headers.get("X-Token") or d.get("token")
    return value if isinstance(value, str) else ""


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/config")
def config():
    return jsonify({
        "personas": [{"n": p["n"], "img": f"/static/img/{p['img']}",
                      "breath_in": f"/static/img/{p['breath_in']}",
                      "breath_out": f"/static/img/{p['breath_out']}",
                      "c": p["c"], "t": p["t"], "p": p["p"], "r": p["r"]}
                     for p in logic.PERSONAS],
        "breath": logic.BREATH,
        "reflexao": {
            "opts": logic.OPTS, "skip": logic.SKIP,
            "q": [{k: d[k] for k in ("k", "t", "c", "i", "q")} | ({"sens": True} if d.get("sens") else {})
                  for d in logic.Q],
        },
    })


@app.post("/api/abertura")
def abertura():
    d = _dados()
    return jsonify({"text": logic.abertura(_persona(d), _papel(d), d.get("ctx"))})


@app.post("/api/moderar")
def moderar():
    texto = str(_dados().get("text", ""))[:MAX_MSG]
    r = logic.moderar(texto)
    if r["risk"]:
        r["reply"] = logic.RISKMSG
    return jsonify(r)


@app.post("/api/responder")
def responder():
    d = _dados()
    ch, role = _persona(d), _papel(d)
    texto = d.get("text")
    if not isinstance(texto, str) or not texto.strip():
        return jsonify({"error": "A mensagem precisa ser texto."}), 400
    texto = texto.strip()[:MAX_MSG]
    moderacao = logic.moderar(texto)
    if moderacao["blocked"]:
        return jsonify({"error": "Mensagem bloqueada pela moderação."}), 400
    if moderacao["risk"]:
        return jsonify({"text": logic.RISKMSG, "risk": True})
    try:
        if not local_ai.assunto_permitido(texto, d.get("msgs")):
            return jsonify({"text": logic.OFFTOPICMSG, "off_topic": True})
        resposta = local_ai.responder(ch, role, texto, d.get("msgs"))
    except local_ai.LocalAIError:
        return jsonify({
            "error": "A IA local está indisponível. Verifique se o Ollama está ativo e tente novamente."
        }), 503
    moderacao_resposta = logic.moderar(resposta)
    if moderacao_resposta["blocked"]:
        return jsonify({"error": "A resposta gerada não passou pela moderação."}), 503
    if moderacao_resposta["risk"]:
        return jsonify({"text": logic.RISKMSG, "risk": True})
    historico = d.get("msgs") if isinstance(d.get("msgs"), list) else []
    try:
        if not local_ai.assunto_permitido(
            resposta, [*historico, {"w": "me", "t": texto}]
        ):
            return jsonify({"text": logic.OFFTOPICMSG, "off_topic": True})
    except local_ai.LocalAIError:
        return jsonify({
            "error": "Não foi possível validar o assunto da resposta. Tente novamente."
        }), 503
    return jsonify({"text": resposta})


@app.post("/api/reflexao")
def reflexao():
    return jsonify(logic.resultado(_dados().get("answers")))


@app.get("/api/escuta/quiz")
def escuta_quiz():
    return jsonify({"questions": escuta.perguntas()})


@app.post("/api/escuta/avaliar")
def escuta_avaliar():
    resultado = escuta.avaliar(_dados().get("answers"))
    if resultado is None:
        return jsonify({"error": "Envie uma opção válida para cada situação."}), 400
    return jsonify(resultado)


@app.post("/api/chat/entrar")
def chat_entrar():
    dados = _dados()
    papel = dados.get("role")
    if papel not in ("estudante", "ouvinte"):
        return jsonify({"error": "Escolha estudante ou ouvinte."}), 400
    if papel == "ouvinte" and not escuta.selo_valido(dados.get("badge")):
        return jsonify({
            "error": "Conclua o treinamento de escuta para receber o selo de ouvinte."
        }), 403
    sessao = chat.entrar(papel)
    return jsonify({k: sessao[k] for k in ("id", "token", "papel")})


@app.get("/api/chat/status")
def chat_status():
    estado = chat.status(_token())
    if estado is None:
        return jsonify({"error": "Token inválido."}), 401
    return jsonify(estado)


@app.post("/api/chat/enviar")
def chat_enviar():
    dados = _dados()
    token = _token(dados)
    if not chat.token_valido(token):
        return jsonify({"error": "Token inválido."}), 401
    texto = dados.get("text")
    if not isinstance(texto, str):
        return jsonify({"error": "A mensagem precisa ser texto."}), 400
    texto = texto[:MAX_MSG].strip()
    if not texto:
        return jsonify({"error": "A mensagem não pode estar vazia."}), 400

    moderacao = logic.moderar(texto)
    if moderacao["blocked"]:
        return jsonify({"blocked": True})

    resultado = chat.enviar(token, texto)
    if resultado is None:
        return jsonify({"error": "Token inválido."}), 401
    if resultado.get("erro") == "limite":
        return jsonify({"error": "Aguarde um segundo antes de enviar outra mensagem."}), 429
    if resultado.get("erro") == "encerrada":
        return jsonify({"error": "A conversa foi encerrada."}), 409
    resposta = {"seq": resultado["seq"]}
    if moderacao["risk"]:
        resposta.update({"risk": True, "reply": logic.RISKMSG})
    return jsonify(resposta)


@app.get("/api/chat/mensagens")
def chat_mensagens():
    token = _token()
    try:
        depois = int(request.args.get("depois", "0"))
        if depois < 0:
            raise ValueError
    except ValueError:
        return jsonify({"error": "Sequência inválida."}), 400
    resultado = chat.mensagens(token, depois)
    if resultado is None:
        return jsonify({"error": "Token inválido."}), 401
    if resultado.get("erro") == "encerrada":
        return jsonify({"error": "A conversa foi encerrada."}), 409
    return jsonify(resultado)


@app.post("/api/chat/encerrar")
def chat_encerrar():
    resultado = chat.encerrar(_token(_dados()))
    if resultado is None:
        return jsonify({"error": "Token inválido."}), 401
    return jsonify(resultado)


@app.post("/api/chat/sair-da-fila")
def chat_sair_da_fila():
    if not chat.sair_da_fila(_token(_dados())):
        return jsonify({"error": "Token inválido ou sessão já pareada."}), 401
    return jsonify({"ok": True})


@app.post("/api/chat/avaliar")
def chat_avaliar():
    nota = _dados().get("nota")
    if isinstance(nota, bool) or not isinstance(nota, int) or not 1 <= nota <= 5:
        return jsonify({"error": "A nota deve ser um inteiro entre 1 e 5."}), 400
    with chat.lock:
        chat.avaliacoes["soma"] += nota
        chat.avaliacoes["quantidade"] += 1
    return jsonify({"ok": True})


@app.get("/api/chat/avaliacao")
def chat_avaliacao():
    with chat.lock:
        quantidade = chat.avaliacoes["quantidade"]
        media = chat.avaliacoes["soma"] / quantidade if quantidade else None
    return jsonify({"media": media, "quantidade": quantidade})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
