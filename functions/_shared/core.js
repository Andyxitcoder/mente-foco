export const MAX_MSG = 400;
export const TEMPO_FILA = 20;
export const TEMPO_INATIVO = 15 * 60;
export const VALIDADE_SELO = 30 * 60;

export const PERSONAS = [
  { n: "Akiles", img: "akiles.jpg", c: "#B3C0FF", p: 1, r: 1,
    breath_in: "akilesinspirando.jpeg", breath_out: "akilesexpirando.jpeg",
    t: "o amigo que todo mundo queria ter" },
  { n: "André", img: "andre.jpg", c: "#AEEBD0", p: 0.8, r: 1.08,
    breath_in: "andreinspirando.jpeg", breath_out: "andreexpirando.jpeg",
    t: "faz rir e fica do seu lado" },
  { n: "Ytalo", img: "ytalo.jpg", c: "#FFD485", p: 0.95, r: 0.85,
    breath_in: "ytaloinspirando.jpeg", breath_out: "ytaloexpirando.jpeg",
    t: "filosofa e analisa, com calma" },
];

export const BREATH = [
  { i: "Vamos respirar juntos. Fica do jeito que estiver, sem forçar. Se sentir tontura, volte ao seu ritmo normal.",
    c: "Muito bem. Repara como o corpo respondeu. Quando quiser, a gente volta." },
  { i: "Calma, tô aqui. Vamos respirar juntos, sem pressa e sem forçar. Se ficar tonto, é só voltar ao normal.",
    c: "Mandou bem. Sente como o corpo desacelerou. Quando quiser, a gente volta." },
  { i: "Vamos respirar juntos, com serenidade e sem esforço. Se notar tontura, retome o ritmo natural.",
    c: "Muito bem. Observe como o corpo se acalmou. Retornamos quando quiser." },
];

export const RISKMSG = "Sinto muito que esteja tão difícil. Você não está sozinho. Ligue agora para o 188, o CVV, gratuito e 24 horas, ou converse por chat em cvv.org.br. Se puder, fale também com um adulto de confiança.";
export const OFFTOPICMSG = "Posso conversar apenas sobre saúde mental e bem-estar emocional. Se quiser, me conte como você está se sentindo.";

const ABUSE = /(^|[^a-z])(idiota|imbecil|retardad[oa]|babaca|otari[oa]|fdp|filh[oa] da puta|filh[oa] da mae|desgracad[oa]|merda|porra|caralho|vagabund[oa]|cretin[oa]|troux[ao]|arrombado|corno|burro|anta|jumento|bosta|lixo|puta|puto|cuz[aã]o|inutil|fracassad[oa]|ridicul[oa]|patetic[oa]|nojent[oa]|escrot[oa]|canalha|piranha|safad[oa]|viado|bicha|boiol[ao]|traveco|sapat[aã]o|mongol|aleijad[oa]|debil mental|preto imundo|negro imundo|preto de merda|negro de merda|macaco imundo|macaco nojento|crioulo|gay de merda|lesbica de merda|volta pro armario|volta pro seu pais|volta para o seu pais|estrangeiro imundo|estrangeiro de merda|imigrante nojento|gringo de merda|vai se f[ou]+der|vai se lascar|vai tomar no (seu )?cu|vai pra merda|vai a merda|vai pro inferno|vai para o inferno|vai pro caralho|vai pra puta que pariu|vai a puta que pariu|puta que pariu|vtnc|vsf|pqp|cala a boca|odeio voce|voce e um lixo|nao presta|nao serve pra nada|nao serve para nada|ninguem gosta de voce|ninguem te suporta|ninguem te quer|ninguem liga pra voce|some daqui|quem te aguenta)(?![a-z])/;
const SELF = /(me sinto|eu sou|sou|me acho)\s+(um|uma)?\s*$/;
const RISK = /(quero morrer|(?:vou|quero|penso em|pensando em) me matar|nao quero mais viver|nao aguento mais viver|tirar (a )?minha vida|acabar com (tudo|minha vida)|me machucar|me cortar|automutila|quero sumir|sumir pra sempre|nao quero existir|nao quero mais existir|pensando em suicid\w*|ideacao suicid\w*|melhor sem mim|nao tenho motivo pra viver|overdose|estou em perigo|nao estou segur[oa]|preciso de ajuda urgente)/;

