# Mente em Foco (Flask)

MVP de apoio emocional anônimo entre colegas. A pessoa entra como estudante
(busca apoio) ou ouvinte (oferece apoio); o servidor pareia os papéis por ordem
de chegada. Akiles, André e Ytalo também podem ser escolhidos diretamente e
respondem usando um modelo local servido pelo Ollama.

## Rodar

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
ollama pull llama3.2
python app.py               # http://localhost:5000
```

O Ollama deve estar instalado e ativo no mesmo servidor. Por padrão, o app usa
`http://127.0.0.1:11434` e o modelo `llama3.2`. Para alterar, configure
`OLLAMA_URL` e `OLLAMA_MODEL` no ambiente do servidor. Use apenas um endpoint
Ollama local ou privado e confiável: as mensagens recentes da conversa são
enviadas a esse endpoint para gerar as respostas. Elas não são armazenadas pelo
app após o encerramento da sessão.

## Estrutura

| Arquivo | O que faz |
|---|---|
| `app.py` | Rotas Flask do chat, moderação, reflexão e personagens |
| `chat.py` | Fila FIFO, sessões temporárias, cifragem Fernet e limpeza de inatividade |
| `logic.py` | Moderação, detecção de risco (CVV 188), personagens, perguntas e pontuação |
| `local_ai.py` | Integração local com o Ollama para respostas dos personagens |
| `templates/`, `static/` | Interface (HTML, CSS, JS) e imagens dos personagens |
| `test_app.py` | Testes: `python -m unittest -v` |

As mensagens dos personagens passam por uma classificação local de assunto antes
da geração; as respostas também são verificadas usando o contexto recente. A
classificação permite referências e detalhes cotidianos ligados ao sofrimento
emocional, mas redireciona pedidos claramente independentes de saúde mental.
É uma barreira adicional, não uma garantia absoluta: o Ollama ainda pode
classificar algo incorretamente.

## Conversar com duas pessoas

1. Rode o servidor e abra `http://localhost:5000` em duas abas ou navegadores.
2. Em uma aba, entre como **Estudante**; na outra, como **Ouvinte**.
   Antes de entrar na fila, o ouvinte conclui quatro situações de treinamento;
   precisa acertar pelo menos três para receber o selo. O servidor calcula a
   pontuação e valida o selo, que expira após 30 minutos.
3. As abas são pareadas automaticamente. As mensagens são consultadas por
   polling; ofensas são bloqueadas no servidor e mensagens de risco exibem
   imediatamente o telefone 188 e o chat `cvv.org.br`.
4. Se não houver par após cerca de 20 segundos, escolha **Conversar com
   personagem** ou cancele a fila. Para iniciar diretamente com um personagem,
   use **Desabafar com personagem** ou **Praticar escuta com personagem** na
   tela inicial.
5. **Encerrar e apagar tudo** remove a sala, as mensagens, os usuários e a chave
   de cifragem. Fechar a aba também tenta encerrar a sessão por `sendBeacon`.

Treinamento: `GET /api/escuta/quiz` e `POST /api/escuta/avaliar`.
`POST /api/chat/entrar` exige o selo emitido pelo servidor para o papel de
ouvinte. O selo é temporário e guardado apenas na memória do processo.

Rotas do chat: `POST /api/chat/entrar`, `GET /api/chat/status`,
`POST /api/chat/enviar`, `GET /api/chat/mensagens`,
`POST /api/chat/encerrar`, `POST /api/chat/sair-da-fila`,
`POST /api/chat/avaliar` e `GET /api/chat/avaliacao`. O token é enviado no
corpo JSON ou no cabeçalho `X-Token`, nunca na URL. As respostas usam
`Cache-Control: no-store`.

## Privacidade

Não pedimos nem guardamos nome, e-mail, matrícula, IP ou user-agent. O ID
temporário e o token são gerados pelo servidor; o ID é apresentado com oito
caracteres. Tokens e mensagens ficam apenas na memória do processo/aba, não em
cookies, arquivos ou `localStorage`. Mensagens são cifradas com uma chave
Fernet mantida somente em memória por sala. O logger de acesso do Werkzeug e do
Gunicorn é desativado; não habilite logs de acesso que registrem IPs.

O estado é volátil: reiniciar o processo encerra todas as conversas. Como a
fila e as salas são locais ao processo, execute com **um único worker**:

```bash
gunicorn -w 1 --threads 8 app:app
```

Uma rotina remove sessões inativas após 15 minutos. Avaliações guardam somente
soma e quantidade agregadas, sem token, ID, sala ou texto. As respostas da
reflexão são pontuadas no servidor, mas os números nunca voltam para a tela;
só os *temas* (e só se a pessoa marcar a caixa) podem ser levados para a
conversa.

## O que continua no navegador

Voz (síntese e microfone) usa a Web Speech API, que só existe no navegador. Funciona melhor no Chrome/Edge.

## Produção

Use HTTPS em produção; o microfone exige HTTPS fora do localhost. Não escale
para múltiplos workers sem substituir o estado em memória por um mecanismo
compartilhado compatível com a política de privacidade.
