/* LAW NOAH #39. Client-side simulation of ordinary transfers, in whole KRW. */
(() => {
  'use strict';
  const root = document.getElementById('living-expenses-calculator');
  if (!root || root.children.length) return;
  const language = (root.closest('[lang]')?.lang || document.documentElement.lang).toLowerCase().split('-')[0];
  const texts = {
    ko: {
      locale: 'ko-KR', unit: '원',
      kicker: '분리송금 모의 계산 · 2027. 1. 1. 시행 예정',
      title: '내 생계비계좌에는 얼마가 들어올까요?',
      intro: '은행에서 확인한 생계비계좌 잔액과 이번 달 누적 입금액을 원 단위로 입력하세요. 입력값은 저장하거나 전송하지 않습니다.',
      demos: ['첫 입금', '80만 원 이월', '월 한도 소진', '관리계좌 미지정'],
      fields: ['송금 직전 잔액', '이달 누적 입금액', '이번 송금액'],
      secondary: '관리계좌를 지정했고 초과분 입금이 가능합니다.',
      results: ['생계비계좌', '관리계좌', '송금인에게 반환'],
      limit: n => '송금 직전 생계비계좌에 더 받을 수 있는 금액은 ' + n + '입니다.',
      returned: '한도를 초과했고 초과분을 받을 수 없어 이번 송금액 전체가 반환됩니다.',
      within: '이번 송금액은 남은 두 한도 안에 들어갑니다.',
      split: n => '초과분 ' + n + '은 관리계좌에 입금됩니다.',
      error: '잔액과 이달 입금액은 0~2,500,000원, 이번 송금액은 1~99,999,999,999원 사이의 정수로 입력하세요.',
      over: '잔액이나 누적 입금액이 250만 원을 넘었습니다. 이자 지급 등으로 한도를 초과한 경우 은행에서 잔여 입금 한도를 확인하세요.',
      reset: 'A씨 사례로 돌아가기',
      note: '일반 송금액이 어느 계좌로 입금되는지만 계산합니다. 이자 지급으로 한도를 넘긴 경우에는 금융기관에 잔여 한도를 확인하세요. 압류금지 범위와 실제 출금 가능액은 별도로 판단합니다.'
    },
    en: {
      locale: 'en-US', unit: ' KRW',
      kicker: 'Split transfer calculator · Effective January 1, 2027',
      title: 'How much will reach my living expenses account?',
      intro: 'Enter the balance and total deposits this month for your living expenses account as shown by your bank. Use whole Korean won (KRW). The calculator does not store or transmit your entries.',
      demos: ['First deposit', '800,000 KRW carried over', 'Monthly limit reached', 'No secondary account designated'],
      fields: ['Balance before transfer', 'Total deposits this month', 'Transfer amount'],
      secondary: 'I have designated a secondary account that can receive the excess.',
      results: ['Living expenses account', 'Secondary account', 'Returned to sender'],
      limit: n => 'Before this transfer, the living expenses account can receive up to ' + n + '.',
      returned: 'The excess cannot be credited to a secondary account, so the entire transfer is returned.',
      within: 'The transfer is within both limits.',
      split: n => 'The excess of ' + n + ' goes to the secondary account.',
      error: 'Enter whole numbers. The balance and monthly deposits must each be between 0 and 2,500,000 KRW. The transfer must be between 1 and 99,999,999,999 KRW.',
      over: 'The balance or monthly deposits exceed 2,500,000 KRW. If interest or another credit put the account over the limit, ask your bank how much it can still receive.',
      reset: 'Back to A’s example',
      note: 'This calculator only shows how an ordinary transfer is allocated. If interest has put the account over a limit, check the remaining allowance with your bank. The amount protected from attachment and the amount available for withdrawal must be assessed separately.'
    },
    ja: {
      locale: 'ja-JP', unit: 'ウォン',
      kicker: '分離送金の試算 · 2027年1月1日施行予定',
      title: '生計費口座にいくら入金されますか？',
      intro: '銀行で確認した生計費口座の残高と今月の累計入金額を、韓国ウォン単位で入力してください。入力内容は保存・送信されません。',
      demos: ['初回入金', '80万ウォン繰越し', '月間上限に到達', '管理口座の指定なし'],
      fields: ['振込直前の残高', '今月の累計入金額', '今回の振込額'],
      secondary: '管理口座を指定済みで、超過分の入金が可能です。',
      results: ['生計費口座', '管理口座', '振込人への返金'],
      limit: n => '振込直前の時点で、生計費口座にはあと' + n + 'まで入金できます。',
      returned: '上限を超え、超過分を管理口座に入金できないため、今回の振込額が全額返金されます。',
      within: '今回の振込額は二つの上限の範囲内です。',
      split: n => '超過分の' + n + 'は管理口座に入金されます。',
      error: '残高と今月の累計入金額はそれぞれ0～2,500,000ウォン、今回の振込額は1～99,999,999,999ウォンの範囲で整数を入力してください。',
      over: '残高または累計入金額が250万ウォンを超えています。利息の支払いなどで上限を超えた場合は、銀行に入金可能額をご確認ください。',
      reset: 'Aさんの例に戻す',
      note: '通常の振込額がどの口座に入金されるかを試算します。利息の支払いで上限を超えた場合は、金融機関に入金可能額をご確認ください。差押禁止の範囲と実際に引き出せる金額は別途確認が必要です。'
    },
    de: {
      locale: 'de-DE', unit: ' KRW',
      kicker: 'Überweisungen aufteilen · Ab 1. Januar 2027',
      title: 'Wie viel geht auf meinem Konto für den Lebensunterhalt ein?',
      intro: 'Geben Sie das Guthaben und die Summe der bisherigen Geldeingänge dieses Monats laut Bank in ganzen südkoreanischen Won (KRW) ein. Der Rechner speichert oder übermittelt Ihre Eingaben nicht.',
      demos: ['Erster Eingang', '800.000 KRW aus dem Vormonat', 'Monatsgrenze erreicht', 'Kein Zweitkonto benannt'],
      fields: ['Guthaben vor der Überweisung', 'Geldeingänge im laufenden Monat', 'Überweisungsbetrag'],
      secondary: 'Ich habe ein Zweitkonto benannt, das den übersteigenden Betrag aufnehmen kann.',
      results: ['Geschütztes Konto', 'Zweitkonto', 'Rückzahlung an den Absender'],
      limit: n => 'Vor der Überweisung können auf dem geschützten Konto noch bis zu ' + n + ' eingehen.',
      returned: 'Der übersteigende Betrag kann keinem Zweitkonto gutgeschrieben werden. Daher geht die gesamte Überweisung zurück.',
      within: 'Die Überweisung hält beide Grenzen ein.',
      split: n => 'Der übersteigende Betrag von ' + n + ' geht auf das Zweitkonto.',
      error: 'Geben Sie ganze Zahlen ein. Für Guthaben und monatliche Geldeingänge sind jeweils 0 bis 2.500.000 KRW zulässig, für die Überweisung 1 bis 99.999.999.999 KRW.',
      over: 'Das Guthaben oder die monatlichen Geldeingänge übersteigen 2.500.000 KRW. Falls etwa eine Zinsgutschrift dazu geführt hat, fragen Sie Ihre Bank, wie viel noch eingehen kann.',
      reset: 'Zurück zum Beispiel von A',
      note: 'Der Rechner zeigt nur, wie eine gewöhnliche Überweisung aufgeteilt wird. Wurde durch Zinsen eine Grenze überschritten, fragen Sie Ihre Bank nach dem verbleibenden Spielraum. Der Pfändungsschutz und der tatsächlich verfügbare Betrag sind gesondert zu prüfen.'
    },
    zh: {
      locale: 'zh-CN', unit: '韩元',
      kicker: '分拆入账试算 · 预计2027年1月1日施行',
      title: '我的生活费账户能收到多少钱？',
      intro: '请向银行核实生活费账户余额和本月累计入账金额，以韩元为单位输入。计算器不会保存或发送您输入的数据。',
      demos: ['首次入账', '上月结转80万韩元', '本月额度已用完', '未指定管理账户'],
      fields: ['汇款前余额', '本月累计入账金额', '本次汇款金额'],
      secondary: '已指定管理账户，且该账户可接收超出限额的款项。',
      results: ['生活费账户', '管理账户', '退还汇款人'],
      limit: n => '汇款前，生活费账户最多还可接收' + n + '。',
      returned: '本次汇款超出限额，且超额部分无法存入管理账户，因此本次汇款将全额退回。',
      within: '本次汇款未超出两项限额。',
      split: n => '超额部分' + n + '将存入管理账户。',
      error: '请输入整数。余额和本月累计入账金额均应在0至2,500,000韩元之间，本次汇款金额应在1至99,999,999,999韩元之间。',
      over: '余额或本月累计入账金额已超过250万韩元。如因利息入账等原因超出限额，请向银行确认剩余入账额度。',
      reset: '返回A的示例',
      note: '本计算器仅试算普通汇款在两个账户之间的分配。如因利息入账超出限额，请向金融机构确认剩余额度。免于扣押的范围和实际可取款金额需另行判断。'
    }
  };
  const t = texts[language];
  if (!t) return;
  const fmt = new Intl.NumberFormat(t.locale, {maximumFractionDigits: 0}).format;
  const money = n => fmt(n) + t.unit;
  const cap = 2500000;
  const initial = [0, 2000000, 3000000, 1];
  const demos = [
    [0, 0, 3000000, 1], [800000, 0, 3000000, 1],
    [0, cap, 3000000, 1], [0, 500000, 2100000, 0]
  ];
  function element(parent, tag, text, attributes = {}) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    parent.appendChild(node);
    return node;
  }
  root.setAttribute('role', 'region');
  root.setAttribute('aria-labelledby', 'calcTitle');
  element(root, 'div', t.kicker, {class: 'le-kicker'});
  element(root, 'h3', t.title, {id: 'calcTitle'});
  element(root, 'p', t.intro);
  const examples = element(root, 'div', '', {class: 'le-demos'});
  const grid = element(root, 'div', '', {class: 'le-grid'});
  const fields = ['bal', 'cum', 'amt'].map((id, i) => {
    const label = element(grid, 'label', t.fields[i], {for: id});
    return element(label, 'input', '', {
      type: 'text', id, inputmode: 'numeric', maxlength: '22', autocomplete: 'off',
      'aria-describedby': 'why', value: fmt(initial[i])
    });
  });
  const check = element(root, 'label', '', {class: 'le-check', for: 'ok'});
  const ok = element(check, 'input', '', {id: 'ok', type: 'checkbox', checked: ''});
  check.append(t.secondary);
  const live = element(root, 'div', '', {'aria-live': 'polite', 'aria-atomic': 'true'});
  const out = element(live, 'div', '', {id: 'out', class: 'le-grid'});
  const parts = t.results.map(name => element(element(out, 'div', name), 'strong'));
  const why = element(live, 'p', '', {id: 'why'});
  const reset = element(root, 'button', t.reset, {id: 'reset', type: 'button'});
  element(root, 'p', t.note, {class: 'le-note'});

  // Accept raw whole won and well-formed local groups of three digits only.
  function parse(raw) {
    const value = raw.trim().replace(/[０-９，．]/g, c => c.normalize('NFKC'));
    const grouped = language === 'de' ? /^\d{1,3}(?:\.\d{3})+$/ : /^\d{1,3}(?:,\d{3})+$/;
    if (!/^\d+$/.test(value) && !grouped.test(value)) return NaN;
    return Number(value.replace(/[,.]/g, ''));
  }
  function calculate() {
    const numbers = fields.map(field => parse(field.value));
    const [balance, month, transfer] = numbers;
    const invalid = numbers.some(n => !Number.isSafeInteger(n)) || transfer <= 0 || transfer > 99999999999;
    fields.forEach((field, i) => {
      const n = numbers[i];
      const bad = !Number.isSafeInteger(n) || (i === 2 ? n <= 0 || n > 99999999999 : n > cap);
      field.setAttribute('aria-invalid', String(bad));
    });
    if (invalid || balance > cap || month > cap) {
      parts.forEach(part => { part.textContent = '—'; });
      why.textContent = invalid ? t.error : t.over;
      return;
    }
    const remaining = Math.min(cap - balance, cap - month);
    const first = Math.min(transfer, remaining);
    const excess = transfer - first;
    const sendBack = excess > 0 && !ok.checked;
    const amounts = sendBack ? [0, 0, transfer] : [first, excess, 0];
    parts.forEach((part, i) => { part.textContent = money(amounts[i]); });
    why.textContent = t.limit(money(remaining)) + (language === 'ja' || language === 'zh' ? '' : ' ')
      + (sendBack ? t.returned : excess === 0 ? t.within : t.split(money(excess)));
  }
  function load(values) {
    fields.forEach((field, i) => { field.value = fmt(values[i]); });
    ok.checked = Boolean(values[3]);
    calculate();
  }
  demos.forEach((values, i) => {
    const button = element(examples, 'button', t.demos[i], {type: 'button', 'data-demo': values.join(',')});
    button.addEventListener('click', () => load(values));
  });
  fields.forEach(field => {
    field.addEventListener('input', calculate);
    field.addEventListener('focus', () => field.select());
    field.addEventListener('blur', () => {
      const n = parse(field.value);
      if (Number.isSafeInteger(n)) field.value = fmt(n);
      calculate();
    });
  });
  ok.addEventListener('change', calculate);
  reset.addEventListener('click', () => load(initial));
  load(initial);
})();
