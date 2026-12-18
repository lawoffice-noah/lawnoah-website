// One isolated Pages invocation for intl_form_e2e.py. Read a synthetic request
// over stdin and return the response and in-memory observations to the parent.
import { readFileSync } from 'node:fs';

const { body, type, scenario } = JSON.parse(readFileSync(0, 'utf8'));
const mail = [], challenge = [], metrics = [], unexpected = [];
globalThis.fetch = async (url, opts) => {
  if (opts.method === 'POST' && url === 'https://challenges.cloudflare.com/turnstile/v0/siteverify') {
    challenge.push(Object.fromEntries(opts.body));
    return Response.json({ success: scenario !== 'bot' });
  }
  if (opts.method === 'POST' && url === 'https://api.resend.com/emails') {
    const headers = new Headers(opts.headers);
    if (headers.get('authorization') !== 'Bearer fake-mail-key') unexpected.push('authorization');
    mail.push(JSON.parse(opts.body));
    return Response.json({}, { status: scenario === 'declined' ? 422 : 200 });
  }
  unexpected.push('unrecognized service');
  throw Error('external network disabled');
};

// Install the fakes before importing any application code.
const { onRequestPost } = await import('../functions/api/contact.js');
const env = {
  TURNSTILE_ENABLED: String(['bot', 'declined', 'accepted'].includes(scenario)),
  TURNSTILE_SECRET_KEY: 'fake-challenge-key',
  RESEND_API_KEY: 'fake-mail-key',
  NOAH_MEASURE_ENABLED: 'true',
  NOAH_METRICS: { writeDataPoint: point => metrics.push(point) }
};
// Only the local synthetic origin is translated to the production origin.
// No network request is made by constructing this Web API Request object.
const request = new Request('https://lawnoah.com/api/contact', {
  method: 'POST', body,
  headers: { 'content-type': type, origin: 'https://lawnoah.com' }
});
const response = await onRequestPost({ request, env });
process.stdout.write(JSON.stringify({
  status: response.status, headers: Object.fromEntries(response.headers),
  result: await response.text(), mail, challenge, metrics, unexpected
}));
