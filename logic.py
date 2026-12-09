"""Regras de negócio do Mente em Foco: moderação, risco, personagens,
espaço de reflexão (pontuação e sugestões) e mensagens automáticas.

Nada aqui guarda dados: o servidor é stateless e as conversas existem
apenas na memória da aba do navegador.
"""
import re
import unicodedata

# ---------------------------------------------------------------- texto
def norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


# ------------------------------------------------------------- moderação
ABUSE = re.compile(
    r"(^|[^a-z])(idiota|imbecil|retardad[oa]|babaca|otari[oa]|fdp|"
    r"filh[oa] da puta|filh[oa] da mae|desgracad[oa]|merda|porra|caralho|"
    r"vagabund[oa]|cretin[oa]|troux[ao]|arrombado|corno|burro|anta|jumento|"
    r"bosta|lixo|puta|puto|cuz[aã]o|inutil|fracassad[oa]|ridicul[oa]|"
    r"patetic[oa]|nojent[oa]|escrot[oa]|canalha|piranha|safad[oa]|"
    r"viado|bicha|boiol[ao]|traveco|sapat[aã]o|mongol|aleijad[oa]|debil mental|"
    r"preto imundo|negro imundo|preto de merda|negro de merda|"
    r"macaco imundo|macaco nojento|crioulo|"
    r"gay de merda|lesbica de merda|volta pro armario|"
    r"volta pro seu pais|volta para o seu pais|estrangeiro imundo|"
    r"estrangeiro de merda|imigrante nojento|gringo de merda|"
    r"vai se f[ou]+der|vai se lascar|vai tomar no (seu )?cu|"
    r"vai pra merda|vai a merda|vai pro inferno|vai para o inferno|"
    r"vai pro caralho|vai pra puta que pariu|vai a puta que pariu|"
    r"puta que pariu|vtnc|vsf|pqp|cala a boca|odeio voce|voce e um lixo|"
    r"nao presta|nao serve pra nada|nao serve para nada|"
    r"ninguem gosta de voce|ninguem te suporta|ninguem te quer|"
    r"ninguem liga pra voce|some daqui|quem te aguenta|"
    r"se mata|vai se matar|devia se matar|deveria se matar|"
    r"vai se suicidar|tomara que morra|tomara que voce morra|"
    r"melhor voce morrer|ninguem vai sentir sua falta|"
    r"ninguem sentiria sua falta)(?![a-z])"
)
SELF = re.compile(r"(me sinto|eu sou|sou|me acho)\s+(um|uma)?\s*$")
RISK = re.compile(
    r"(quero morrer|"
    r"(?:quero|queria|vou|penso em|pensando em|estou pensando em|"
    r"tenho vontade de|planejo|pretendo) me matar|"
    r"(?:quero|queria|vou|penso em|pensando em|estou pensando em|"
    r"tenho vontade de|planejo|pretendo) me suicid\w*|"
    r"(?:queria|tenho vontade de|estou com vontade de) morrer"
    r"(?! de (?:rir|vergonha))|"
    r"nao quero (?:mais )?(?:viver|continuar)|nao aguento mais viver|"
    r"nao tenho (?:mais )?(?:vontade|motivo|razao) de viver|"
    r"sem (?:vontade|motivo|razao) de viver|"
    r"tirar (a )?(minha|propria) vida|acabar com (tudo|minha vida|a minha vida)|"
    r"(?:vou|quero|queria) acabar comigo|dar cabo (?:de mim|da minha vida)|"
    r"me machucar|me cortar|me ferir|"
    r"automutil\w*|autoagress\w*|autoles\w*|"
    r"quero sumir|sumir pra sempre|quero desaparecer pra sempre|"
    r"nao quero existir|nao quero mais existir|quero deixar de existir|"
    r"nao quero mais estar aqui|nao vejo sentido em (viver|continuar)|"
    r"suicid\w*|"
    r"(?:ideacao|pensamentos?) suicid\w*|melhor sem mim|"
    r"nao tenho motivo pra viver|nao ha razao pra viver|"
    r"overdose|estou em perigo|nao estou segur[oa]|preciso de ajuda urgente)"
)
RISKMSG = (
    "Sua mensagem não foi enviada para o colega. Sinto muito que esteja tão difícil. "
    "Você não está sozinho. Ligue agora para o 188, o CVV, gratuito e 24 horas, ou "
    "converse por chat em cvv.org.br. Se puder, fale também com um adulto de confiança."
)


