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
    r"ninguem liga pra voce|some daqui|quem te aguenta)(?![a-z])"
)
SELF = re.compile(r"(me sinto|eu sou|sou|me acho)\s+(um|uma)?\s*$")
RISK = re.compile(
    r"(quero morrer|(?:vou|quero|penso em|pensando em) me matar|"
    r"nao quero mais viver|nao aguento mais viver|"
    r"tirar (a )?minha vida|acabar com (tudo|minha vida)|me machucar|me cortar|"
    r"automutila|quero sumir|sumir pra sempre|nao quero existir|nao quero mais existir|"
    r"pensando em suicid\w*|ideacao suicid\w*|melhor sem mim|nao tenho motivo pra viver|"
    r"overdose|estou em perigo|nao estou segur[oa]|preciso de ajuda urgente)"
)
RISKMSG = (
    "Sinto muito que esteja tão difícil. Você não está sozinho. Ligue agora para "
    "o 188, o CVV, gratuito e 24 horas, ou converse por chat em cvv.org.br. "
    "Se puder, fale também com um adulto de confiança."
)
OFFTOPICMSG = (
    "Posso conversar apenas sobre saúde mental e bem-estar emocional. "
    "Se quiser, me conte como você está se sentindo."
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
    {"estudante": ["Mano, que bom que você veio falar comigo. Pode contar tudo, tô ouvindo de verdade. O que rolou?",
                   "Nossa, eu entendo demais. Ninguém merece carregar isso sozinho. Quer me contar mais?",
                   "Eu tô contigo nessa, sério. Como você tá se sentindo agora, de verdade?"],
     "ouvinte": ["É que parece que nunca é suficiente, sabe? Por mais que eu estude.",
                 "Rio de nervoso, mas é sério: eu travo na prova. Você já passou por isso?",
                 "Ajudou falar. Você acha que eu devia contar pra alguém?"]},
    {"estudante": ["kkkk calma, minha cabeça também vira aba de navegador aberta demais. Mas conta, o que rolou?",
                   "kkkk pode falar, eu não bato ponto nem cobro nada. Tô contigo. O que aconteceu?",
                   "Hm, essa parte parece mais séria. Tô aqui, me conta mais."],
     "ouvinte": ["Tentei estudar três matérias ao mesmo tempo e só consegui estudar o teto. Tô perdido.",
                 "Rir ajuda, mas hoje não tá dando. Tenho medo de decepcionar todo mundo.",
                 "Valeu por ouvir sem sermão. Isso já ajudou."]},
    {"estudante": ["Percebo uma ambivalência entre o que você sente e o que se espera de você. Que ressonância isso tem na sua vivência?",
                   "Toda angústia revela algo sobre aquilo que valorizamos. O que esse sofrimento parece querer dizer?",
                   "Sua introspecção é um gesto de lucidez. Em que momento essa inquietação se tornou mais densa?"],
     "ouvinte": ["Sinto uma exaustão que ultrapassa o corpo, quase existencial.",
                 "Há uma sensação difusa de invisibilidade, como se minha subjetividade não encontrasse eco.",
                 "Agradeço a escuta. A palavra dita já alivia o peso do silêncio."]},
]

OPEN = [
    {"estudante": "E aí, eu sou o Akiles! Aqui ninguém sabe quem você é, então fica à vontade. Pode falar o que quiser, tô com você.",
     "ouvinte": "Oi... posso desabafar? Estou com muita pressão por causa das provas."},
    {"estudante": "E aí, eu sou o André, o zueiro da sala kkkk. Aqui ninguém te conhece, então pode soltar tudo, até o que não faz sentido.",
     "ouvinte": "E aí... posso desabafar? As provas tão me engolindo e nem piada eu consigo fazer."},
    {"estudante": "Saudações. Sou o Ytalo. Aqui, o anonimato é uma forma de liberdade: dê voz àquilo que o inquieta.",
     "ouvinte": "Saudações. Poderia desabafar? A pressão avaliativa tem corroído minha serenidade."},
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
           "silêncio e falar ajuda. Sentir isso não é fraqueza. Você pode pular. Se precisar de "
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
        "forca": forca, "hp": HP[R["l"]],
        "ctx": {"areas": R["areas"], "l": R["l"], "safety": R["safety"]},
    }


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
    return FB[ch][role][n % 3]
