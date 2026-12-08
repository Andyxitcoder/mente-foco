"""Estado temporário e thread-safe das conversas entre colegas."""
from collections import deque
from cryptography.fernet import Fernet, InvalidToken
import json
import secrets
import threading
import time
import uuid

TEMPO_FILA = 20
TEMPO_INATIVO = 15 * 60

lock = threading.Lock()
usuarios = {}
salas = {}
fila_estudantes = deque()
fila_ouvintes = deque()
chaves = {}
encerrados = {}
avaliacoes = {"soma": 0, "quantidade": 0}
_ultimo_envio = {}
_entrada_fila = {}


def _fila(papel):
    return fila_estudantes if papel == "estudante" else fila_ouvintes


def _usuario(token):
    for interno, usuario in usuarios.items():
        if secrets.compare_digest(usuario["token"], token):
            return interno, usuario
    return None, None


def _remover_da_fila(interno):
    for fila in (fila_estudantes, fila_ouvintes):
        try:
            fila.remove(interno)
        except ValueError:
            pass


def _parear(interno, usuario):
    oposta = fila_ouvintes if usuario["papel"] == "estudante" else fila_estudantes
    while oposta:
        parceiro = oposta.popleft()
        outro = usuarios.get(parceiro)
        if outro and outro["sala"] is None:
            entrou = _entrada_fila.get(parceiro)
            if entrou is None or time.time() - entrou >= TEMPO_FILA:
                _entrada_fila.pop(parceiro, None)
                continue
            sala_id = uuid.uuid4().hex
            salas[sala_id] = {
                "membros": [interno, parceiro],
                "msgs": [],
                "encerrada": False,
            }
            chaves[sala_id] = Fernet.generate_key()
            usuario["sala"] = sala_id
            outro["sala"] = sala_id
            _entrada_fila.pop(parceiro, None)
            return sala_id
    _fila(usuario["papel"]).append(interno)
    _entrada_fila[interno] = time.time()
    return None


def entrar(papel):
    """Cria um usuário anônimo e o pareia em FIFO, se houver vaga."""
    if papel not in ("estudante", "ouvinte"):
        raise ValueError("Papel inválido.")
    with lock:
        interno = uuid.uuid4().hex
        usuario = {
            "id": uuid.uuid4().hex,
            "token": secrets.token_urlsafe(16),
            "papel": papel,
            "sala": None,
            "visto": time.time(),
        }
        usuarios[interno] = usuario
        sala_id = _parear(interno, usuario)
        return {
            "id": usuario["id"],
            "token": usuario["token"],
            "papel": papel,
            "sala": sala_id,
        }


def status(token):
    """Retorna o estado da fila ou da sala autenticada pelo token."""
    agora = time.time()
    with lock:
        if not isinstance(token, str) or not token:
            return None
        interno, usuario = _usuario(token)
        if usuario is None:
            if token in encerrados:
                return {"estado": "encerrada"}
            return None
        usuario["visto"] = agora
        sala_id = usuario["sala"]
        if sala_id and sala_id in salas and not salas[sala_id]["encerrada"]:
            return {"estado": "pareado", "sala": sala_id}
        if sala_id is not None:
            return {"estado": "encerrada"}
        entrou = _entrada_fila.get(interno)
        if entrou is None or agora - entrou >= TEMPO_FILA:
            _remover_da_fila(interno)
            _entrada_fila.pop(interno, None)
            return {"estado": "sem_par"}
        fila = _fila(usuario["papel"])
        try:
            posicao = list(fila).index(interno) + 1
        except ValueError:
            posicao = 1
        return {"estado": "fila", "posicao_fila": posicao}


def token_valido(token):
    """Valida o token sem atualizar atividade ou acessar o conteúdo da sala."""
    if not isinstance(token, str) or not token:
        return False
    with lock:
        _, usuario = _usuario(token)
        return usuario is not None


def enviar(token, texto, kind=None, topics=None):
    """Modera-se no chamador; cifra e guarda uma mensagem na sala."""
    agora = time.time()
    with lock:
        interno, usuario = _usuario(token) if isinstance(token, str) else (None, None)
        if usuario is None:
            return None
        sala_id = usuario["sala"]
        sala = salas.get(sala_id)
        if sala is None or sala["encerrada"]:
            return {"erro": "encerrada"}
        if agora - _ultimo_envio.get(interno, 0) < 1:
            return {"erro": "limite"}
        fernet = Fernet(chaves[sala_id])
        seq = len(sala["msgs"]) + 1
        conteudo = texto
        if kind == "reflection_summary":
            conteudo = json.dumps(
                {"text": texto, "topics": topics}, ensure_ascii=False
            )
        sala["msgs"].append({
            "seq": seq,
            "de": usuario["id"],
            "t": fernet.encrypt(conteudo.encode("utf-8")).decode("ascii"),
            "ts": agora,
            **({"kind": kind} if kind else {}),
        })
        _ultimo_envio[interno] = agora
        usuario["visto"] = agora
        return {"seq": seq}


