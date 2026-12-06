import { IAError, responder } from "../_shared/ai.js";
import {
  MAX_MSG, PERSONAS, RISKMSG, SCENARIOS, TEMPO_FILA, TEMPO_INATIVO,
  VALIDADE_SELO, avaliarEscuta, abertura, moderar,
  publicConfig, reflexao,
} from "../_shared/core.js";
import { cleanup } from "../_shared/cleanup.js";
import {
  createWrappedRoomKey, decryptText, encryptText, hash, id, token,
  unwrapRoomKey,
} from "../_shared/crypto.js";

const json = (body, status = 200) => Response.json(body, {
  status,
  headers: { "Cache-Control": "no-store" },
});
const failure = (message, status) => json({ error: message }, status);
const nowSeconds = () => Math.floor(Date.now() / 1000);

async function bodyOf(request) {
  if (Number(request.headers.get("Content-Length") || 0) > 65536) return null;
  try {
    const body = await request.json();
    return body && typeof body === "object" && !Array.isArray(body) ? body : null;
  } catch {
    return null;
  }
}

function personaIndex(value) {
  return Number.isInteger(value) && value >= 0 && value < PERSONAS.length ? value : 0;
}

function roleOf(value) {
  return value === "ouvinte" ? "ouvinte" : "estudante";
}

function readToken(request, body = {}) {
  const value = request.headers.get("X-Token") || body.token;
  return typeof value === "string" ? value : "";
}

async function routeConfig() {
  return json(publicConfig());
}

async function routeOpening(request) {
  const body = await bodyOf(request);
  if (!body) return failure("Envie um objeto JSON válido.", 400);
  const role = roleOf(body.role);
  return json({ text: abertura(personaIndex(body.ch), role, body.ctx) });
}

async function routeModeration(request) {
  const body = await bodyOf(request);
  if (!body) return failure("Envie um objeto JSON válido.", 400);
  const result = moderar(typeof body.text === "string" ? body.text.slice(0, MAX_MSG) : "");
  return json({ ...result, ...(result.risk ? { reply: RISKMSG } : {}) });
}

async function routeResponder(request, env) {
  const body = await bodyOf(request);
  if (!body) return failure("Envie um objeto JSON válido.", 400);
  if (typeof body.text !== "string" || !body.text.trim()) {
    return failure("A mensagem precisa ser texto.", 400);
  }
  const text = body.text.trim().slice(0, MAX_MSG);
  const moderation = moderar(text);
  if (moderation.blocked) return failure("Mensagem bloqueada pela moderação.", 400);
  if (moderation.risk) return json({ text: RISKMSG, risk: true });

  try {
    const result = await responder(
      env, personaIndex(body.ch), roleOf(body.role), text, body.msgs,
    );
    return json(result);
  } catch (error) {
    if (error instanceof IAError) {
      return failure(error.userMessage, 503);
    }
    throw error;
  }
}

async function routeReflection(request) {
  const body = await bodyOf(request);
  if (!body) return failure("Envie um objeto JSON válido.", 400);
  return json(reflexao(body.answers));
}

async function routeQuiz() {
  return json({
    questions: SCENARIOS.map(({ question, options }) => ({ question, options })),
  });
}

async function routeQuizEvaluation(request, env) {
  const body = await bodyOf(request);
  if (!body) return failure("Envie um objeto JSON válido.", 400);
  const result = avaliarEscuta(body.answers);
  if (!result) return failure("Envie uma opção válida para cada situação.", 400);
  if (result.passed) {
    const badge = token();
    await env.DB.prepare("INSERT INTO badges(token_hash, expires_at) VALUES (?, ?)")
      .bind(await hash(badge), nowSeconds() + VALIDADE_SELO).run();
    result.badge = badge;
  }
  return json(result);
}