def ofensivo(n: str) -> bool:
    """Ofensa dirigida a alguém. 'Me sinto um idiota' (autocrítica) passa."""
    for m in ABUSE.finditer(n):
        antes = n[max(0, m.start() - 25): m.start() + len(m.group(1))]
        if not SELF.search(antes):
            return True
    return False


def moderar(texto: str) -> dict:
    n = norm(texto).translate(str.maketrans({
        "1": "i", "0": "o", "3": "e", "4": "a", "5": "s", "7": "t",
        "@": "a", "$": "s",
    }))
    n = re.sub(r"(?<=[a-z])[^a-z\s]+(?=[a-z])", "", n)
    compacto = re.sub(r"([a-z])\1+", r"\1", n)
    return {
        "blocked": ofensivo(n) or ofensivo(compacto),
        "risk": bool(RISK.search(n) or RISK.search(compacto)),
    }


# ----------------------------------------------------------- personagens
PERSONAS = [
    {
        "n": "Akiles", "img": "akiles.jpg", "c": "#B3C0FF", "p": 1.0, "r": 1.0,
        "breath_in": "akilesinspirando.jpeg", "breath_out": "akilesexpirando.jpeg",
        "t": "o amigo que todo mundo queria ter",
    },
    {
        "n": "André", "img": "andre.jpg", "c": "#AEEBD0", "p": 0.8, "r": 1.08,
        "breath_in": "andreinspirando.jpeg", "breath_out": "andreexpirando.jpeg",
        "t": "faz rir e fica do seu lado",
    },
    {
        "n": "Ytalo", "img": "ytalo.jpg", "c": "#FFD485", "p": 0.95, "r": 0.85,
        "breath_in": "ytaloinspirando.jpeg", "breath_out": "ytaloexpirando.jpeg",
        "t": "filosofa e analisa, com calma",
    },
]

FB = [
    {"estudante": [
        "Que bom que você veio falar comigo. Não precisa contar tudo de uma vez — por onde quer começar?",
        "Poxa, parece que isso ficou pesado. O que mais tem te preocupado nessa história?",
        "Obrigado por confiar em mim. Como você está se sentindo agora, sem precisar encontrar a palavra perfeita?",
        "Posso só te ouvir, ou a gente pode pensar em opções juntos. O que seria melhor pra você?",
        "Você não precisa passar por isso sozinho. Tem alguém de confiança com quem também gostaria de conversar?",
        "Tô aqui com você. O que você gostaria que eu entendesse melhor?",
    ], "ouvinte": [
        "É que eu tento estudar, mas quando vejo tudo que falta, fico sem saber por onde começar.",
        "Também fico com medo de decepcionar minha família, mesmo me esforçando.",
        "Não acho que eu precise de uma solução agora; queria falar sem me sentir julgado.",
        "Quando você pergunta, percebo que tô bem cansado e tentando esconder isso.",
        "Talvez eu possa escolher uma matéria e pedir ajuda em vez de tentar resolver tudo hoje.",
        "Obrigado por ficar aqui comigo. Ainda tô preocupado, mas já não parece que preciso guardar tudo sozinho.",
    ]},
    {"estudante": [
        "Pode falar do jeito que vier — sem roteiro e sem precisar fazer graça. O que tá pegando?",
        "Parece que isso tá ocupando bastante espaço. Qual parte tá mais difícil hoje?",
        "Não vou transformar o que você contou em piada. Quer me contar um pouco mais?",
        "Você prefere que eu só escute ou quer pensar em algum próximo passo comigo?",
        "O que costuma te dar uma pausa, nem que seja por alguns minutos?",
        "Valeu por confiar em mim. Não tenho resposta mágica, mas posso ficar aqui e ouvir.",
    ], "ouvinte": [
        "Tentei estudar três matérias ao mesmo tempo e acabei encarando o teto. Tô perdido.",
        "E quanto mais eu penso em decepcionar todo mundo, mais difícil fica até começar.",
        "Hoje não tô com vontade de fazer piada. Só precisava falar sem ouvir que é bobagem.",
        "Acho que dividir a lista em partes menores pode ajudar, mas não sei se vou conseguir.",
        "Talvez eu peça ajuda pra professora com a matéria que mais me travou.",
        "Valeu por ouvir sem sermão. Até as abas da minha cabeça parecem um pouquinho menos lotadas.",
    ]},
    {"estudante": [
        "Saudações. Podemos começar pelo que está mais presente para você agora; não há pressa.",
        "Pelo que você descreve, isso parece importante. Que parte merece atenção primeiro?",
        "Não quero interpretar por você. Como você nomearia o que está sentindo?",
        "Às vezes, ser ouvido já muda a forma de olhar para um problema. Você gostaria de continuar?",
        "Você prefere acolhimento neste momento ou ajuda para organizar algumas possibilidades?",
        "Agradeço por dividir isso. Se estiver difícil demais para lidar sozinho, podemos pensar em alguém de confiança para procurar.",
    ], "ouvinte": [
        "Sinto que as provas tomaram mais espaço na minha cabeça do que eu gostaria.",
        "A expectativa de acertar tudo me faz esquecer que também posso aprender com os erros.",
        "Não sei bem do que preciso. Talvez só de alguém que me escute sem apressar uma conclusão.",
        "Quando penso em uma coisa de cada vez, a situação parece um pouco mais possível.",
        "Talvez conversar com alguém da escola ajude; ainda estou pensando em como começar.",
        "Obrigado pela escuta. O problema não desapareceu, mas consigo olhar para ele com um pouco mais de calma.",
    ]},
]

