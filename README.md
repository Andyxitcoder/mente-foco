# Mente em Foco (Flask)

Rede anônima de apoio emocional entre colegas. As conversas usam mensagens automáticas predefinidas; não há integração com serviços de IA.

## Rodar

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py               # http://localhost:5000
```

## Estrutura

| Arquivo | O que faz |
|---|---|
| `app.py` | Rotas Flask (`/api/moderar`, `/api/responder`, `/api/reflexao`, `/api/abertura`, `/api/config`) |
| `logic.py` | Moderação, detecção de risco (CVV 188), personagens, mensagens automáticas, perguntas e pontuação |
| `templates/`, `static/` | Interface (HTML, CSS, JS) e imagens dos personagens |
| `test_app.py` | Testes: `python -m unittest -v` |

## Privacidade

O servidor é stateless: não grava conversas, respostas nem IDs. A conversa existe só na memória da aba.
As respostas da reflexão são pontuadas no servidor, mas os números nunca voltam para a tela; só os *temas* (e só se a pessoa marcar a caixa) podem ser levados para a conversa.

## O que continua no navegador

Voz (síntese e microfone) usa a Web Speech API, que só existe no navegador. Funciona melhor no Chrome/Edge.

## Produção

Use um servidor WSGI (`pip install gunicorn && gunicorn app:app`) atrás de HTTPS; o microfone exige HTTPS fora do localhost.
