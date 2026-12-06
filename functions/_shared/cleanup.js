import { TEMPO_INATIVO } from "./core.js";

export async function cleanup(env) {
  const now = Math.floor(Date.now() / 1000);
  const cutoff = now - TEMPO_INATIVO;
  await env.DB.batch([
    env.DB.prepare(`
      INSERT OR REPLACE INTO closed_tokens(token_hash, expires_at)
      SELECT other.token_hash, ?
      FROM users stale
      JOIN users other ON other.id = stale.paired_with
      WHERE stale.state = 'paired' AND stale.last_seen_at < ?
        AND other.last_seen_at >= ?
    `).bind(now + TEMPO_INATIVO, cutoff, cutoff),
    env.DB.prepare(`
      DELETE FROM messages
      WHERE room_id IN (
        SELECT room_id FROM users WHERE state = 'paired' AND last_seen_at < ?
      )
    `).bind(cutoff),
    env.DB.prepare(`
      DELETE FROM rooms
      WHERE id IN (
        SELECT room_id FROM users WHERE state = 'paired' AND last_seen_at < ?
      )
    `).bind(cutoff),
    env.DB.prepare(`
      DELETE FROM users
      WHERE state = 'paired' AND room_id NOT IN (SELECT id FROM rooms)
    `),
    env.DB.prepare(`
      DELETE FROM users
      WHERE last_seen_at < ?
    `).bind(cutoff),
    env.DB.prepare("DELETE FROM badges WHERE expires_at <= ?").bind(now),
    env.DB.prepare("DELETE FROM closed_tokens WHERE expires_at <= ?").bind(now),
  ]);
}