OPEN = [
    {"estudante": "E aí, eu sou o Akiles! Pode falar no seu ritmo, sem precisar organizar tudo antes. Por onde quer começar?",
     "ouvinte": "Oi... posso desabafar? Estou com muita pressão por causa das provas."},
    {"estudante": "E aí, eu sou o André! Pode falar sem roteiro e sem precisar fazer graça. O que tá pegando?",
     "ouvinte": "E aí... posso desabafar? As provas tão me engolindo e nem piada eu consigo fazer."},
    {"estudante": "Saudações. Sou o Ytalo. Podemos começar pelo que está mais presente para você agora; não há pressa.",
     "ouvinte": "Saudações. Poderia desabafar? A pressão das provas está ocupando bastante espaço na minha cabeça."},
]

BREATH = [
    {"i": "Vamos respirar juntos. Fica do jeito que estiver, sem forçar. Se sentir tontura, volte ao seu ritmo normal.",
     "c": "Muito bem. Repara como o corpo respondeu. Quando quiser, a gente volta."},
    {"i": "Calma, tô aqui. Vamos respirar juntos, sem pressa e sem forçar. Se ficar tonto, é só voltar ao normal.",
     "c": "Mandou bem. Sente como o corpo desacelerou. Quando quiser, a gente volta."},
    {"i": "Vamos respirar juntos, com serenidade e sem esforço. Se notar tontura, retome o ritmo natural.",
     "c": "Muito bem. Observe como o corpo se acalmou. Retornamos quando quiser."},
]

# --------------------------------------------------- espaço de reflexão
OPTS = ["Nunca", "Alguns dias", "Muitos dias", "Quase todo dia"]
SKIP = "Prefiro não responder"
_FQ = "Pense nas últimas duas semanas. Com que frequência isso aconteceu?"

