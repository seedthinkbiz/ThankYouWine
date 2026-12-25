// 땡큐와인 주간 뉴스레터 보내기 (Vercel Serverless Function, 2026-12-22)
// 관리자 화면(/admin/) '뉴스레터'에서 로그인한 관리자가 누를 때만 동작해요.
//  1) 브라우저가 보낸 로그인 토큰으로 Supabase 에 '관리자 맞나요?'(is_admin)를 물어요. 아니면 거절.
//  2) test: 관리자 본인 이메일로 한 통만 보내요.
//     아니면: 받는 사람 목록(ty_newsletter, 그만 받기 안 한 사람)을 offset 부터 BATCH 명씩 읽어 한 사람씩 보내요.
//     화면이 next 가 없어질 때까지 다시 불러요(Vercel 함수 시간 제한 때문에 나눠 보내요).
//  3) 메일은 지메일(GMAIL_USER·GMAIL_APP_PASSWORD 환경변수)로, 보내는 이름은 '땡큐와인'.
// 광고성 정보 규칙(정보통신망법 제50조): 제목 앞 '(광고)', 본문 끝에 보낸 곳·연락처·수신거부 링크,
// 수신 동의 날짜, 밤 9시~아침 8시(한국 시간)엔 손님에게 보내지 않아요.
const nodemailer = require('nodemailer');

const SB = 'https://bgkignhdshaclcgxrsbp.supabase.co';
const KEY = 'sb_publishable_Ep0Axlpg3mvLQuA1a4BFzw_orvuNKob'; // 공개돼도 되는 키
const SITE = 'https://thankyouwine.com';
const BATCH = 15;
const FOOT = {
  owner: '한낮의밤(땡큐와인)', ceo: '이도하', address: '서울 성동구 성덕정길 109 2층',
  phone: '010-8078-7493', email: 'info@thankyouwine.com',
};

const clip = (s, n) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const kstHour = () => (new Date().getUTCHours() + 9) % 24;
const isNight = () => { const h = kstHour(); return h >= 21 || h < 8; };
const kdate = t => { const d = new Date(new Date(t).getTime() + 9 * 3600e3); return `${d.getUTCFullYear()}년 ${d.getUTCMonth() + 1}월 ${d.getUTCDate()}일`; };

async function sb(path, token, opt = {}) {
  const r = await fetch(SB + path, {
    ...opt,
    headers: { apikey: KEY, authorization: 'Bearer ' + token, 'content-type': 'application/json', ...(opt.headers || {}) },
  });
  const text = await r.text();
  let data = null; try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!r.ok) throw new Error(`supabase ${r.status} ${typeof data === 'string' ? data : JSON.stringify(data)}`.slice(0, 300));
  return data;
}

// 손님이 받는 메일 전체 모양. body 는 관리자 화면이 만든 본문(HTML)이에요.
function page(body, { unsub, agreed }) {
  return `<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>땡큐와인 뉴스레터</title></head>
<body style="margin:0;padding:0;background:#f6f2f3">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f6f2f3"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#ffffff;border-radius:14px;font-family:'Apple SD Gothic Neo','Malgun Gothic',sans-serif;color:#1a1316;line-height:1.7">
<tr><td style="padding:28px 28px 8px"><a href="${SITE}/?utm_source=newsletter" style="text-decoration:none;color:#7a1f33;font-size:20px;font-weight:700">땡큐와인</a><span style="color:#6e6367;font-size:13px"> · 이번 주 와인 소식</span></td></tr>
<tr><td style="padding:8px 28px 28px;font-size:15px">${body}</td></tr>
<tr><td style="padding:20px 28px 28px;border-top:1px solid #eee;font-size:12px;color:#6e6367;line-height:1.7">
이 메일은 ${esc(agreed)}에 땡큐와인 뉴스레터(광고성 정보) 받기에 동의하신 분께 보내 드려요.<br>
더 받지 않으려면 <a href="${unsub}" style="color:#7a1f33">수신거부</a>를 눌러 주세요. 누르면 바로 멈춰요.<br>
보낸 곳: ${esc(FOOT.owner)} · 대표 ${esc(FOOT.ceo)} · ${esc(FOOT.address)} · ${esc(FOOT.phone)} · ${esc(FOOT.email)}<br>
지나친 음주는 건강에 해롭습니다. 땡큐와인은 만 19세 이상만 이용할 수 있어요.
</td></tr></table></td></tr></table></body></html>`;
}
function textOf(html) {
  return String(html).replace(/<a [^>]*href="([^"]+)"[^>]*>(.*?)<\/a>/gi, '$2 ($1)').replace(/<br\s*\/?>/gi, '\n').replace(/<\/(p|h\d|li|tr|div)>/gi, '\n')
    .replace(/<[^>]+>/g, '').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'")
    .replace(/[ \t]+/g, ' ').replace(/\n\s*\n\s*\n+/g, '\n\n').trim();
}