async function routeChatJoin(request, env) {
  const body = await bodyOf(request);
  if (!body) return failure("Envie um objeto JSON válido.", 400);
  const role = body.role;
  if (role !== "estudante" && role !== "ouvinte") {
    return failure("Escolha estudante ou ouvinte.", 400);
  }
  if (role === "ouvinte") {
    if (typeof body.badge !== "string" ||
        !await env.DB.prepare("SELECT 1 FROM badges WHERE token_hash = ? AND expires_at > ?")
          .bind(await hash(body.badge), nowSeconds()).first()) {
      return failure("Conclua o treinamento de escuta para receber o selo de ouvinte.", 403);
    }
  }

  const timestamp = nowSeconds();
  const internalId = id();
  const publicId = id();
  const sessionToken = token();
  const roomId = id();
  const tokenHash = await hash(sessionToken);
  const roomKey = await createWrappedRoomKey(env.CHAT_ENCRYPTION_KEY);

  await env.DB.batch([
    env.DB.prepare(`
      INSERT INTO users(
        id, public_id, token_hash, role, state, created_at,
        queue_expires_at, last_seen_at
      ) VALUES (?, ?, ?, ?, 'matching', ?, ?, ?)
    `).bind(internalId, publicId, tokenHash, role, timestamp,
      timestamp + TEMPO_FILA, timestamp),
    env.DB.prepare(`
      UPDATE users SET state = 'paired', room_id = ?, paired_with = ?, last_seen_at = ?
      WHERE id = (
        SELECT id FROM users
        WHERE role != ? AND state = 'waiting' AND queue_expires_at > ?
        ORDER BY created_at, id LIMIT 1
      )
    `).bind(roomId, internalId, timestamp, role, timestamp),
    env.DB.prepare(`
      UPDATE users SET
        state = CASE WHEN EXISTS (
          SELECT 1 FROM users peer
          WHERE peer.paired_with = ? AND peer.state = 'paired' AND peer.room_id = ?
        ) THEN 'paired' ELSE 'waiting' END,
        room_id = (
          SELECT peer.room_id FROM users peer
          WHERE peer.paired_with = ? AND peer.state = 'paired' AND peer.room_id = ?
        ),
        paired_with = (
          SELECT peer.id FROM users peer
          WHERE peer.paired_with = ? AND peer.state = 'paired' AND peer.room_id = ?
        ),
        last_seen_at = ?
      WHERE id = ?
    `).bind(internalId, roomId, internalId, roomId, internalId, roomId,
      timestamp, internalId),
    env.DB.prepare(`
      INSERT INTO rooms(id, key_iv, key_ciphertext, created_at)
      SELECT ?, ?, ?, ?
      WHERE EXISTS (SELECT 1 FROM users WHERE id = ? AND state = 'paired')
    `).bind(roomId, roomKey.iv, roomKey.ciphertext, timestamp, internalId),
  ]);
  return json({ id: publicId, token: sessionToken, papel: role });
}

async function findUser(env, request, body) {
  const value = readToken(request, body);
  if (!value) return { tokenHash: "", user: null };
  const tokenHash = await hash(value);
  const user = await env.DB.prepare("SELECT * FROM users WHERE token_hash = ?")
    .bind(tokenHash).first();
  return { tokenHash, user };
}

async function routeChatStatus(request, env) {
  const { tokenHash, user } = await findUser(env, request);
  if (!user) {
    const closed = tokenHash && await env.DB.prepare(
      "SELECT 1 FROM closed_tokens WHERE token_hash = ? AND expires_at > ?",
    ).bind(tokenHash, nowSeconds()).first();
    return closed ? json({ estado: "encerrada" }) : failure("Token inválido.", 401);
  }
  const now = nowSeconds();
  if (user.state === "waiting" && user.queue_expires_at <= now) {
    return json({ estado: "sem_par" });
  }
  await env.DB.prepare("UPDATE users SET last_seen_at = ? WHERE id = ?")
    .bind(now, user.id).run();
  if (user.state === "paired") {
    const room = await env.DB.prepare("SELECT 1 FROM rooms WHERE id = ?")
      .bind(user.room_id).first();
    return room ? json({ estado: "pareado", sala: user.room_id })
      : json({ estado: "encerrada" });
  }
  const position = await env.DB.prepare(`
    SELECT COUNT(*) AS position FROM users
    WHERE role = ? AND state = 'waiting' AND queue_expires_at > ?
      AND (created_at < ? OR (created_at = ? AND id <= ?))
  `).bind(user.role, now, user.created_at, user.created_at, user.id).first();
  return json({ estado: "fila", posicao_fila: position.position });
}