Q = [
    {"k": "humor", "t": "Seu ânimo", "c": "#BFC8FF", "w": .25, "i": _FQ, "q": [
        "Coisas que você costuma curtir ficaram com menos graça.",
        "Você se sentiu mais para baixo ou desanimado do que de costume.",
        "Sua energia ficou mais baixa do que o normal.",
        "Foi difícil manter a atenção nos estudos.",
        "Você foi muito duro consigo mesmo, mais do que seria com um amigo."]},
    {"k": "ansiedade", "t": "A mente acelerada", "c": "#B8EBD3", "w": .2, "i": _FQ, "q": [
        "Você se sentiu mais tenso ou agitado do que o normal.",
        "As preocupações foram difíceis de desligar.",
        "Muitas preocupações vieram ao mesmo tempo.",
        "Foi difícil relaxar, mesmo nos momentos de folga."]},
    {"k": "sono", "t": "Sono e corpo", "c": "#FFD98A", "w": .1, "i": _FQ, "q": [
        "O sono ficou diferente do seu normal (dormiu pouco ou demais).",
        "Sua vontade de comer mudou bastante.",
        "Seu corpo reclamou (dor de cabeça, de barriga ou aperto no peito) sem causa clara."]},
    {"k": "escola", "t": "Escola e cobranças", "c": "#BFC8FF", "w": .15, "i": _FQ, "q": [
        "Provas e tarefas pareceram mais do que dava para encarar.",
        "Você sentiu o peso da expectativa de familiares ou professores.",
        "As cobranças foram se acumulando."]},
    {"k": "relacoes", "t": "Convivência", "c": "#B8EBD3", "w": .15, "i": _FQ, "q": [
        "Você se sentiu sozinho, mesmo estando perto de outras pessoas.",
        "Você viveu situações em que foi deixado de lado ou virou piada de um jeito que machucou."]},
    {"k": "sens", "t": "Momentos mais pesados", "c": "#FFD98A", "w": 0, "sens": True,
     "i": ("Estas duas perguntas são feitas a todo mundo, porque muita gente passa por isso em "
           "silêncio e falar ajuda. Sentir isso não é fraqueza. Responda às duas perguntas. Se precisar de "
           "alguém agora: 188 (CVV, 24 h)."),
     "q": ["Passou pela sua cabeça o desejo de não estar mais aqui.",
           "Passou pela sua cabeça a ideia de se machucar de propósito."]},
    {"k": "bem", "t": "O que te sustenta", "c": "#FFD98A", "w": .15, "pos": True,
     "i": "Agora, coisas boas. Aqui, quanto mais vezes, melhor.", "q": [
        "Você se sentiu alegre ou de bom humor.",
        "Você se sentiu calmo e tranquilo.",
        "Você acordou se sentindo descansado.",
        "Alguma coisa do seu dia despertou seu interesse.",
        "Você teve alguém de confiança para conversar."]},
]
_QPOR_K = {d["k"]: d for d in Q}

LB = {"humor": "o seu ânimo", "ansiedade": "a mente acelerada", "sono": "o sono e o corpo",
      "escola": "a pressão da escola", "relacoes": "a convivência com as pessoas",
      "bem": "a falta de leveza e descanso"}
FORCA = {"humor": "o ânimo", "ansiedade": "a calma", "sono": "o corpo",
         "escola": "a rotina escolar", "relacoes": "as relações", "bem": "a leveza"}

