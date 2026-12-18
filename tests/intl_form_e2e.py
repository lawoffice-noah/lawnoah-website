"""Local end-to-end checks with synthetic data only. Needs Python 3.10+, Playwright,
Chromium and Node 22.7+ with ESM detection. From the repository root run
python tests/intl_form_e2e.py [--chromium /path/to/chrome].
The browser may only reach this loopback server. All provider calls are fakes.
"""
from argparse import ArgumentParser
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
from subprocess import run
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
from intl_browser import CSP, LANGS, ROOT, path_for

PAGES = {path_for(l, 'contact') for l in LANGS}
SAMPLES = {'ko': '테스트', 'en': 'Example', 'de': 'Prüfung', 'ja': 'テスト', 'zh-cn': '测试'}
HANDLER = Path(__file__).with_name('intl_form_server.mjs').resolve()


class LocalSite(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        route = urlsplit(self.path).path
        if route in PAGES:
            route += '.html'
        elif not (route in ('/styles.css', '/script.js') or route.startswith('/assets/')):
            return self.send_error(404)
        file = (ROOT / route.lstrip('/')).resolve()
        if not file.is_relative_to(ROOT) or not file.is_file():
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', mimetypes.guess_type(file)[0] or 'application/octet-stream')
        self.send_header('Content-Security-Policy', CSP)
        self.end_headers()
        self.wfile.write(file.read_bytes())

    def do_POST(self):
        if (self.path != '/api/contact' or self.headers.get('Origin') != self.server.origin or
                self.headers.get('X-Test-Scenario') != self.server.scenario):
            return self.send_error(403)
        body = self.rfile.read(int(self.headers['Content-Length'])).decode()
        job = dict(body=body, scenario=self.server.scenario, type=self.headers['Content-Type'])
        result = run(['node', str(HANDLER)], input=json.dumps(job), capture_output=True,
                     text=True, timeout=8, check=True)
        event = json.loads(result.stdout)
        self.server.events.append(event)
        self.send_response(event['status'])
        for k, v in event['headers'].items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(event['result'].encode())


def exercise(page, server, lang, counts):
    server.events.clear()
    server.scenario = 'browser'
    page.set_extra_http_headers({'X-Test-Scenario': server.scenario})
    page.goto(server.origin + path_for(lang, 'contact'))
    form = page.locator('#contactForm')
    if lang not in ('ko', 'en'):
        assert not page.locator('form, input, textarea, #turnstileMount').count()
        assert page.locator('.ln-phone-only').is_visible()
        assert page.locator('a[href="tel:+82318854255"]:visible').count()
        assert not server.events
        counts['phone only'] += 1
        # A synthetic direct POST must be denied before provider or metrics calls.
        status = page.evaluate("""async lang => {
            const r = await fetch('/api/contact', {
              method:'POST', headers:{'Content-Type':'application/json'},
              body:JSON.stringify({lang, name:'Test', email:'test@example.invalid',
                matter:'Sample', message:'Test inquiry only', startedAt:Date.now()-3000,
                consentPrivacy:true, consentTransfer:true})
            });
            return r.status;
        }""", lang)
        assert status == 403 and len(server.events) == 1
        assert not any(server.events[0][k] for k in ('unexpected','mail','challenge','metrics'))
        counts['direct POST blocked'] += 1
        return
    button = form.locator('button[type=submit]')
    for panel in form.locator('details').all():
        summary = panel.locator('summary')
        if not panel.evaluate('el=>el.open'):
            summary.click()
        assert panel.evaluate('el=>el.open') and panel.inner_text() != summary.inner_text()
        assert panel.evaluate('el=>el.scrollWidth <= el.clientWidth + 1')
        summary.click()

    def field(name):
        return form.locator(f'[name="{name}"]')

    name = SAMPLES[lang]
    email = f'{lang}@example.test'
    message = f'{name} — 法 / Recht & 한국\n{lang} 12345'
    fields = dict(name=name, email=email, message=message)
    if lang == 'en':
        fields.update(organization='Test firm', position='Sample role', country='Test country')

    def populate():
        for key, value in fields.items():
            if key != 'matter':
                field(key).fill(value)
        fields['matter'] = field('matter').select_option(index=1)[0]

    populate()
    for key in ('consentPrivacy', 'consentTransfer'):
        field(key).uncheck()
        button.click()
        assert not field(key).evaluate('el=>el.validity.valid') and not server.events
        field(key).check()
        counts['browser refused'] += 1
    page.wait_for_timeout(600)  # Allow the 500 ms form guard without CSP-unsafe eval.

    # Native validation is tested above. Test server enforcement independently.
    field('name').fill('   ')
    cases = [('invalid', 400), ('consentPrivacy', 400), ('consentTransfer', 400),
             ('bot', 403), ('declined', 502), ('accepted', 200), ('no-challenge', 200)]
    for n, (scenario, code) in enumerate(cases, 1):
        server.scenario = scenario
        page.set_extra_http_headers({'X-Test-Scenario': scenario})
        if scenario.startswith('consent'):
            field(scenario).evaluate('el=>{el.required=false; el.checked=false}')
        if scenario == 'bot':
            form.evaluate("""f=>{const input = document.createElement('input');
              input.type = 'hidden'; input.name = 'cf-turnstile-response';
              input.value = 'fake-token'; f.append(input)}""")
        if scenario == 'no-challenge':
            # Exercise an unmodified page with Turnstile disabled as well.
            page.reload()
            populate()
            field('consentPrivacy').check()
            field('consentTransfer').check()
            page.wait_for_timeout(600)  # Allow the 500 ms form guard without CSP-unsafe eval.
        with page.expect_response(server.origin + '/api/contact') as capture:
            button.click()
        response = capture.value
        assert response.status == code and response.headers['cache-control'] == 'no-store', scenario
        payload = response.request.post_data_json
        assert payload['lang'].lower() == lang and payload['message'] == message
        assert 'cf-turnstile-response' not in payload
        assert len(server.events) == n
        event = server.events[-1]
        assert not event['unexpected']
        assert event['challenge'] == ([dict(secret='fake-challenge-key', response='fake-token')]
                                      if scenario in ('bot', 'declined', 'accepted') else [])
        assert len(event['mail']) == int(code in (200, 502))
        for mail in event['mail']:
            assert mail['to'] == 'info@lawnoah.com' and mail['reply_to'] == email
            assert all(value and value in mail['text'] for value in fields.values())
        assert len(event['metrics']) == int(code == 200)
        for point in event['metrics']:
            assert point == {'indexes': [lang], 'blobs': [lang, 'accepted', point['blobs'][2]]}
            assert re.fullmatch(r'\d{4}-\d{2}-\d{2}', point['blobs'][2])
        status = page.locator('#formStatus.' + ('success' if code == 200 else 'error'))
        status.wait_for()
        assert status.inner_text().strip() and button.is_enabled()
        if lang not in ('ko', 'en'):
            key = {200: 'success', 403: 'bot', 502: 'error'}.get(
                code, 'invalid' if scenario == 'invalid' else 'consent')
            assert status.inner_text() == form.get_attribute('data-' + key)
        assert field('message').input_value() == ('' if code == 200 else message)
        if code == 200:
            assert response.json()['ok'] and field('email').input_value() == ''
            assert not field('consentPrivacy').is_checked() and not field('consentTransfer').is_checked()
        elif scenario.startswith('consent'):
            assert payload[scenario] is False
            field(scenario).evaluate('el=>{el.required=true; el.checked=true}')
        elif scenario == 'invalid':
            field('name').fill(name)
        counts[scenario] += 1


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--chromium')
    counts, errors = Counter(), []
    with ThreadingHTTPServer(('127.0.0.1', 0), LocalSite) as http, sync_playwright() as pw:
        http.origin = 'http://127.0.0.1:' + str(http.server_port)
        http.events = []
        Thread(target=http.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=parser.parse_args().chromium, args=['--disable-gpu'])
        try:
            for width in (390, 1440):
                ctx = browser.new_context(viewport={'width': width, 'height': 850}, is_mobile=width == 390,
                                          has_touch=width == 390, service_workers='block')
                ctx.route('**/*', lambda route: route.continue_() if
                          route.request.url.startswith(http.origin + '/') else route.abort())
                page = ctx.new_page()
                page.on('pageerror', lambda exc: errors.append(str(exc)))
                page.set_default_timeout(12000)
                for lang in LANGS:
                    exercise(page, http, lang, counts)
                    assert not errors, errors
                    print(width, lang, 'passed', flush=True)
                ctx.close()
            print(json.dumps({'chromium': browser.version, 'cases': counts}, indent=2))
        finally:
            http.shutdown()
            browser.close()