function normalizar(texto) {
  return texto.toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "");
}

function ofensivo(texto) {
  for (const match of texto.matchAll(new RegExp(ABUSE.source, "g"))) {
    const antes = texto.slice(Math.max(0, match.index - 25), match.index + match[1].length);
    if (!SELF.test(antes)) return true;
  }
  return false;
}

export function moderar(texto) {
  let normalized = normalizar(texto).replace(/[103457@$]/g, c => ({
    "1": "i", "0": "o", "3": "e", "4": "a", "5": "s", "7": "t",
    "@": "a", "$": "s",
  })[c]);
  normalized = normalized.replace(/(?<=[a-z])[^a-z\s]+(?=[a-z])/g, "");
  const compact = normalized.replace(/([a-z])\1+/g, "$1");
  return {
    blocked: ofensivo(normalized) || ofensivo(compact),
    risk: RISK.test(normalized) || RISK.test(compact),
  };
}

const OPEN = [
  { estudante: "E aí, eu sou o Akiles! Aqui ninguém sabe quem você é, então fica à vontade. Pode falar o que quiser, tô com você.",
    ouvinte: "Oi... posso desabafar? Estou com muita pressão por causa das provas." },
  { estudante: "E aí, eu sou o André, o zueiro da sala kkkk. Aqui ninguém te conhece, então pode soltar tudo, até o que não faz sentido.",
    ouvinte: "E aí... posso desabafar? As provas tão me engolindo e nem piada eu consigo fazer." },
  { estudante: "Saudações. Sou o Ytalo. Aqui, o anonimato é uma forma de liberdade: dê voz àquilo que o inquieta.",
    ouvinte: "Saudações. Poderia desabafar? A pressão avaliativa tem corroído minha serenidade." },
];

const OPENS = [
  ["Mano, que bom que você veio falar comigo. Pode contar tudo, tô ouvindo de verdade. O que rolou?",
    "Nossa, eu entendo demais. Ninguém merece carregar isso sozinho. Quer me contar mais?",
    "Eu tô contigo nessa, sério. Como você tá se sentindo agora, de verdade?"],
  ["kkkk calma, minha cabeça também vira aba de navegador aberta demais. Mas conta, o que rolou?",
    "kkkk pode falar, eu não bato ponto nem cobro nada. Tô contigo. O que aconteceu?",
    "Hm, essa parte parece mais séria. Tô aqui, me conta mais."],
  ["Percebo uma ambivalência entre o que você sente e o que se espera de você. Que ressonância isso tem na sua vivência?",
    "Toda angústia revela algo sobre aquilo que valorizamos. O que esse sofrimento parece querer dizer?",
    "Sua introspecção é um gesto de lucidez. Em que momento essa inquietação se tornou mais densa?"],
];