SUG = {
    "humor": {"h": "Cuidar do seu ânimo",
              "p": "Quando o ânimo cai, tudo pesa mais, e isso não é falta de força de vontade. É um sinal de que você precisa de mais cuidado, não de mais cobrança. Passos pequenos costumam funcionar melhor que grandes mudanças.",
              "a": ["Escolha uma coisa pequena e agradável por dia (uma música, uma caminhada de 10 minutos, um lanche de que gosta) e trate como compromisso.",
                    "Pegue um pouco de luz natural e se mova do jeito que for possível.",
                    "Conte a alguém de confiança que anda mais desanimado. Falar costuma aliviar mais do que parece."]},
    "ansiedade": {"h": "Desacelerar a mente",
                  "p": "A mente acelerada é o corpo em modo de alerta. A boa notícia é que o corpo também aprende a desacelerar, e isso se treina aos poucos.",
                  "a": ["Use o botão “Respirar agora”: a saída do ar mais longa ajuda o corpo a sair do alerta. Vale antes de estudar ou de dormir.",
                        "Anote as preocupações num papel e marque quais dá para resolver hoje. O resto pode esperar.",
                        "Reserve 10 minutos para “se preocupar” e, fora dele, volte a atenção ao que está na sua frente."]},
    "sono": {"h": "Dar uma chance ao seu corpo",
             "p": "Sono, apetite e sensações no corpo costumam acompanhar o que sentimos. Cuidar da rotina do corpo também ajuda a cabeça.",
             "a": ["Tente dormir e acordar em horários parecidos e deixe o celular longe da cama por 30 minutos antes de dormir.",
                   "Faça pausas para beber água e comer em horários regulares, mesmo nos dias corridos.",
                   "Se a dor ou o aperto continuarem, conte a um adulto e procure a UBS para olhar o corpo com carinho."]},
    "escola": {"h": "Aliviar o peso das cobranças",
               "p": "Quando tudo parece urgente, a cabeça trava. Dividir o que precisa ser feito devolve a sensação de controle, e pedir ajuda faz parte de estudar bem.",
               "a": ["Liste tudo o que há para fazer, escolha as três coisas mais importantes da semana e comece pela menor.",
                     "Estude em blocos de 25 minutos com 5 de pausa, e pare de verdade nas pausas.",
                     "Converse com um professor ou com a coordenação sobre prazos. Muita gente só precisa de um combinado para respirar."]},
    "relacoes": {"h": "Fortalecer os laços",
                 "p": "Sentir-se sozinho ou deixado de lado dói de verdade. Você merece ser tratado com respeito e ter pessoas por perto, e uma boa conexão já faz diferença.",
                 "a": ["Escolha uma pessoa e mande uma mensagem simples, como “e aí, tá a fim de conversar?”.",
                       "Procure uma atividade, esporte ou grupo em que você se sinta parte, mesmo que pequeno.",
                       "Se alguém te machuca com exclusão ou zoação pesada, conte a um adulto de confiança ou à coordenação. Você não precisa aguentar isso sozinho."]},
    "bem": {"h": "Reabastecer o que te sustenta",
            "p": "Parece que anda faltando leveza e descanso. Alegria e calma também se cultivam, em doses pequenas e regulares.",
            "a": ["Reserve um momento por dia só seu e sem cobrança (jogar, desenhar, ouvir música, conversar).",
                  "Proteja suas horas de descanso como protegeria um compromisso importante.",
                  "Pense em uma pessoa ou lugar em que você se sente bem e vá lá nesta semana."]},
}

HP = [
    "Seus sinais parecem leves agora. Continue cuidando do que te faz bem e volte aqui se algo mudar.",
    "Se esse desgaste durar mais de duas semanas, vale conversar com alguém de confiança ou com o(a) orientador(a) da escola.",
    "Vale muito conversar com um(a) psicólogo(a) ou com a UBS do seu bairro. O SUS oferece atendimento gratuito, e buscar apoio é um gesto de cuidado.",
    "Seria importante falar com um profissional e com um adulto de confiança ainda esta semana: UBS, CAPS da sua cidade ou psicólogo(a). O CVV (188) atende 24 horas, por telefone ou chat.",
]


def _valores(raw, n):
    """Normaliza as respostas de um domínio: ints 0-3 e flag de 'prefiro não responder'."""
    vals, pulou = [], False
    for x in (raw if isinstance(raw, list) else [])[:n]:
        s = None if x is None else str(x)
        if s == "x":
            pulou = True
        elif s in ("0", "1", "2", "3"):
            vals.append(int(s))
    return vals, pulou


def calcular(respostas: dict) -> dict:
    respostas = respostas if isinstance(respostas, dict) else {}
    safety = skip = False
    idx = wt = 0.0
    L = {}
    for d in Q:
        vals, pulou = _valores(respostas.get(d["k"]), len(d["q"]))
        if d.get("sens"):
            safety = safety or any(v > 0 for v in vals)
            skip = skip or pulou
            continue
        if not vals:
            continue
        p = sum(vals) / (3 * len(vals))
        if d.get("pos"):
            p = 1 - p
        L[d["k"]] = p
        idx += p * d["w"]
        wt += d["w"]
    o = idx / wt if wt else 0
    nivel = 0 if o < .25 else 1 if o < .4 else 2 if o < .55 else 3
    hu, an = L.get("humor", 0), L.get("ansiedade", 0)
    nivel = max(nivel, 3 if (hu >= .6 or an >= .7) else 2 if (hu >= .4 or an >= .5) else 0)
    if safety:
        nivel = 3
    areas = [k for k, v in sorted(L.items(), key=lambda e: -e[1]) if v >= .4][:2]
    fortes = [k for k, v in L.items() if v < .2]
    return {"l": nivel, "safety": safety, "skip": skip, "areas": areas, "strong": fortes}