async function routeChatSend(request, env) {
  const body = await bodyOf(request);
  if (!body) return failure("Envie um objeto JSON válido.", 400);
  const { user } = await findUser(env, request, body);
  if (!user) return failure("Token inválido.", 401);
  if (typeof body.text !== "string") return failure("A mensagem precisa ser texto.", 400);
  const text = body.text.slice(0, MAX_MSG).trim();
  if (!text) return failure("A mensagem não pode estar vazia.", 400);
  const moderation = moderar(text);
  if (moderation.blocked) return json({ blocked: true });
  if (user.state !== "paired" || !user.room_id) return failure("A conversa foi encerrada.", 409);

  const now = nowSeconds();
  const sendTime = Date.now();
  const marker = token();
  const update = await env.DB.prepare(`
    UPDATE users SET last_send_at = ?, last_send_marker = ?, last_seen_at = ?
    WHERE id = ? AND state = 'paired' AND last_send_at < ?
  `).bind(sendTime, marker, now, user.id, sendTime - 1000).run();
  if (!update.meta.changes) {
    const stillActive = await env.DB.prepare(
      "SELECT 1 FROM users WHERE id = ? AND state = 'paired'",
    ).bind(user.id).first();
    return stillActive
      ? failure("Aguarde um segundo antes de enviar outra mensagem.", 429)
      : failure("A conversa foi encerrada.", 409);
  }

  const room = await env.DB.prepare(`
    SELECT key_iv, key_ciphertext FROM rooms WHERE id = ?
  `).bind(user.room_id).first();
  if (!room) return failure("A conversa foi encerrada.", 409);
  const key = await unwrapRoomKey(env.CHAT_ENCRYPTION_KEY, room.key_iv, room.key_ciphertext);
  const encrypted = await encryptText(key, text);
  const inserted = await env.DB.prepare(`
    INSERT INTO messages(room_id, seq, sender_id, iv, ciphertext, created_at)
    SELECT ?, COALESCE(MAX(seq), 0) + 1, ?, ?, ?, ?
    FROM messages WHERE room_id = ?
    HAVING EXISTS (
      SELECT 1 FROM users WHERE id = ? AND state = 'paired' AND last_send_marker = ?
    )
  `).bind(user.room_id, user.public_id, encrypted.iv, encrypted.ciphertext,
    now, user.room_id, user.id, marker).run();
  if (!inserted.meta.changes) return failure("A conversa foi encerrada.", 409);
  const result = await env.DB.prepare("SELECT MAX(seq) AS seq FROM messages WHERE room_id = ?")
    .bind(user.room_id).first();
  return json({
    seq: result.seq,
    ...(moderation.risk ? { risk: true, reply: RISKMSG } : {}),
  });
}

async function routeChatMessages(request, env) {
  const { user } = await findUser(env, request);
  if (!user) return failure("Token inválido.", 401);
  const rawAfter = new URL(request.url).searchParams.get("depois") || "0";
  if (!/^\d+$/.test(rawAfter)) return failure("Sequência inválida.", 400);
  const after = Number(rawAfter);
  if (!Number.isSafeInteger(after)) return failure("Sequência inválida.", 400);
  if (user.state !== "paired" || !user.room_id) return failure("A conversa foi encerrada.", 409);
  const room = await env.DB.prepare(
    "SELECT key_iv, key_ciphertext FROM rooms WHERE id = ?",
  ).bind(user.room_id).first();
  if (!room) return failure("A conversa foi encerrada.", 409);
  const rows = await env.DB.prepare(`
    SELECT seq, sender_id, iv, ciphertext, created_at
    FROM messages WHERE room_id = ? AND seq > ? ORDER BY seq
  `).bind(user.room_id, after).all();
  const key = await unwrapRoomKey(env.CHAT_ENCRYPTION_KEY, room.key_iv, room.key_ciphertext);
  const messages = await Promise.all(rows.results.map(async message => ({
    seq: message.seq,
    de: message.sender_id,
    t: await decryptText(key, message.iv, message.ciphertext),
    ts: message.created_at,
  })));
  await env.DB.prepare("UPDATE users SET last_seen_at = ? WHERE id = ?")
    .bind(nowSeconds(), user.id).run();
  return json({ mensagens: messages });
}