const _FQ = "Pense nas últimas duas semanas. Com que frequência isso aconteceu?";
export const OPTS = ["Nunca", "Alguns dias", "Muitos dias", "Quase todo dia"];
export const SKIP = "Prefiro não responder";
export const QUESTIONS = [
  { k: "humor", t: "Seu ânimo", c: "#BFC8FF", w: 0.25, i: _FQ, q: [
    "Coisas que você costuma curtir ficaram com menos graça.",
    "Você se sentiu mais para baixo ou desanimado do que de costume.",
    "Sua energia ficou mais baixa do que o normal.",
    "Foi difícil manter a atenção nos estudos.",
    "Você foi muito duro consigo mesmo, mais do que seria com um amigo."] },
  { k: "ansiedade", t: "A mente acelerada", c: "#B8EBD3", w: 0.2, i: _FQ, q: [
    "Você se sentiu mais tenso ou agitado do que o normal.",
    "As preocupações foram difíceis de desligar.",
    "Muitas preocupações vieram ao mesmo tempo.",
    "Foi difícil relaxar, mesmo nos momentos de folga."] },
  { k: "sono", t: "Sono e corpo", c: "#FFD98A", w: 0.1, i: _FQ, q: [
    "O sono ficou diferente do seu normal (dormiu pouco ou demais).",
    "Sua vontade de comer mudou bastante.",
    "Seu corpo reclamou (dor de cabeça, de barriga ou aperto no peito) sem causa clara."] },
  { k: "escola", t: "Escola e cobranças", c: "#BFC8FF", w: 0.15, i: _FQ, q: [
    "Provas e tarefas pareceram mais do que dava para encarar.",
    "Você sentiu o peso da expectativa de familiares ou professores.",
    "As cobranças foram se acumulando."] },
  { k: "relacoes", t: "Convivência", c: "#B8EBD3", w: 0.15, i: _FQ, q: [
    "Você se sentiu sozinho, mesmo estando perto de outras pessoas.",
    "Você viveu situações em que foi deixado de lado ou virou piada de um jeito que machucou."] },
  { k: "sens", t: "Momentos mais pesados", c: "#FFD98A", w: 0, sens: true,
    i: "Estas duas perguntas são feitas a todo mundo, porque muita gente passa por isso em silêncio e falar ajuda. Sentir isso não é fraqueza. Você pode pular. Se precisar de alguém agora: 188 (CVV, 24 h).",
    q: ["Passou pela sua cabeça o desejo de não estar mais aqui.",
      "Passou pela sua cabeça a ideia de se machucar de propósito."] },
  { k: "bem", t: "O que te sustenta", c: "#FFD98A", w: 0.15, pos: true,
    i: "Agora, coisas boas. Aqui, quanto mais vezes, melhor.", q: [
      "Você se sentiu alegre ou de bom humor.",
      "Você se sentiu calmo e tranquilo.",
      "Você acordou se sentindo descansado.",
      "Alguma coisa do seu dia despertou seu interesse.",
      "Você teve alguém de confiança para conversar."] },
];

const LB = {
  humor: "o seu ânimo", ansiedade: "a mente acelerada", sono: "o sono e o corpo",
  escola: "a pressão da escola", relacoes: "a convivência com as pessoas",
  bem: "a falta de leveza e descanso",
};
const FORCA = {
  humor: "o ânimo", ansiedade: "a calma", sono: "o corpo",
  escola: "a rotina escolar", relacoes: "as relações", bem: "a leveza",
};
const SUG = {
  humor: { h: "Cuidar do seu ânimo",
    p: "Quando o ânimo cai, tudo pesa mais, e isso não é falta de força de vontade. É um sinal de que você precisa de mais cuidado, não de mais cobrança. Passos pequenos costumam funcionar melhor que grandes mudanças.",
    a: ["Escolha uma coisa pequena e agradável por dia (uma música, uma caminhada de 10 minutos, um lanche de que gosta) e trate como compromisso.", "Pegue um pouco de luz natural e se mova do jeito que for possível.", "Conte a alguém de confiança que anda mais desanimado. Falar costuma aliviar mais do que parece."] },
  ansiedade: { h: "Desacelerar a mente",
    p: "A mente acelerada é o corpo em modo de alerta. A boa notícia é que o corpo também aprende a desacelerar, e isso se treina aos poucos.",
    a: ["Use o botão “Respirar agora”: a saída do ar mais longa ajuda o corpo a sair do alerta. Vale antes de estudar ou de dormir.", "Anote as preocupações num papel e marque quais dá para resolver hoje. O resto pode esperar.", "Reserve 10 minutos para “se preocupar” e, fora dele, volte a atenção ao que está na sua frente."] },
  sono: { h: "Dar uma chance ao seu corpo",
    p: "Sono, apetite e sensações no corpo costumam acompanhar o que sentimos. Cuidar da rotina do corpo também ajuda a cabeça.",
    a: ["Tente dormir e acordar em horários parecidos e deixe o celular longe da cama por 30 minutos antes de dormir.", "Faça pausas para beber água e comer em horários regulares, mesmo nos dias corridos.", "Se a dor ou o aperto continuarem, conte a um adulto e procure a UBS para olhar o corpo com carinho."] },
  escola: { h: "Aliviar o peso das cobranças",
    p: "Quando tudo parece urgente, a cabeça trava. Dividir o que precisa ser feito devolve a sensação de controle, e pedir ajuda faz parte de estudar bem.",
    a: ["Liste tudo o que há para fazer, escolha as três coisas mais importantes da semana e comece pela menor.", "Estude em blocos de 25 minutos com 5 de pausa, e pare de verdade nas pausas.", "Converse com um professor ou com a coordenação sobre prazos. Muita gente só precisa de um combinado para respirar."] },
  relacoes: { h: "Fortalecer os laços",
    p: "Sentir-se sozinho ou deixado de lado dói de verdade. Você merece ser tratado com respeito e ter pessoas por perto, e uma boa conexão já faz diferença.",
    a: ["Escolha uma pessoa e mande uma mensagem simples, como “e aí, tá a fim de conversar?”.", "Procure uma atividade, esporte ou grupo em que você se sinta parte, mesmo que pequeno.", "Se alguém te machuca com exclusão ou zoação pesada, conte a um adulto de confiança ou à coordenação. Você não precisa aguentar isso sozinho."] },
  bem: { h: "Reabastecer o que te sustenta",
    p: "Parece que anda faltando leveza e descanso. Alegria e calma também se cultivam, em doses pequenas e regulares.",
    a: ["Reserve um momento por dia só seu e sem cobrança (jogar, desenhar, ouvir música, conversar).", "Proteja suas horas de descanso como protegeria um compromisso importante.", "Pense em uma pessoa ou lugar em que você se sente bem e vá lá nesta semana."] },
};
const HP = [
  "Seus sinais parecem leves agora. Continue cuidando do que te faz bem e volte aqui se algo mudar.",
  "Se esse desgaste durar mais de duas semanas, vale conversar com alguém de confiança ou com o(a) orientador(a) da escola.",
  "Vale muito conversar com um(a) psicólogo(a) ou com a UBS do seu bairro. O SUS oferece atendimento gratuito, e buscar apoio é um gesto de cuidado.",
  "Seria importante falar com um profissional e com um adulto de confiança ainda esta semana: UBS, CAPS da sua cidade ou psicólogo(a). O CVV (188) atende 24 horas, por telefone ou chat.",
];