def resultado(respostas: dict) -> dict:
    """Resultado pronto para a tela. Os números nunca saem do servidor."""
    R = calcular(respostas)
    resumo = resumir(respostas)
    nomes = " e ".join(LB[k] for k in R["areas"])
    if R["areas"]:
        lead = (f"Nestas duas semanas, o que apareceu com mais força foi {nomes}. Isso não é um "
                "rótulo: é um mapa de onde um cuidado extra pode ajudar agora. Aqui vão sugestões "
                "pensadas para isso.")
    else:
        lead = ("Pelo que você contou, nada pesou demais nestas duas semanas. Mesmo assim, aqui vão "
                "ideias para manter o equilíbrio e cuidar de você.")
    sugestoes = [{**SUG[k], "c": _QPOR_K[k]["c"]} for k in (R["areas"] or ["bem"])]
    forca = ("O que parece mais firme em você agora: "
             + ", ".join(FORCA[k] for k in R["strong"]) + ". Isso é um recurso seu.") if R["strong"] else ""
    return {
        "safety": R["safety"], "skip": R["skip"], "lead": lead, "sugestoes": sugestoes,
        "forca": forca, "hp": HP[R["l"]], "summary": resumo["text"],
        "summary_topics": resumo["topics"],
        "ctx": {"areas": R["areas"], "l": R["l"], "safety": R["safety"]},
    }


def resumir(respostas: dict) -> dict:
    """Cria um resumo qualitativo sem divulgar valores ou pontuação."""
    respostas = respostas if isinstance(respostas, dict) else {}
    descricoes = {
        "humor": "mudanças",
        "ansiedade": "preocupações",
        "sono": "sinais",
        "escola": "cobranças",
        "relacoes": "dificuldades",
        "sens": "pensamentos de não querer estar aqui ou de se machucar",
        "bem": "momentos positivos",
    }
    partes = []
    topicos = []
    for dominio in Q:
        valores, _ = _valores(respostas.get(dominio["k"]), len(dominio["q"]))
        if not valores:
            continue
        maior_frequencia = max(valores)
        if maior_frequencia:
            texto = f"{descricoes[dominio['k']]} em {OPTS[maior_frequencia].lower()}"
        else:
            texto = f"Não indiquei {descricoes[dominio['k']]}"
        partes.append(f"{dominio['t']}: {texto.lower()}")
        topicos.append({"key": dominio["k"], "text": texto})
    inicio = "Resumo da reflexão: "
    texto = inicio + ("; ".join(partes) if partes else "preferi não responder") + "."
    return {"text": texto, "topics": topicos}


# ------------------------------------------------------------- contexto
def limpar_ctx(ctx):
    """Só aceita temas conhecidos; nunca respostas ou números."""
    if not isinstance(ctx, dict):
        return None
    areas = [k for k in (ctx.get("areas") or []) if k in LB][:2]
    safety = bool(ctx.get("safety"))
    return {"areas": areas, "safety": safety} if (areas or safety) else None


def abertura(ch: int, role: str, ctx=None) -> str:
    texto = OPEN[ch][role]
    ctx = limpar_ctx(ctx)
    if role == "estudante" and ctx:
        texto += " Você passou pela reflexão e me trouxe só os temas, não as respostas, e isso já foi corajoso."
        if ctx["areas"]:
            texto += f" Se quiser, a gente pode começar por {LB[ctx['areas'][0]]}, mas você decide por onde."
        else:
            texto += " Você decide por onde começar."
    return texto


def fallback(ch: int, role: str, n: int) -> str:
    respostas = FB[ch][role]
    return respostas[n % len(respostas)]


