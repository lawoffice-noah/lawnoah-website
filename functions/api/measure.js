// Optional, write-only Cloudflare Pages binding. Never forward a request or user input.
const languages = ['ko', 'en', 'ja', 'de', 'zh-cn'];

function count(env, lang, event) {
  if (env.NOAH_MEASURE_ENABLED !== 'true' || !languages.includes(lang)) return;
  try {
    const day = new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10);
    env.NOAH_METRICS?.writeDataPoint({ indexes: [lang], blobs: [lang, event, day] });
  } catch {
    // A missing or unavailable binding cannot affect email delivery.
  }
}

// Called only after the email API accepts an actual submission. No public event for this.
export function recordAccepted(env, lang) {
  count(env, lang === 'zh-CN' ? 'zh-cn' : lang, 'accepted');
}

export function onRequest({ request, env }) {
  const respond = status => new Response(null, {
    status, headers: { 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex' }
  });
  if (request.method !== 'POST' || env.NOAH_MEASURE_ENABLED !== 'true' || !env.NOAH_METRICS) {
    return respond(404);
  }
  const url = new URL(request.url);
  const headers = request.headers;
  // A custom header excludes cross-origin simple requests. Never accept a request body.
  if (!['https://lawnoah.com', 'https://www.lawnoah.com'].includes(url.origin) ||
      headers.get('Sec-Fetch-Site') !== 'same-origin' ||
      ![null, 'null', url.origin].includes(headers.get('Origin')) ||
      url.search || request.body !== null || headers.has('Referer') || headers.has('Cookie')) {
    return respond(403);
  }
  const match = /^(ko|en|ja|de|zh-cn)\/(contact|submit)$/.exec(headers.get('X-Noah-Click'));
  if (!match) return respond(400);
  count(env, match[1], match[2]);
  return respond(204);
}