module.exports = async (req, res) => {
  res.setHeader('cache-control', 'no-store');
  if (req.method !== 'POST') { res.status(405).json({ ok: false, reason: 'method' }); return; }
  const token = String(req.headers.authorization || '').replace(/^Bearer\s+/i, '');
  if (!token) { res.status(401).json({ ok: false, reason: 'login' }); return; }
  let b = req.body;
  if (typeof b === 'string') { try { b = JSON.parse(b); } catch { b = null; } }
  if (!b || typeof b !== 'object') { res.status(400).json({ ok: false, reason: 'bad-json' }); return; }

  const subject = clip(b.subject, 80), body = String(b.html || '').slice(0, 200000);
  if (!subject) { res.status(400).json({ ok: false, reason: 'subject' }); return; }
  if (!body.trim()) { res.status(400).json({ ok: false, reason: 'body' }); return; }
  const test = !!b.test, offset = Math.max(0, parseInt(b.offset, 10) || 0);
  if (!process.env.GMAIL_USER || !process.env.GMAIL_APP_PASSWORD) { res.status(500).json({ ok: false, reason: 'no-mailer' }); return; }

  try {
    const ok = await sb('/rest/v1/rpc/is_admin', token, { method: 'POST', body: '{}' });
    if (ok !== true) { res.status(403).json({ ok: false, reason: 'not-admin' }); return; }
    if (!test && isNight()) { res.status(400).json({ ok: false, reason: 'night' }); return; }

    const tx = nodemailer.createTransport({ service: 'gmail', auth: { user: process.env.GMAIL_USER, pass: process.env.GMAIL_APP_PASSWORD } });
    const mail = (to, unsub, agreed) => {
      const html = page(body, { unsub, agreed });
      return {
        from: { name: '땡큐와인', address: process.env.GMAIL_USER }, replyTo: FOOT.email, to,
        subject: '(광고) ' + subject, html, text: textOf(html),
        headers: { 'List-Unsubscribe': `<${unsub}>` },
      };
    };

    if (test) {
      const me = await sb('/auth/v1/user', token);
      const to = me && me.email;
      if (!to) { res.status(400).json({ ok: false, reason: 'no-email' }); return; }
      await tx.sendMail(mail(to, SITE + '/newsletter/?unsub=test', kdate(Date.now())));
      res.status(200).json({ ok: true, test: true, sent: 1, failed: 0, to });
      return;
    }

    const rows = await sb(`/rest/v1/ty_newsletter?select=email,token,agreed_at&unsub_at=is.null&order=email.asc&offset=${offset}&limit=${BATCH}`, token);
    let sent = 0; const failed = [];
    for (const r of rows || []) {
      try { await tx.sendMail(mail(r.email, `${SITE}/newsletter/?unsub=${r.token}`, kdate(r.agreed_at))); sent++; }
      catch (e) { failed.push(r.email); }
    }
    const done = !rows || rows.length < BATCH;
    res.status(200).json({ ok: true, sent, failed: failed.length, failedTo: failed, next: done ? null : offset + BATCH });
  } catch (e) {
    const m = String(e && (e.responseCode || e.code || e.message) || 'fail');
    res.status(502).json({ ok: false, reason: /EAUTH|535/.test(m) ? 'mail-auth' : 'fail', detail: m.slice(0, 200) });
  }
};