_TEMAS_RESPOSTA = {
    "estudos": [
        "Parece que provas e cobranças estão ocupando bastante espaço. Qual parte da escola está mais difícil agora?",
        "Ih, quando prova e tarefa se acumulam, a cabeça vira uma lista sem fim. O que está mais urgente pra você?",
        "A pressão da escola pode fazer tudo parecer urgente. Qual seria um passo pequeno que está ao seu alcance hoje?",
    ],
    "relacoes": [
        "Poxa, quando uma amizade ou relação machuca, isso pode ficar na cabeça. O que você gostaria que a outra pessoa entendesse?",
        "Isso parece ter te afetado de verdade. Quer me contar o que aconteceu entre vocês?",
        "Parece que essa convivência mexeu com você. O que foi mais difícil nessa situação?",
    ],
    "familia": [
        "É difícil quando a pressão também vem de casa. O que você gostaria que sua família percebesse?",
        "Quando a cobrança vem de quem importa, pode pesar bastante. Tem alguém em casa com quem você consiga conversar?",
        "As expectativas da família podem ser complicadas. Qual parte está pesando mais pra você?",
    ],
    "ansiedade": [
        "Parece que sua cabeça não está conseguindo descansar. O que costuma passar pela sua mente quando isso aparece?",
        "Quando a preocupação fica em looping, cansa mesmo. Qual pensamento tem voltado mais?",
        "Esse estado de alerta pode desgastar bastante. Você percebe algo que costuma acontecer antes dele?",
    ],
    "sono": [
        "Quando o sono muda, o resto do dia também pode ficar mais pesado. Faz quanto tempo que você percebeu isso?",
        "Dormir mal bagunça a energia toda. Tem alguma coisa atrapalhando sua hora de descansar?",
        "O sono pode mudar em períodos difíceis, embora não explique tudo. O que mudou na sua rotina recentemente?",
    ],
    "tristeza": [
        "Sinto muito que você esteja passando por isso. Não precisa explicar tudo — o que está mais difícil hoje?",
        "Ficar pra baixo ou se sentir sozinho pode pesar bastante. Tem alguém com quem você se sente seguro pra conversar?",
        "Esse sentimento merece atenção, sem julgamento. Há algo que costuma trazer um pouco de acolhimento?",
    ],
}

_PADROES_TEMA = (
    ("familia", (r"\bfamilia\b", r"\bmae\b", r"\bpai\b", r"\bpais\b", r"\bresponsavel\b",
                 r"\bem casa\b")),
    ("relacoes", (r"\bamig\w*\b", r"\bamizade\b", r"\bcoleg\w*\b", r"\bnamor\w*\b",
                   r"\brelacionamento\b", r"\bbullying\b", r"\bexcluid\w*\b", r"\bbriga\b")),
    ("estudos", (r"\bprovas?\b", r"\bestud\w*\b", r"\bnotas?\b", r"\btarefas?\b",
                 r"\baulas?\b", r"\bprofessor\w*\b", r"\bvestibular\b", r"\bmaterias?\b")),
    ("ansiedade", (r"\bansios\w*\b", r"\bansiedade\b", r"\bpreocupad\w*\b", r"\bnervos\w*\b",
                   r"\bpressao\b", r"\bmedo\b", r"\bpanico\b")),
    ("sono", (r"\bsono\b", r"\bdormir\b", r"\bdormi\b", r"\binsomnia\b",
              r"\bcansad\w*\b", r"\bexaust\w*\b")),
    ("tristeza", (r"\btrist\w*\b", r"\bsozin\w*\b", r"\bsolidao\b", r"\bdesanimad\w*\b",
                  r"\bchatead\w*\b", r"\bvazio\b", r"\bvazia\b")),
)

_PADROES_PERGUNTA = (
    ("identidade", (r"\bquem e voce\b", r"\bqual seu nome\b", r"\bcomo voce se chama\b")),
    ("ajuda", (r"\bcomo posso (te )?(ajudar|apoiar)\b", r"\bo que posso fazer por voce\b",
               r"\bdo que voce precisa\b", r"\bo que voce precisa de mim\b",
               r"\bquer que eu (te )?ajude\b", r"\bvoce pode me ajudar\b",
               r"\bme ajuda\b")),
    ("conselho", (r"\bo que (eu )?devo fazer\b", r"\bo que (eu )?faco\b",
                  r"\bcomo (posso )?lidar\b",
                  r"\bo que voce sugere\b", r"\bme da um conselho\b", r"\bme de um conselho\b",
                  r"\bquer um conselho\b")),
    ("historia", (r"\bo que aconteceu\b", r"\bo que houve\b", r"\bme conta mais\b",
                  r"\bcomo foi\b")),
    ("sentimento", (r"\bcomo voce se sente\b", r"\bcomo voce (esta|ta) se sentindo\b",
                    r"\bo que voce esta sentindo\b")),
)