export const SCENARIOS = [
  { question: "Um colega diz que tirou nota baixa e está se sentindo um fracasso. Qual resposta acolhe?",
    options: ["Isso acontece com todo mundo, esquece.", "Você devia estudar mais para a próxima.", "Poxa, parece que essa nota te deixou chateado. Quer me contar como está se sentindo?", "Pelo menos não foi a pior nota da turma."],
    answer: 2, feedback: "Reconheça o sentimento e convide a pessoa a falar, sem minimizar nem correr para dar conselho." },
  { question: "Uma colega conta que está sobrecarregada com as tarefas. O que demonstra escuta ativa?",
    options: ["Mudar de assunto para ela se distrair.", "Ouvir com atenção e perguntar qual parte está pesando mais para ela.", "Dizer que todo mundo está ocupado e ela precisa se acostumar.", "Contar uma história sua mais difícil para mostrar que entende."],
    answer: 1, feedback: "Perguntas abertas e atenção ao que a pessoa relata ajudam a conversa a seguir no ritmo dela." },
  { question: "Um colega pergunta o que deveria fazer sobre um problema. Qual é um bom primeiro passo?",
    options: ["Perguntar se ele quer apenas ser ouvido ou se gostaria de pensar em opções junto com você.", "Dizer exatamente o que você faria no lugar dele.", "Listar soluções antes de entender melhor a situação.", "Garantir que tudo vai dar certo se ele seguir seu conselho."],
    answer: 0, feedback: "Peça permissão antes de pensar em soluções; ouvir não significa ter que resolver o problema." },
  { question: "Uma colega diz que pensa em se machucar e pede que você prometa guardar segredo. Como responder?",
    options: ["Prometer segredo para ela continuar confiando em você.", "Dizer que ela está exagerando e tentar mudar de assunto.", "Prometer que você resolverá tudo sem envolver mais ninguém.", "Agradecer por ela contar, explicar que não pode guardar isso em segredo e buscar com ela um adulto de confiança ou ajuda profissional."],
    answer: 3, feedback: "Quando há risco, não prometa segredo: fique junto e procure um adulto confiável ou apoio profissional. Em perigo imediato, acione a emergência." },
];

