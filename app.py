"""Mente em Foco: servidor Flask e conversas temporárias em memória."""
import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid

from flask import Flask, jsonify, render_template, request
from dotenv import load_dotenv

import chat
import escuta
import logic

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # corpo máximo de 64 KB
logging.getLogger("werkzeug").disabled = True
logging.getLogger("gunicorn.access").disabled = True

MAX_MSG = 400            # mesmo limite do campo de texto
MAX_FEEDBACK = 1000


class SupabaseNotConfigured(Exception):
    """Supabase credentials are missing from the server environment."""


class SupabaseError(Exception):
    """Supabase request failed or returned an invalid response."""


def _supabase_request(method, path, body=None, prefer=None):
    base_url = app.config.get("SUPABASE_URL") or os.environ.get("SUPABASE_URL")
    secret_key = app.config.get("SUPABASE_SECRET_KEY") or os.environ.get(
        "SUPABASE_SECRET_KEY"
    )
    legacy_key = app.config.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get(
        "SUPABASE_SERVICE_ROLE_KEY"
    )
    api_key = secret_key or legacy_key
    if not base_url or not api_key:
        raise SupabaseNotConfigured
    parsed_url = urllib.parse.urlsplit(base_url)
    local_http = (
        parsed_url.scheme == "http"
        and parsed_url.hostname in {"localhost", "127.0.0.1", "::1"}
    )
    if (
        (parsed_url.scheme != "https" and not local_http)
        or not parsed_url.netloc
        or parsed_url.path not in ("", "/")
        or parsed_url.query
        or parsed_url.fragment
    ):
        raise SupabaseError

    headers = {"apikey": api_key, "Accept": "application/json"}
    if legacy_key and not secret_key:
        headers["Authorization"] = f"Bearer {legacy_key}"
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    if prefer:
        headers["Prefer"] = prefer

    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/rest/v1/{path}",
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as response:
            content = response.read()
    except (urllib.error.URLError, TimeoutError) as error:
        raise SupabaseError from error
    if not content:
        return []
    try:
        result = json.loads(content)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SupabaseError from error
    if not isinstance(result, list):
        raise SupabaseError
    return result


@app.after_request
def sem_cache(resp):
    resp.headers["Cache-Control"] = "no-store"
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
    n = d.get("n") if isinstance(d.get("n"), int) else 0
    texto = d.get("text", "")
    if isinstance(texto, str):
        texto = texto[:MAX_MSG]
        moderacao = logic.moderar(texto)
        if moderacao["risk"]:
            return jsonify({"text": logic.RISKMSG})
        if moderacao["blocked"]:
            return jsonify({"error": "A mensagem não pode ser enviada."}), 400
    return jsonify({"text": logic.resposta_personagem(ch, role, n, texto)})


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
    kind = dados.get("kind")
    topics = None
    if kind is not None:
        if kind != "reflection_summary":
            return jsonify({"error": "Tipo de mensagem inválido."}), 400
        recebidos = dados.get("topics")
        dominios = {dominio["k"]: dominio for dominio in logic.Q}
        if not isinstance(recebidos, list) or len(recebidos) > len(dominios):
            return jsonify({"error": "Tópicos do resumo inválidos."}), 400
        topics = []
        vistos = set()
        for topico in recebidos:
            if not isinstance(topico, dict):
                return jsonify({"error": "Tópicos do resumo inválidos."}), 400
            chave, descricao = topico.get("key"), topico.get("text")
            if (
                chave not in dominios
                or chave in vistos
                or not isinstance(descricao, str)
                or not descricao
                or len(descricao) > 200
            ):
                return jsonify({"error": "Tópicos do resumo inválidos."}), 400
            vistos.add(chave)
            topics.append({"key": chave, "text": descricao})

    moderacao = logic.moderar(texto)
    if moderacao["blocked"]:
        return jsonify({"blocked": True})
    if moderacao["risk"]:
        return jsonify({"risk": True, "reply": logic.RISKMSG})

    resultado = chat.enviar(token, texto, kind=kind, topics=topics)
    if resultado is None:
        return jsonify({"error": "Token inválido."}), 401
    if resultado.get("erro") == "limite":
        return jsonify({"error": "Aguarde um segundo antes de enviar outra mensagem."}), 429
    if resultado.get("erro") == "encerrada":
        return jsonify({"error": "A conversa foi encerrada."}), 409
    return jsonify({"seq": resultado["seq"]})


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
    try:
        rows = _supabase_request(
            "POST",
            "avaliacoes",
            {"nota": nota},
            prefer="return=representation",
        )
    except SupabaseNotConfigured:
        app.logger.error("SUPABASE_URL e SUPABASE_SECRET_KEY não configurados.")
        return jsonify({"error": "A avaliação não está disponível no momento."}), 503
    except SupabaseError:
        app.logger.exception("Não foi possível salvar a nota no Supabase.")
        return jsonify({"error": "Não foi possível registrar a avaliação. Tente novamente."}), 502
    if not rows or not isinstance(rows[0], dict) or not rows[0].get("id"):
        app.logger.error("Supabase não retornou o ID da avaliação salva.")
        return jsonify({"error": "Não foi possível registrar a avaliação. Tente novamente."}), 502
    try:
        rating_id = str(uuid.UUID(rows[0]["id"]))
    except (ValueError, TypeError, AttributeError):
        app.logger.error("Supabase retornou um ID de avaliação inválido.")
        return jsonify({"error": "Não foi possível registrar a avaliação. Tente novamente."}), 502
    with chat.lock:
        chat.avaliacoes["soma"] += nota
        chat.avaliacoes["quantidade"] += 1
    return jsonify({"ok": True, "id": rating_id})


@app.post("/api/chat/feedback")
def chat_feedback():
    dados = _dados()
    rating_id, texto = dados.get("id"), dados.get("texto")
    if not isinstance(rating_id, str):
        return jsonify({"error": "Identificador de avaliação inválido."}), 400
    try:
        rating_id = str(uuid.UUID(rating_id))
    except ValueError:
        return jsonify({"error": "Identificador de avaliação inválido."}), 400
    if not isinstance(texto, str):
        return jsonify({"error": "A resposta precisa ser texto."}), 400
    texto = texto.strip()
    if not texto:
        return jsonify({"error": "Escreva uma resposta antes de enviar."}), 400
    if len(texto) > MAX_FEEDBACK:
        return jsonify({"error": f"A resposta deve ter no máximo {MAX_FEEDBACK} caracteres."}), 400

    try:
        rows = _supabase_request(
            "PATCH",
            "avaliacoes?" + urllib.parse.urlencode({
                "id": f"eq.{rating_id}",
                "sugestao": "is.null",
            }),
            {"sugestao": texto},
            prefer="return=representation",
        )
    except SupabaseNotConfigured:
        app.logger.error("SUPABASE_URL e SUPABASE_SECRET_KEY não configurados.")
        return jsonify({"error": "O envio da resposta não está disponível no momento."}), 503
    except SupabaseError:
        app.logger.exception("Não foi possível salvar a resposta no Supabase.")
        return jsonify({"error": "Não foi possível salvar sua resposta. Tente novamente."}), 502
    if not rows:
        return jsonify({"error": "Esta avaliação já recebeu uma resposta ou não foi encontrada."}), 409
    return jsonify({"ok": True})


@app.get("/api/chat/avaliacao")
def chat_avaliacao():
    with chat.lock:
        quantidade = chat.avaliacoes["quantidade"]
        media = chat.avaliacoes["soma"] / quantidade if quantidade else None
    return jsonify({"media": media, "quantidade": quantidade})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