_RESPOSTAS_PERGUNTA = {
    "estudante": {
        "ajuda": [
            "Você pode começar me contando o que está acontecendo. Posso te ouvir e, se quiser, pensar em um próximo passo com você.",
            "Tô aqui pra te escutar sem sermão. Se preferir, a gente também pode organizar juntos o que fazer primeiro.",
            "Posso ouvir e ajudar a organizar possibilidades, mas a escolha é sua. Por onde seria útil começar?",
        ],
        "conselho": [
            "Não existe uma resposta única. Podemos olhar juntos para um passo pequeno e seguro; o que parece possível agora?",
            "Talvez ajude separar o que dá pra fazer hoje do que pode esperar. Quer pensar nisso comigo?",
            "Eu evitaria decidir tudo no impulso. O que você já tentou e que apoio tem por perto?",
        ],
        "historia": [
            "Ainda não sei tudo o que aconteceu com você, mas quero entender. Por onde você gostaria de começar?",
            "Pode me contar no seu ritmo. Qual parte dessa história está mais presente agora?",
            "Não quero presumir nada. O que aconteceu, do jeito que você se sentir à vontade para contar?",
        ],
        "sentimento": [
            "Como personagem, não tenho sentimentos próprios, mas posso te ouvir. O que você está sentindo agora?",
            "Eu não vivo essa situação como uma pessoa, mas posso ficar aqui com você. Como isso tem sido pra você?",
            "Posso te acompanhar na conversa, sem julgar. Qual sentimento está mais forte neste momento?",
        ],
    },
    "ouvinte": {
        "ajuda": [
            "Acho que me ajuda se você me ouvir sem tentar resolver tudo agora. Depois a gente pode pensar em opções.",
            "Talvez você possa me ouvir e perguntar do que preciso, sem pressa. Não precisa ter todas as respostas.",
            "Só de me escutar com atenção já ajuda. Se eu quiser conselho, eu posso pedir.",
        ],
        "conselho": [
            "Acho que agora eu precisava mais ser ouvido do que receber uma solução pronta.",
            "Ainda não sei o que fazer. Talvez você possa me ajudar a organizar as ideias, sem decidir por mim.",
            "Podemos pensar em opções, mas prefiro que você pergunte antes de dar um conselho.",
        ],
        "historia": [
            "É a pressão das provas. Quando penso em tudo que falta estudar, fico sem saber por onde começar.",
            "Tenho tentado dar conta das matérias e fico com medo de decepcionar minha família.",
            "A cobrança das provas foi se acumulando e eu comecei a travar. Não sei bem como pedir ajuda.",
        ],
        "sentimento": [
            "Tô preocupado com as provas e com medo de decepcionar quem acredita em mim.",
            "Me sinto meio perdido. Uma parte quer descansar, mas outra fica lembrando de tudo que falta.",
            "Acho que estou cansado e tentando esconder isso. Ainda não sei direito o que fazer.",
        ],
    },
}


def _tema_mensagem(texto):
    normalizado = norm(texto)
    for tema, padroes in _PADROES_TEMA:
        if any(re.search(padrao, normalizado) for padrao in padroes):
            return tema
    return None


def _intencao_pergunta(texto):
    normalizado = norm(texto)
    for intencao, padroes in _PADROES_PERGUNTA:
        if any(re.search(padrao, normalizado) for padrao in padroes):
            return intencao
    return None


def resposta_personagem(ch: int, role: str, n: int, texto: str) -> str:
    """Seleciona uma fala predefinida pelo tema ou pela pergunta mais recente."""
    texto = texto[:400] if isinstance(texto, str) else ""
    intencao = _intencao_pergunta(texto)
    if intencao == "identidade":
        nome = PERSONAS[ch]["n"]
        return (f"Sou {nome}, um personagem do Mente em Foco. Posso conversar com você, "
                "mas não substituo o apoio de uma pessoa de confiança ou de um profissional.")
    if intencao:
        respostas = _RESPOSTAS_PERGUNTA[role].get(intencao)
        if respostas:
            return respostas[ch]
    if role == "estudante":
        tema = _tema_mensagem(texto)
        if tema:
            return _TEMAS_RESPOSTA[tema][ch]
    return fallback(ch, role, n)
