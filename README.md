# Mente em Foco

Aplicação de apoio emocional anônimo entre colegas. A versão de produção roda
no Cloudflare Pages com Pages Functions e D1: inclui chat humano, treino e selo
de ouvinte, reflexão, respiração e personagens com IA.

## Publicar gratuitamente no Cloudflare

### 1. Criar e configurar o banco D1

No terminal com Wrangler instalado e autenticado na sua conta Cloudflare, crie
um banco para produção e outro para previews:

```bash
npx wrangler d1 create mente-em-foco
npx wrangler d1 create mente-em-foco-preview
```

Copie os IDs retornados. Configure o ID de produção em `wrangler.toml` e
`wrangler.cleanup.toml`, e o ID de preview em `wrangler.toml`. Aplique o esquema
em ambos:

```bash
npx wrangler d1 execute mente-em-foco --remote --file=migrations/0001_init.sql
npx wrangler d1 execute mente-em-foco-preview --remote --file=migrations/0001_init.sql
```

O D1 guarda IDs e tokens temporários, selos com validade, avaliações agregadas
e mensagens cifradas. O conteúdo e a chave de cada sala são apagados ao encerrar
a conversa; um Worker agendado remove salas inativas a cada cinco minutos.
Mensagens não são mantidas como histórico depois da limpeza.

### 2. Configurar segredos

Crie uma chave no OpenRouter e adicione os dois segredos no projeto Pages pelo
Cloudflare Dashboard (**Workers & Pages → seu projeto → Settings → Variables and
Secrets**) ou pelo Wrangler:

```bash
npx wrangler pages secret put OPENROUTER_API_KEY --project-name=mente-em-foco
npx wrangler pages secret put CHAT_ENCRYPTION_KEY --project-name=mente-em-foco
```

Para `CHAT_ENCRYPTION_KEY`, use uma senha aleatória de pelo menos 32 caracteres
e guarde-a em local seguro. Não a coloque no repositório, no HTML nem em
variáveis `VITE_`/`NEXT_PUBLIC_`. Se essa chave for trocada, salas existentes
não poderão ser descriptografadas e serão removidas pela rotina de limpeza.

A IA usa o roteador `openrouter/free`, sem fallback pago, e solicita apenas
provedores com política de retenção zero. Conversas com personagens são
enviadas ao OpenRouter e ao provedor gratuito selecionado para gerar/classificar
respostas. A rota pode ficar indisponível, ser alterada ou atingir limites; o
backend falha fechado nessas situações. Não envie dados que identifiquem uma
pessoa. As mensagens do chat entre colegas não são enviadas à IA.

Se a IA mostrar erro, confirme que `OPENROUTER_API_KEY` foi adicionado como
**Secret** nas variáveis do ambiente Cloudflare Pages que está usando
(Production ou Preview), e depois faça um novo deploy. O nome da variável é
exatamente esse; não coloque a chave no HTML ou no JavaScript. Erro 401/403
indica chave inválida/sem permissão, 429 indica limite gratuito, e 400 pode
indicar que não há rota gratuita disponível com os filtros de retenção exigidos.
Nesse último caso a IA permanece desativada em vez de usar uma rota paga ou
remover os filtros de privacidade.

### 3. Deploy do Pages e da limpeza agendada

No Cloudflare, crie um projeto Pages conectado ao repositório. Use:

- **Build command:** `npm run build`
- **Build output directory:** `public`
- **Root directory:** `/`

O binding D1 deve se chamar `DB` e apontar para o mesmo banco configurado no
`wrangler.toml`. Depois faça deploy. Para publicar a limpeza automática das
conversas, também implante o Worker agendado:

```bash
npx wrangler deploy --config wrangler.cleanup.toml
```

O Worker de manutenção usa o mesmo binding `DB`. Faça redeploy de ambos após
alterar o ID do banco. As chamadas API usam a mesma origem do Pages; não configure
URL do Render.

Os planos gratuitos têm cotas e limites sujeitos a mudança. O limite do Pages,
do D1, do Workers e a disponibilidade dos modelos gratuitos podem interromper
temporariamente o serviço; não há garantia de capacidade ou disponibilidade.

## Desenvolvimento e testes

```bash
npm install
npm test
npm run build
```

Para testar Pages localmente, configure os IDs D1 em `wrangler.toml`, aplique a
migração no banco local e use `npm run dev`:

```bash
npx wrangler d1 execute mente-em-foco --local --file=migrations/0001_init.sql
```

Crie um arquivo `.dev.vars` local (já ignorado pelo Git) com
`OPENROUTER_API_KEY` e `CHAT_ENCRYPTION_KEY` para testar IA e chat. Para os
testes de regressão do
backend Flask legado:

```bash
pip install -r requirements.txt
python -m unittest -v
```

O build de Pages usa Node.js 22. O Flask (`app.py`) permanece para testes locais
de recursos não relacionados à IA. A conversa com personagens usa a integração
OpenRouter na implantação Cloudflare Pages. A publicação usa `functions/` e
não depende de Flask, Render ou de um computador ligado.

## Arquivos principais

| Caminho | Responsabilidade |
|---|---|
| `functions/api/[[path]].js` | Rotas Pages Functions e fluxo do chat |
| `functions/_shared/core.js` | Moderação, risco, reflexão, personagens e quiz |
| `functions/_shared/ai.js` | IA gratuita via OpenRouter, restrição de assunto e validação |
| `functions/_shared/crypto.js` | Tokens e cifragem AES-GCM das salas |
| `migrations/0001_init.sql` | Esquema D1 |
| `maintenance/cleanup.js` | Limpeza agendada de salas e dados expirados |
| `scripts/build-pages.mjs` | Gera HTML e assets estáticos para Pages |
| `static/`, `templates/` | Interface, estilos, scripts e imagens |

O selo de ouvinte exige pelo menos três acertos em quatro situações e expira
após 30 minutos. O aviso permanece: quem escuta é colega, não profissional de
saúde. Em situação de risco, não prometa segredo; procure um adulto confiável ou
ajuda profissional. No Brasil, o CVV atende pelo 188 e o SAMU pelo 192 em
emergências.