export function publicConfig() {
  return {
    personas: PERSONAS.map(({ n, img, breath_in, breath_out, c, t, p, r }) => ({
      n, img: `/static/img/${img}`, breath_in: `/static/img/${breath_in}`,
      breath_out: `/static/img/${breath_out}`, c, t, p, r,
    })),
    breath: BREATH,
    reflexao: {
      opts: OPTS, skip: SKIP,
      q: QUESTIONS.map(({ k, t, c, i, q, sens }) => ({
        k, t, c, i, q, ...(sens ? { sens: true } : {}),
      })),
    },
  };
}

export function abertura(ch, role, ctx) {
  let text = OPEN[ch][role];
  if (!ctx || typeof ctx !== "object") return text;
  const areas = Array.isArray(ctx.areas) ? ctx.areas.filter(area => area in LB).slice(0, 2) : [];
  if (role === "estudante" && (areas.length || Boolean(ctx.safety))) {
    text += " Você passou pela reflexão e me trouxe só os temas, não as respostas, e isso já foi corajoso.";
    text += areas.length
      ? ` Se quiser, a gente pode começar por ${LB[areas[0]]}, mas você decide por onde.`
      : " Você decide por onde começar.";
  }
  return text;
}

export function reflexao(respostas) {
  respostas = respostas && typeof respostas === "object" && !Array.isArray(respostas) ? respostas : {};
  let safety = false, skip = false, index = 0, weight = 0;
  const levels = {};
  for (const domain of QUESTIONS) {
    const raw = Array.isArray(respostas[domain.k]) ? respostas[domain.k].slice(0, domain.q.length) : [];
    const values = raw.filter(value => ["0", "1", "2", "3"].includes(String(value))).map(Number);
    const skipped = raw.includes("x");
    if (domain.sens) {
      safety ||= values.some(value => value > 0);
      skip ||= skipped;
      continue;
    }
    if (!values.length) continue;
    let value = values.reduce((sum, item) => sum + item, 0) / (3 * values.length);
    if (domain.pos) value = 1 - value;
    levels[domain.k] = value;
    index += value * domain.w;
    weight += domain.w;
  }
  const normalized = weight ? index / weight : 0;
  let level = normalized < 0.25 ? 0 : normalized < 0.4 ? 1 : normalized < 0.55 ? 2 : 3;
  const humor = levels.humor || 0, anxiety = levels.ansiedade || 0;
  level = Math.max(level, (humor >= 0.6 || anxiety >= 0.7) ? 3 : (humor >= 0.4 || anxiety >= 0.5) ? 2 : 0);
  if (safety) level = 3;
  const areas = Object.entries(levels).sort((a, b) => b[1] - a[1]).filter(([, value]) => value >= 0.4).slice(0, 2).map(([key]) => key);
  const strong = Object.entries(levels).filter(([, value]) => value < 0.2).map(([key]) => key);
  const names = areas.map(area => LB[area]).join(" e ");
  const lead = areas.length
    ? `Nestas duas semanas, o que apareceu com mais força foi ${names}. Isso não é um rótulo: é um mapa de onde um cuidado extra pode ajudar agora. Aqui vão sugestões pensadas para isso.`
    : "Pelo que você contou, nada pesou demais nestas duas semanas. Mesmo assim, aqui vão ideias para manter o equilíbrio e cuidar de você.";
  const suggestions = (areas.length ? areas : ["bem"]).map(key => ({
    ...SUG[key], c: QUESTIONS.find(domain => domain.k === key).c,
  }));
  const strength = strong.length
    ? `O que parece mais firme em você agora: ${strong.map(key => FORCA[key]).join(", ")}. Isso é um recurso seu.`
    : "";
  return {
    safety, skip, lead, sugestoes: suggestions, forca: strength, hp: HP[level],
    ctx: { areas, l: level, safety },
  };
}

export function avaliarEscuta(answers) {
  if (!Array.isArray(answers) || answers.length !== SCENARIOS.length ||
    answers.some((answer, index) => !Number.isInteger(answer) || answer < 0 || answer >= SCENARIOS[index].options.length)) {
    return null;
  }
  const feedback = SCENARIOS.map((scenario, index) => ({
    correct: answers[index] === scenario.answer,
    text: scenario.feedback,
  }));
  const score = feedback.filter(item => item.correct).length;
  return {
    score, total: SCENARIOS.length, required: 3, passed: score >= 3, feedback,
  };
}
