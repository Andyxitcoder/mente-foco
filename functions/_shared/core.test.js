import test from "node:test";
import assert from "node:assert/strict";

import { moderar, avaliarEscuta, publicConfig, reflexao } from "./core.js";
import { IAError, responder } from "./ai.js";
import { onRequest } from "../api/[[path]].js";

test("moderation normalizes insults and recognizes risk", () => {
  assert.equal(moderar("Você é 1d10ta!!!").blocked, true);
  assert.equal(moderar("me sinto um idiota").blocked, false);
  assert.equal(moderar("Não quero mais viver.").risk, true);
  assert.equal(moderar("morrendo de rir").risk, false);
});

test("listener quiz keeps answers server-side and requires three correct", () => {
  const config = publicConfig();
  assert.equal(config.personas.length, 3);
  assert.equal(config.personas[0].breath_in, "/static/img/akilesinspirando.jpeg");
  assert.equal(config.reflexao.q.length, 7);
  assert.equal(JSON.stringify(config).includes('"answer"'), false);
  assert.equal(avaliarEscuta([2, 1, 0, 0]).passed, true);
  assert.equal(avaliarEscuta([0, 0, 3, 1]).passed, false);
  assert.equal(avaliarEscuta([true, 1, 0, 0]), null);
});

test("reflection protects sensitive score details and offers crisis support", () => {
  const result = reflexao({ sens: ["1", "0"] });
  assert.equal(result.safety, true);
  assert.match(result.hp, /CVV \(188\)/);
  assert.deepEqual(result.ctx.areas, []);
});

test("reflection selects the same priority themes from non-sensitive answers", () => {
  const result = reflexao({
    humor: ["3", "3", "3", "3", "3"],
    ansiedade: ["3", "3", "3", "3"],
    sono: ["0", "0", "0"],
    escola: [null, "1", "0"],
    bem: ["3", "3", "3", "3", "3"],
  });
  assert.deepEqual(result.ctx.areas, ["humor", "ansiedade"]);
  assert.match(result.hp, /ainda esta semana/);
});

test("Pages API exposes config and moderation without an external backend", async () => {
  const config = await onRequest({
    request: new Request("https://example.pages.dev/api/config"),
    env: {},
  });
  assert.equal(config.status, 200);
  assert.equal(config.headers.get("Cache-Control"), "no-store");
  assert.equal((await config.json()).personas.length, 3);

  const moderation = await onRequest({
    request: new Request("https://example.pages.dev/api/moderar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: "Quero morrer" }),
    }),
    env: {},
  });
  assert.equal((await moderation.json()).risk, true);
});

test("character AI uses only free, zero-retention model routes", async () => {
  const originalFetch = globalThis.fetch;
  const payloads = [];
  globalThis.fetch = async (_url, options) => {
    payloads.push(JSON.parse(options.body));
    const content = payloads.length === 2
      ? "Estou aqui para ouvir. O que está pesando mais?"
      : '{"allowed": true}';
    return Response.json({ choices: [{ message: { content } }] });
  };
  try {
    const result = await responder(
      { OPENROUTER_API_KEY: "test-key" },
      0, "estudante", "Estou ansioso com as provas.", [],
    );
    assert.match(result.text, /ouvir/);
    assert.equal(payloads.length, 3);
    for (const payload of payloads) {
      assert.equal(payload.model, "openrouter/free");
      assert.deepEqual(payload.provider, {
        allow_fallbacks: false,
        data_collection: "deny",
        require_parameters: true,
        zdr: true,
      });
    }
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("AI failures block rather than fall back to an unverified answer", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => new Response("rate limited", { status: 429 });
  try {
    await assert.rejects(
      responder({ OPENROUTER_API_KEY: "test-key" }, 0, "estudante", "Estou ansioso."),
      error => error instanceof IAError && /limite gratuito/.test(error.userMessage),
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Pages API explains when the OpenRouter secret is missing", async () => {
  const response = await onRequest({
    request: new Request("https://example.pages.dev/api/responder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: "Estou ansioso com as provas." }),
    }),
    env: {},
  });
  assert.equal(response.status, 503);
  assert.match((await response.json()).error, /OPENROUTER_API_KEY/);
});
