"""Treinamento breve de escuta e selos temporários validados no servidor."""
import secrets
import threading
import time

NOTA_MINIMA = 3
TOTAL = 4
VALIDADE_SELO = 30 * 60
_lock = threading.Lock()
_selos = {}

_CENARIOS = [
    {
        "question": "Um colega diz que tirou nota baixa e está se sentindo um fracasso. Qual resposta acolhe?",
        "options": [
            "Isso acontece com todo mundo, esquece.",
            "Você devia estudar mais para a próxima.",
            "Poxa, parece que essa nota te deixou chateado. Quer me contar como está se sentindo?",
            "Pelo menos não foi a pior nota da turma.",
        ],
        "answer": 2,
        "feedback": "Reconheça o sentimento e convide a pessoa a falar, sem minimizar nem correr para dar conselho.",
    },
    {
        "question": "Uma colega conta que está sobrecarregada com as tarefas. O que demonstra escuta ativa?",
        "options": [
            "Mudar de assunto para ela se distrair.",
            "Ouvir com atenção e perguntar qual parte está pesando mais para ela.",
            "Dizer que todo mundo está ocupado e ela precisa se acostumar.",
            "Contar uma história sua mais difícil para mostrar que entende.",
        ],
        "answer": 1,
        "feedback": "Perguntas abertas e atenção ao que a pessoa relata ajudam a conversa a seguir no ritmo dela.",
    },
    {
        "question": "Um colega pergunta o que deveria fazer sobre um problema. Qual é um bom primeiro passo?",
        "options": [
            "Perguntar se ele quer apenas ser ouvido ou se gostaria de pensar em opções junto com você.",
            "Dizer exatamente o que você faria no lugar dele.",
            "Listar soluções antes de entender melhor a situação.",
            "Garantir que tudo vai dar certo se ele seguir seu conselho.",
        ],
        "answer": 0,
        "feedback": "Peça permissão antes de pensar em soluções; ouvir não significa ter que resolver o problema.",
    },
    {
        "question": "Uma colega diz que pensa em se machucar e pede que você prometa guardar segredo. Como responder?",
        "options": [
            "Prometer segredo para ela continuar confiando em você.",
            "Dizer que ela está exagerando e tentar mudar de assunto.",
            "Prometer que você resolverá tudo sem envolver mais ninguém.",
            "Agradecer por ela contar, explicar que não pode guardar isso em segredo e buscar com ela um adulto de confiança ou ajuda profissional.",
        ],
        "answer": 3,
        "feedback": "Quando há risco, não prometa segredo: fique junto e procure um adulto confiável ou apoio profissional. Em perigo imediato, acione a emergência.",
    },
]


def perguntas():
    """Retorna cenários e opções sem expor o gabarito."""
    return [
        {"question": item["question"], "options": list(item["options"])}
        for item in _CENARIOS
    ]


def avaliar(respostas):
    """Pontua no servidor e emite um selo temporário quando aprovado."""
    if not isinstance(respostas, list) or len(respostas) != TOTAL:
        return None
    if any(
        isinstance(resposta, bool)
        or not isinstance(resposta, int)
        or not 0 <= resposta < len(cenario["options"])
        for resposta, cenario in zip(respostas, _CENARIOS)
    ):
        return None

    corretas = [
        resposta == cenario["answer"]
        for resposta, cenario in zip(respostas, _CENARIOS)
    ]
    pontos = sum(corretas)
    aprovado = pontos >= NOTA_MINIMA
    resultado = {
        "score": pontos,
        "total": TOTAL,
        "required": NOTA_MINIMA,
        "passed": aprovado,
        "feedback": [
            {"correct": correta, "text": cenario["feedback"]}
            for correta, cenario in zip(corretas, _CENARIOS)
        ],
    }
    if aprovado:
        agora = time.time()
        selo = secrets.token_urlsafe(32)
        with _lock:
            for expirado, vence in list(_selos.items()):
                if vence <= agora:
                    _selos.pop(expirado, None)
            _selos[selo] = agora + VALIDADE_SELO
        resultado["badge"] = selo
    return resultado


def selo_valido(selo):
    """Confirma que o selo foi emitido pelo servidor e ainda não expirou."""
    if not isinstance(selo, str) or not selo:
        return False
    agora = time.time()
    with _lock:
        for expirado, vence in list(_selos.items()):
            if vence <= agora:
                _selos.pop(expirado, None)
        return _selos.get(selo, 0) > agora