async function routeChatClose(request, env) {
  const body = await bodyOf(request);
  const { tokenHash, user } = await findUser(env, request, body || {});
  if (!tokenHash) return failure("Token inválido.", 401);
  if (!user) {
    const closed = await env.DB.prepare(
      "SELECT 1 FROM closed_tokens WHERE token_hash = ? AND expires_at > ?",
    ).bind(tokenHash, nowSeconds()).first();
    return closed ? json({ ok: true }) : failure("Token inválido.", 401);
  }
  const now = nowSeconds();
  const peer = user.paired_with
    ? await env.DB.prepare("SELECT token_hash FROM users WHERE id = ?").bind(user.paired_with).first()
    : null;
  const statements = [
    env.DB.prepare("INSERT OR REPLACE INTO closed_tokens(token_hash, expires_at) VALUES (?, ?)")
      .bind(tokenHash, now + TEMPO_INATIVO),
  ];
  if (peer) {
    statements.push(env.DB.prepare(
      "INSERT OR REPLACE INTO closed_tokens(token_hash, expires_at) VALUES (?, ?)",
    ).bind(peer.token_hash, now + TEMPO_INATIVO));
  }
  if (user.room_id) {
    statements.push(env.DB.prepare("DELETE FROM messages WHERE room_id = ?").bind(user.room_id));
    statements.push(env.DB.prepare("DELETE FROM rooms WHERE id = ?").bind(user.room_id));
  }
  statements.push(env.DB.prepare("DELETE FROM users WHERE id = ? OR paired_with = ?")
    .bind(user.id, user.id));
  await env.DB.batch(statements);
  return json({ ok: true });
}

async function routeLeaveQueue(request, env) {
  const body = await bodyOf(request);
  const { user } = await findUser(env, request, body || {});
  if (!user || user.state !== "waiting") {
    return failure("Token inválido ou sessão já pareada.", 401);
  }
  await env.DB.prepare("DELETE FROM users WHERE id = ? AND state = 'waiting'")
    .bind(user.id).run();
  return json({ ok: true });
}

async function routeRating(request, env) {
  const body = await bodyOf(request);
  const rating = body?.nota;
  if (!Number.isInteger(rating) || rating < 1 || rating > 5) {
    return failure("A nota deve ser um inteiro entre 1 e 5.", 400);
  }
  await env.DB.prepare("UPDATE ratings SET total = total + ?, count = count + 1 WHERE id = 1")
    .bind(rating).run();
  return json({ ok: true });
}

async function routeRatingSummary(env) {
  const result = await env.DB.prepare("SELECT total, count FROM ratings WHERE id = 1").first();
  const count = result?.count || 0;
  return json({ media: count ? result.total / count : null, quantidade: count });
}

async function dispatch(request, env) {
  const path = new URL(request.url).pathname;
  if (request.method === "GET" && path === "/api/config") return routeConfig();
  if (request.method === "POST" && path === "/api/abertura") return routeOpening(request);
  if (request.method === "POST" && path === "/api/moderar") return routeModeration(request);
  if (request.method === "POST" && path === "/api/responder") return routeResponder(request, env);
  if (request.method === "POST" && path === "/api/reflexao") return routeReflection(request);
  if (request.method === "GET" && path === "/api/escuta/quiz") return routeQuiz();
  if (request.method === "POST" && path === "/api/escuta/avaliar") return routeQuizEvaluation(request, env);
  if (request.method === "POST" && path === "/api/chat/entrar") return routeChatJoin(request, env);
  if (request.method === "GET" && path === "/api/chat/status") return routeChatStatus(request, env);
  if (request.method === "POST" && path === "/api/chat/enviar") return routeChatSend(request, env);
  if (request.method === "GET" && path === "/api/chat/mensagens") return routeChatMessages(request, env);
  if (request.method === "POST" && path === "/api/chat/encerrar") return routeChatClose(request, env);
  if (request.method === "POST" && path === "/api/chat/sair-da-fila") return routeLeaveQueue(request, env);
  if (request.method === "POST" && path === "/api/chat/avaliar") return routeRating(request, env);
  if (request.method === "GET" && path === "/api/chat/avaliacao") return routeRatingSummary(env);
  return failure("Rota não encontrada.", 404);
}

export async function onRequest({ request, env }) {
  try {
    if (request.method === "POST" && new URL(request.url).pathname === "/api/chat/entrar") {
      await cleanup(env);
    }
    return await dispatch(request, env);
  } catch (error) {
    console.error("Pages API request failed", error);
    return failure("O serviço está temporariamente indisponível. Tente novamente.", 503);
  }
}
