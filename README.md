# Mente em Foco (Flask)

MVP de apoio emocional anônimo entre colegas. A pessoa entra como estudante
(busca apoio) ou ouvinte (oferece apoio); o servidor pareia os papéis por ordem
de chegada. Akiles, André e Ytalo também podem ser escolhidos diretamente:
eles usam respostas predefinidas diferentes por personagem e papel, que avançam
conforme a conversa. No chat com personagem, regras locais também identificam
temas e perguntas comuns para escolher uma fala mais relacionada à mensagem.

## Rodar

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py               # http://localhost:5000
```

## Estrutura

| Arquivo | O que faz |
|---|---|
| `app.py` | Rotas Flask do chat, moderação, reflexão e personagens |
| `chat.py` | Fila FIFO, sessões temporárias, cifragem Fernet e limpeza de inatividade |
| `logic.py` | Moderação, detecção de risco (CVV 188), personagens, mensagens automáticas, perguntas e pontuação |
| `templates/`, `static/` | Interface (HTML, CSS, JS) e imagens dos personagens |
| `test_app.py` | Testes: `python -m unittest -v` |

## Conversar com duas pessoas

1. Rode o servidor e abra `http://localhost:5000` em duas abas ou navegadores.
2. Em uma aba, entre como **Estudante**; na outra, como **Ouvinte**.
   Para entrar como ouvinte, conclua o treinamento rápido de escuta: são quatro
   situações e é preciso acertar pelo menos três. O selo emitido pelo servidor
   é temporário e obrigatório para entrar na fila.
3. As abas são pareadas automaticamente. As mensagens são consultadas por
   polling; ofensas e incentivo ao suicídio ou à autoagressão são bloqueados
   no servidor. Relatos de sofrimento não são bloqueados: exibem imediatamente
   o telefone 188 e o chat `cvv.org.br`.
4. Se não houver par após cerca de 20 segundos, escolha **Conversar com
   personagem** ou cancele a fila. Para iniciar diretamente com um personagem,
   use **Desabafar com personagem** ou **Praticar escuta com personagem** na
   tela inicial.
5. **Encerrar e apagar tudo** remove a sala, as mensagens, os usuários e a chave
   de cifragem. Fechar a aba também tenta encerrar a sessão por `sendBeacon`.

Rotas do chat: `POST /api/chat/entrar`, `GET /api/chat/status`,
`POST /api/chat/enviar`, `GET /api/chat/mensagens`,
`POST /api/chat/encerrar`, `POST /api/chat/sair-da-fila`,
`POST /api/chat/avaliar`, `POST /api/chat/feedback` e
`GET /api/chat/avaliacao`. O token é enviado no corpo JSON ou no cabeçalho
`X-Token`, nunca na URL. As respostas usam `Cache-Control: no-store`.

O treinamento usa `GET /api/escuta/quiz` para carregar as situações e
`POST /api/escuta/avaliar` para validar as respostas e emitir o selo. O servidor
não envia o gabarito junto com as perguntas. A orientação deixa claro que a
pessoa ouvinte é colega, não profissional de saúde, e que deve buscar ajuda de
um adulto de confiança ou de um serviço profissional em situações de risco.

## Privacidade

Não pedimos nome, e-mail ou matrícula, nem guardamos IP ou user-agent. O ID
temporário e o token são gerados pelo servidor; o ID é apresentado com oito
caracteres. Tokens e mensagens ficam apenas na memória do processo/aba, não em
cookies, arquivos ou `localStorage`. Mensagens são cifradas com uma chave
Fernet mantida somente em memória por sala. O logger de acesso do Werkzeug e do
Gunicorn é desativado; não habilite logs de acesso que registrem IPs.

As notas e os comentários da avaliação são gravados na tabela `public.avaliacoes`
do Supabase, sem nome, ID de conversa, token, IP ou user-agent. Como o texto é
livre, a pessoa é orientada a não incluir dados pessoais. A rota de resumo das
avaliações ainda mantém soma e quantidade apenas em memória.

## Configuração do Supabase

1. Execute [`supabase/schema.sql`](./supabase/schema.sql) no SQL Editor do seu projeto.
2. Configure `SUPABASE_URL` com a URL do projeto e `SUPABASE_SECRET_KEY`
   com a chave **Secret** (`sb_secret_...`) no ambiente do servidor. Nunca use essa
   chave no navegador nem a envie ao Git.

Para desenvolvimento local, adicione as duas variáveis ao `.env` na raiz do
projeto; o servidor carrega esse arquivo ao iniciar. O `.env` já está ignorado
pelo Git. O `SUPABASE_SECRET_KEY` novo deve ser enviado somente no cabeçalho
`apikey`; o backend não o envia como token Bearer.

Ao selecionar as estrelas, o servidor cria o registro e retorna um UUID aleatório;
ao enviar o comentário, ele atualiza esse mesmo registro. O acesso ao Supabase
é feito somente pelo backend. A tabela não concede acesso às roles `anon` ou
`authenticated`; a chave `Secret` fica apenas no servidor.

Como a fila e as salas são locais ao processo, execute com **um único worker**:

```bash
gunicorn -w 1 --threads 8 app:app
```

Uma rotina remove sessões inativas após 15 minutos. As respostas da reflexão
são pontuadas no servidor, mas os números nunca voltam para a tela;
só os *temas* (e só se a pessoa marcar a caixa) podem ser levados para a
conversa.

## O que continua no navegador

Voz (síntese e microfone) usa a Web Speech API, que só existe no navegador. Funciona melhor no Chrome/Edge.

## Produção

Use HTTPS em produção; o microfone exige HTTPS fora do localhost. Não escale
para múltiplos workers sem substituir o estado em memória por um mecanismo
compartilhado compatível com a política de privacidade.
