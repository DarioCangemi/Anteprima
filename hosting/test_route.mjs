import assert from "node:assert/strict";
import worker from "./route.mjs";
const env = {ASSETS: {fetch: async req => new Response(new URL(req.url).pathname, {headers: {"X-Robots-Tag": "noindex"}})}};
for (const [path, expected] of [["/", "/index.html"], ["/argomenti/", "/argomenti/index.html"], ["/settimana/", "/settimana/index.html"]]) {
  const r = await worker.fetch(new Request("https://preview.example"+path), env);
  assert.equal(await r.text(), expected); assert.equal(r.headers.get("X-Robots-Tag"), "noindex");
}
assert.equal((await worker.fetch(new Request("https://preview.example/argomenti"), env)).status, 308);
assert.equal((await worker.fetch(new Request("https://preview.example/inesistente"), env)).status, 404);
console.log("5 routing checks passed");
