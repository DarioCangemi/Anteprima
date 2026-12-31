// Only requests not matching a static asset invoke this worker.
// Exact .html URLs and local assets are served without invoking code.
const directoryIndexes = new Map([
  ["/", "/index.html"],
  ["/argomenti/", "/argomenti/index.html"],
  ["/settimana/", "/settimana/index.html"],
]);
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/argomenti" || url.pathname === "/settimana") {
      url.pathname += "/";
      return Response.redirect(url.toString(), 308);
    }
    const asset = directoryIndexes.get(url.pathname);
    if (!asset) return new Response("Pagina non trovata", {status: 404});
    url.pathname = asset;
    const result = await env.ASSETS.fetch(new Request(url, request));
    // Preserve the preview header even for rewritten directory routes.
    return result;
  },
};