def mensagens(token, depois_de_seq=0):
    """Entrega somente mensagens novas, descriptografadas para um membro."""
    with lock:
        _, usuario = _usuario(token) if isinstance(token, str) else (None, None)
        if usuario is None:
            return None
        sala = salas.get(usuario["sala"])
        if sala is None or sala["encerrada"]:
            return {"erro": "encerrada"}
        fernet = Fernet(chaves[usuario["sala"]])
        novas = []
        for msg in sala["msgs"]:
            if msg["seq"] <= depois_de_seq:
                continue
            try:
                texto = fernet.decrypt(msg["t"].encode("ascii")).decode("utf-8")
            except (InvalidToken, UnicodeDecodeError) as exc:
                raise RuntimeError("Não foi possível descriptografar a conversa.") from exc
            mensagem = {**msg, "t": texto}
            if msg.get("kind") == "reflection_summary":
                try:
                    conteudo = json.loads(texto)
                except json.JSONDecodeError as exc:
                    raise RuntimeError("O resumo da reflexão está inválido.") from exc
                mensagem.update({"t": conteudo["text"], "topics": conteudo["topics"]})
            novas.append(mensagem)
        usuario["visto"] = time.time()
        return {"mensagens": novas}


def sair_da_fila(token):
    """Remove o usuário da fila e invalida seu token."""
    with lock:
        interno, usuario = _usuario(token) if isinstance(token, str) else (None, None)
        if usuario is None:
            return False
        if usuario["sala"] is not None:
            return False
        _remover_da_fila(interno)
        _entrada_fila.pop(interno, None)
        usuarios.pop(interno, None)
        _ultimo_envio.pop(interno, None)
        encerrados.pop(token, None)
        return True


def encerrar(token):
    """Apaga sala, mensagens e ambos os usuários, notificando o outro."""
    agora = time.time()
    with lock:
        if not isinstance(token, str) or not token:
            return None
        interno, usuario = _usuario(token)
        if usuario is None:
            return {"ok": True} if token in encerrados else None
        sala_id = usuario["sala"]
        if sala_id is None:
            _remover_da_fila(interno)
            _entrada_fila.pop(interno, None)
            usuarios.pop(interno, None)
            _ultimo_envio.pop(interno, None)
            return {"ok": True}
        sala = salas.pop(sala_id, None)
        chaves.pop(sala_id, None)
        if sala:
            sala["encerrada"] = True
            sala["msgs"].clear()
            for membro in sala["membros"]:
                outro = usuarios.pop(membro, None)
                _ultimo_envio.pop(membro, None)
                if outro and outro["token"] != token:
                    encerrados[outro["token"]] = agora
        encerrados[token] = agora
        return {"ok": True}


def limpar_inativos():
    """Apaga usuários, salas e chaves sem atividade há mais de 15 minutos."""
    agora = time.time()
    with lock:
        expirados = {
            interno for interno, usuario in usuarios.items()
            if agora - usuario["visto"] > TEMPO_INATIVO
        }
        salas_expiradas = {
            usuario["sala"] for interno, usuario in usuarios.items()
            if interno in expirados and usuario["sala"] is not None
        }
        for sala_id in salas_expiradas:
            sala = salas.pop(sala_id, None)
            chaves.pop(sala_id, None)
            if sala:
                sala["encerrada"] = True
                sala["msgs"].clear()
                for membro in sala["membros"]:
                    outro = usuarios.get(membro)
                    if outro and membro not in expirados:
                        encerrados[outro["token"]] = agora
                    expirados.add(membro)
        for interno in expirados:
            usuario = usuarios.pop(interno, None)
            _ultimo_envio.pop(interno, None)
            _entrada_fila.pop(interno, None)
            if usuario:
                _remover_da_fila(interno)
                if usuario["sala"] in salas:
                    salas[usuario["sala"]]["encerrada"] = True
        for token, encerrado_em in list(encerrados.items()):
            if agora - encerrado_em > TEMPO_INATIVO:
                encerrados.pop(token, None)


def _limpador_periodico():
    while True:
        time.sleep(60)
        limpar_inativos()


threading.Thread(target=_limpador_periodico, name="chat-limpador", daemon=True).start()
