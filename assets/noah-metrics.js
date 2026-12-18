// Opt in only. No form fields, source URLs, browser identifiers or persistent state.
(() => {
  if (document.currentScript?.dataset.enabled !== 'true' ||
      !['https://lawnoah.com', 'https://www.lawnoah.com'].includes(location.origin) ||
      navigator.globalPrivacyControl || navigator.doNotTrack === '1') return;
  const language = document.documentElement.lang.toLowerCase();
  if (!['ko', 'en', 'ja', 'de', 'zh-cn'].includes(language)) return;
  const contact = language === 'ko' ? '/contact' : '/' + language + '/contact';
  let previous = -Infinity;
  document.addEventListener('click', event => {
    if (!event.isTrusted || event.defaultPrevented || event.target.closest?.('.ln-language')) return;
    const action = event.target.closest?.('#contactForm button[type=submit]') ? 'submit'
      : event.target.closest?.('a')?.getAttribute('href') === contact ? 'contact' : null;
    if (!action || event.timeStamp - previous < 800) return;
    previous = event.timeStamp;
    fetch('/api/measure', {
      method: 'POST', headers: { 'X-Noah-Click': language + '/' + action },
      mode: 'same-origin', credentials: 'omit', referrerPolicy: 'no-referrer',
      keepalive: true, cache: 'no-store', redirect: 'error'
    }).catch(() => {}); // A lost click must never interfere with a consultation request.
  });
})();
