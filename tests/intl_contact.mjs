// Exercise the real Pages Function with a closed transport. No secrets or network.
import assert from 'node:assert/strict';
import { onRequestPost } from '../functions/api/contact.js';

const errorLog = [];
console.error = (...args) => errorLog.push(args.join(' '));
const domain='https://lawnoah.com';
const target='info@lawnoah.com';
const synth='synthetic@example.invalid';
const config = { RESEND_API_KEY:'synthetic-test-key', NOAH_METRICS:{writeDataPoint(){ throw new Error('no measurement'); }} };
const challenge = {TURNSTILE_ENABLED:'true', TURNSTILE_SECRET_KEY:'fake-secret'};
let total=0, sent=0, checks=0, held=0;
for (const [lang,category] of Object.entries({ko:"민사",en:"Civil",ja:"相続",de:"Verträge", "zh-CN":"商事纠纷"})) {
  const valid = {lang, name:'Test 人物', email:synth, matter:category,
    message:'QA ONLY – テスト 합성 테스트 测试', startedAt:Date.now()-10000,
    website:'',consentPrivacy:true,consentTransfer:true,organization:'DEMO_CO',
    country:'XX',position:'SYNTHETIC',unexpected:'NEVER_COPY'};
  async function run(label, change, status, deliveries=0, options={}) {
    const calls=[];
    const env = {...config,...options.env};
    let counter=0;
    env.NOAH_METRICS={writeDataPoint(){ counter++; }};
    globalThis.fetch=async (url, opt)=>{
      calls.push({url, ...opt});
      if(url==='https://challenges.cloudflare.com/turnstile/v0/siteverify') {
        checks++;
        return Response.json({success:opt.body.get('response')==='fake-pass'});
      }
      if (url!=='https://api.resend.com/emails') throw new Error("Unexpected network request");
      if(options.throw) throw new Error(synth);
      return Response.json({}, {status: options.mailStatus || 200});
    };
    const ctx=lang+' '+label;
    const request = new Request(domain+'/api/contact',{method:'POST', headers:{
      'content-type':options.type||'application/json;charset=utf-8', Origin:options.origin||domain,
      ...(options.referer ? {Referer:domain+options.referer} : {}),
      'CF-Connecting-IP':'192.0.2.10'},
      body:options.raw||JSON.stringify({...valid,...change})});
    const result = await onRequestPost({request,env});
    const output = await result.text();
    assert.equal(result.status,status,ctx);
    assert.equal(result.headers.get('Cache-Control'),'no-store');
    assert.equal(output.includes(synth),false);
    assert.equal(JSON.parse(output).ok===true,status===200,ctx);
    assert.equal(counter,0);
    const mails=calls.filter(c=>c.url==='https://api.resend.com/emails');
    assert.equal(mails.length,deliveries,ctx);
    assert.equal(calls.length,deliveries+(options.verified?1:0),ctx);
    if(options.verified) {
      const params=calls[0].body;
      assert.equal(params.get('remoteip'),'192.0.2.10');
      assert.equal(params.get('secret'),challenge.TURNSTILE_SECRET_KEY);
      assert.equal(params.get('response'),change.turnstileToken);
    }
    for(const mail of mails) {
      const body=JSON.parse(mail.body);
      assert.equal(mail.method,'POST');
      assert.equal(mail.headers.Authorization,'Bearer '+config.RESEND_API_KEY);
      assert.equal(body.to,target);
      assert.equal(body.from,'Law Office Noah <'+target+'>');
      assert.equal(body.reply_to,synth);
      assert.deepEqual(Object.keys(body).sort(),['from','reply_to','subject','text','to']);
      for(const text of [valid.name,category,valid.message,synth]) {
        assert.ok(body.text.includes(text),ctx);
        assert.ok(!body.subject.includes(text));
      }
      if(!['ko','en'].includes(lang)) assert.ok(body.subject.includes(lang.toUpperCase()));
      assert.equal(body.text.includes('DEMO_CO'),lang==='en');
      assert.doesNotMatch(mail.body,/192\.0\.2\.10|NEVER_COPY|fake-pass|fake-secret|turnstileToken|startedAt|consentTransfer/);
      if(status===200)sent++;
    }
    total++;
  }
  if (!['ko','en'].includes(lang)) {
    // Even with valid consent and a challenge token, no external fetch is allowed.
    const path = '/'+lang.toLowerCase()+'/contact';
    const blocked = async (label, change, options={}) => {
      await run(label,change,403,0,{env:{NOAH_MEASURE_ENABLED:'true'},...options});
      held++;
    };
    await blocked('phone-only',{});
    await blocked('lowercase',{lang:lang.toLowerCase()});
    await blocked('uppercase',{lang:lang.toUpperCase()});
    await blocked('challenge',{turnstileToken:'fake-pass'},{env:challenge});
    await blocked('stale form',{lang:'ko'},{referer:path});
    await blocked('stale form en',{lang:'en'},{referer:path+'.html'});
    await blocked('missing language',{lang:undefined});
    await blocked('spoofed language',{lang:['ko']});
    await blocked('hidden field',{website:'bot.invalid'});
    continue;
  }
  await run('original path',{},200,1,{referer:lang==='ko'?'/contact':'/en/contact'});
  await run('normal',{},200,1);
  for(const field of ['consentPrivacy','consentTransfer']) {
    for(const bad of [false,'true',undefined]) await run(field,{[field]:bad},400);
  }
  await run('honeypot',{website:'bot.invalid'},200);
  for (const startedAt of [0,Date.now()+60000,Date.now()-7300000,'invalid']) await run('elapsed',{startedAt},400);
  await run('wrong origin',{},403,0,{origin:'https://qa.invalid'});
  await run('non-json',{},415,0,{type:'application/x-www-form-urlencoded'});
  await run('malformed',{},400,0,{raw:'{"email":"'+synth});
  await run('short',{message:'?'},400);
  await run('invalid email',{email:'example'},400);
  await run('missing category',{matter:''},400);
  await run('missing name',{name:''},400);
  await run('missing key',{},503,0,{env:{RESEND_API_KEY:''}});
  await run('disabled',{},200,1,{env:{TURNSTILE_SECRET_KEY:'fake'}});
  await run('secret missing',{},503,0,{env:{TURNSTILE_ENABLED:'1'}});
  await run('token missing',{},403,0,{env:challenge});
  await run('rejected',{turnstileToken:'fake-deny'},403,0,{env:challenge,verified:true});
  await run('passed',{turnstileToken:'fake-pass'},200,1,{env:challenge,verified:true});
  await run('upstream rejected',{},502,1,{mailStatus:429});
  await run('upstream unavailable',{},500,1,{throw:true});
}
assert.doesNotMatch(JSON.stringify(errorLog),/synthetic|QA ONLY|Test 人物/);
console.log(JSON.stringify({tests:total,languages:5,heldBeforeNetwork:held,mockAccepted:sent,mockTurnstile:checks,externalRequests:0,metrics:0}));
