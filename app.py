"""Mente em Foco: servidor Flask.

O servidor é stateless e não registra o conteúdo das conversas: tudo que a
pessoa escreve vive só na memória da aba do navegador.
"""
from flask import Flask, jsonify, render_template, request

import logic

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # corpo máximo de 64 KB

MAX_MSG = 400            # mesmo limite do campo de texto


@app.after_request
def sem_cache(resp):
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _dados():
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}


def _persona(d):
    ch = d.get("ch")
    return ch if isinstance(ch, int) and 0 <= ch < len(logic.PERSONAS) else 0


def _papel(d):
    return "ouvinte" if d.get("role") == "ouvinte" else "estudante"


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/config")
def config():
    return jsonify({
        "personas": [{"n": p["n"], "img": f"/static/img/{p['img']}", "c": p["c"],
                      "t": p["t"], "p": p["p"], "r": p["r"]} for p in logic.PERSONAS],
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
    return jsonify({"text": logic.fallback(ch, role, n)})


@app.post("/api/reflexao")
def reflexao():
    return jsonify(logic.resultado(_dados().get("answers")))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
