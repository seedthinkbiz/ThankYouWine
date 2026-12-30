// 땡큐와인 접수 API (Vercel Serverless Function, Node 18+)
// 폼(모임 견적·선물 문의·일반 문의·장바구니 주문 요청·모이면 할인 예약·선물세트 예약)을 받아 SUBMIT_WEBHOOK_URL(구글 앱스 스크립트 → 스프레드시트+메일)로 넘기고,
// RESEND_API_KEY + NOTIFY_EMAIL 이 있으면 이메일 알림도 보냅니다. 둘 다 없으면 503 → 사이트는 '복사해서 보내기' 안내로 전환.
const KINDS = { party: '모임·행사 와인 견적', gift: '기업·명절 선물 문의', ask: '일반 문의', order: '장바구니 주문 요청', gb: '모이면 할인 예약', giftset: '선물세트 예약' };
const GB_REACHED = '모이면 할인 달성 알림'; // 목표 병 수가 찬 순간에만 따로 한 번 더(메일 제목이 달라서 눈에 띄게)
const SB = 'https://bgkignhdshaclcgxrsbp.supabase.co';
const SB_KEY = 'sb_publishable_Ep0Axlpg3mvLQuA1a4BFzw_orvuNKob'; // 공개돼도 되는 키

// 장바구니 주문 요청(2026-11-30): 로그인한 손님이면 그 사람 토큰으로 Supabase 에 물어봐요.
// ty_prices 는 승인(연결)된 회원만 읽을 수 있어요. 준회원(가입만 하고 구매 기록 확인 전, 2026-12-27 도하)은
// ty_assoc_prices(회원 특가 +10%, 천원 올림)로 준회원가 합계를 계산해요. 비회원은 계산하지 않아요.
// 계산한 합계는 도하에게 가는 알림에만 넣고, 손님에게 돌려주지 않아요.
let SETS = {}; try { SETS = require('./_sets.json'); } catch (e) { SETS = {}; }
async function memberInfo(token, items) {
  const h = { apikey: SB_KEY, authorization: 'Bearer ' + token };
  const get = async (path) => { const r = await fetch(SB + path, { headers: h }); if (!r.ok) throw new Error('sb-' + r.status); return r.json(); };
  const u = await fetch(SB + '/auth/v1/user', { headers: h }).then(r => (r.ok ? r.json() : null));
  if (!u || !u.id) return null;
  const out = { email: u.email || '', linked: false, assoc: false, total: 0, priced: 0, missing: [], lines: {} };
  const link = await get('/rest/v1/ty_links?select=ref&user_id=eq.' + encodeURIComponent(u.id)).catch(() => []);
  out.linked = Array.isArray(link) && link.length > 0;
  if (!items.length) return out;
  let rows;
  if (out.linked) {
    const keys = items.map(it => '"' + it.k.replace(/"/g, '') + '"').join(',');
    rows = await get('/rest/v1/ty_prices?select=wine_key,price,list_price,bulk_qty,bulk_price,bulk_group&wine_key=in.(' + encodeURIComponent(keys) + ')').catch(() => []);
  } else {
    // 준회원(2026-12-27 도하): 회원 특가 +10%. 휴대폰 번호까지 남긴 회원만 값이 나와요(아니면 빈 목록)
    rows = await sbRpc('ty_assoc_prices', { p_keys: items.map(it => it.k) }, token).catch(() => []);
    out.assoc = Array.isArray(rows) && rows.length > 0;
    if (!out.assoc) return out;
  }
  const m = {}, lp = {}, R = {}; (rows || []).forEach(r => { m[r.wine_key] = +r.price || 0; lp[r.wine_key] = +r.list_price || 0; R[r.wine_key] = r; });
  out.sets = [];
  // 12병 이상 특가(2026-12-29 도하): 같은 와인(bulk_group 이 있으면 그 묶음끼리 섞어서) bulk_qty 병 이상이면 병당 bulk_price.
  // 장바구니(assets/members.js bulkCount)와 같은 계산. 2+1 행사 와인은 세지 않아요. 쿠폰은 이 와인에 안 붙어요(out.bulk).
  const hasBulk = (k) => { const r = R[k]; return r && +r.bulk_qty > 1 && +r.bulk_price > 0 && +r.bulk_price < m[k] && !((SETS[k] || 0) > 1); };
  const bg = (k) => (R[k].bulk_group ? 'g:' + R[k].bulk_group : 'w:' + k);
  const cnt = {}; items.forEach(it => { if (hasBulk(it.k)) cnt[bg(it.k)] = (cnt[bg(it.k)] || 0) + it.n; });
  out.bulk = {}; out.bulkNotes = [];
  items.forEach(it => {
    if (!m[it.k]) { out.missing.push(it.k); return; }
    out.priced++;
    // 2+1·1+1 행사 와인(12/17 도하): 세트 단위로 담은 병만 특가, 남는 병은 정가
    const b = SETS[it.k] || 0;
    if (b > 1) {
      const inSet = Math.floor(it.n / b) * b, rest = it.n - inSet;
      out.lines[it.k] = inSet * m[it.k] + rest * (lp[it.k] || m[it.k]); out.total += out.lines[it.k];
      if (rest) out.sets.push(`${rest}병은 ${b}병 단위가 아니라 정가`);
    } else if (hasBulk(it.k) && cnt[bg(it.k)] >= +R[it.k].bulk_qty) {
      out.bulk[it.k] = true;
      out.lines[it.k] = +R[it.k].bulk_price * it.n; out.total += out.lines[it.k];
      out.bulkNotes.push(`${R[it.k].bulk_qty}병 이상 특가 병당 ${(+R[it.k].bulk_price).toLocaleString('ko-KR')}원 적용(1병 특가 ${m[it.k].toLocaleString('ko-KR')}원)`);
    } else { out.lines[it.k] = m[it.k] * it.n; out.total += out.lines[it.k]; }
  });
  return out;
}
const MAX_FIELDS = 40, MAX_LEN = 2000;

// 주문 쿠폰(2026-12-23 도하, docs/supabase-coupons.sql): 결제는 사이트에서 안 받으니까, 쿠폰은 주문 요청에 붙여서 도하에게 알려요.
// 할인 금액은 승인 회원이라 모든 와인의 특가 합계가 계산될 때만 미리 적어요. 그 밖엔 '확인 연락 때 최종 금액에서' 빼도록 조건만 적어요.
const won = (n) => Number(n).toLocaleString('ko-KR') + '원';
const offOf = (c, total) => { const d = Math.floor(total * c.pct / 100 / 10) * 10; return c.max_off ? Math.min(d, c.max_off) : d; };
const couponRule = (c) => `${c.pct}% 할인${c.max_off ? `(최대 ${won(c.max_off)})` : ''}${c.min_total ? ` · ${won(c.min_total)} 이상 주문` : ''}${(c.exclude || []).length ? ' · 일부 품목 제외' : ''} · ${String(c.ends_on).slice(5).replace('-', '/').replace(/^0/, '')}까지`;
async function couponFor(raw, fields, memberLines, items) {
  const code = String(raw || '').toUpperCase().replace(/\s/g, '').slice(0, 20);
  if (!code) return null;
  const phone = String(fields['휴대폰'] || '').replace(/\D/g, '');
  let c;
  try { c = await sbRpc('ty_coupon_check', { p_code: code, p_phone: phone }, ''); }
  catch (e) { fields['쿠폰'] = `${code} · 서버에서 확인 못 함(직접 확인해 주세요)`; return null; }
  if (!c || !c.ok) {
    const why = { none: '없는 코드', early: '아직 시작 전', expired: '기간 끝남', used: '이 번호로 이미 사용함' }[c && c.reason] || '확인 실패';
    fields['쿠폰'] = `${code} · 적용 안 됨(${why})`;
    return null;
  }
  fields['쿠폰'] = `${c.code} ${c.title} · ${couponRule(c)}`;
  // 쿠폰 제외 와인(할인 뒤 마진 15% 미만, docs/supabase-coupons.sql)은 금액 계산에서 빼요
  const ex = new Set(Array.isArray(c.exclude) ? c.exclude : []);
  const exIn = items.filter(it => ex.has(it.k));
  const names = String(fields['와인'] || '').split('\n');   // 장바구니가 items 와 같은 순서로 보내요
  if (exIn.length) fields['쿠폰 제외 와인'] = exIn.map(it => (names[items.indexOf(it)] || it.k).replace(/ × \d+병$/, '')).join(', ') + ' · 이 와인은 쿠폰 할인에서 빼 주세요';
  const bulk = (memberLines && memberLines.__bulk) || {};   // 12병 이상 특가가 붙은 와인도 쿠폰에서 빼요(2026-12-29)
  const bIn = items.filter(it => bulk[it.k] && !ex.has(it.k));
  if (bIn.length) fields['쿠폰 제외(묶음 특가)'] = bIn.map(it => (names[items.indexOf(it)] || it.k).replace(/ × \d+병$/, '')).join(', ') + ' · 병 수 특가가 붙어 쿠폰 할인에서 빼요';
  const memberTotal = memberLines ? items.filter(it => !ex.has(it.k) && !bulk[it.k]).reduce((a, it) => a + (memberLines[it.k] || 0), 0) : null;
  c.base = memberTotal;
  if (memberTotal != null) {
    if (memberTotal < c.min_total) { fields['쿠폰 할인'] = `쿠폰 적용 와인 회원 특가 합계 ${won(memberTotal)}이 ${won(c.min_total)} 미만이라 아직 적용 안 됨`; c.discount = 0; }
    else { c.discount = offOf(c, memberTotal); fields['쿠폰 할인'] = `-${won(c.discount)} (쿠폰 적용 와인 ${won(memberTotal)} 기준)`; }
  } else {
    fields['쿠폰 할인'] = `최종 금액 확인 후 적용(제외 와인 빼고 ${won(c.min_total)} 이상이면 ${c.pct}%${c.max_off ? `, 최대 ${won(c.max_off)}` : ''})`;
  }
  return c;
}

// 도하에게 알림: SUBMIT_WEBHOOK_URL(구글 앱스 스크립트 → 시트+메일)과, 있으면 Resend 메일. 돌려주는 값: 보낸 길 수와 실패 목록.
async function notify(record) {
  const hook = process.env.SUBMIT_WEBHOOK_URL;
  const resendKey = process.env.RESEND_API_KEY, to = process.env.NOTIFY_EMAIL;
  const errors = [];
  if (hook) {
    try {
      const r = await fetch(hook, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(record), redirect: 'follow' });
      if (!r.ok) errors.push('webhook-' + r.status);
    } catch (e) { errors.push('webhook-fail'); }
  }
  if (resendKey && to) {
    const lines = Object.entries(record.fields).map(([k, v]) => `${k}: ${v}`).join('\n');
    try {
      const r = await fetch('https://api.resend.com/emails', {
        method: 'POST',
        headers: { 'content-type': 'application/json', authorization: 'Bearer ' + resendKey },
        body: JSON.stringify({
          from: process.env.NOTIFY_FROM || 'Thank You Wine <onboarding@resend.dev>',
          to: [to],
          subject: `[땡큐와인] ${record.fields['주문 경로'] ? record.fields['주문 경로'] + ' ' : ''}${record.kindLabel} 접수${record.fields['이름'] ? ' · ' + record.fields['이름'] : ''}`,
          text: `${record.kindLabel}\n접수 ${record.receivedAt}\n\n${lines}\n\n(페이지 ${record.page})`,
        }),
      });
      if (!r.ok) errors.push('mail-' + r.status);
    } catch (e) { errors.push('mail-fail'); }
  }
  return { configured: !!hook || !!(resendKey && to), sent: (hook ? 1 : 0) + (resendKey && to ? 1 : 0), errors };
}
const meta = (req, body) => ({
  receivedAt: new Date().toISOString(),
  page: String(body.page || '').slice(0, 200),
  ua: String(req.headers['user-agent'] || '').slice(0, 200),
  ip: String(req.headers['x-forwarded-for'] || '').split(',')[0].trim(),
});
const bearer = (req) => String(req.headers.authorization || '').replace(/^Bearer\s+/i, '');
const fmtPhone = (s) => { const d = String(s || '').replace(/\D/g, ''); return d.length === 11 ? `${d.slice(0, 3)}-${d.slice(3, 7)}-${d.slice(7)}` : d.length === 10 ? `${d.slice(0, 3)}-${d.slice(3, 6)}-${d.slice(6)}` : d; };

// '모이면 할인' 예약(2026-12-04 도하): 수입사 할인은 6병·12병 이상 같은 수량 조건이 많아서, 예약을 먼저 받고 목표 병 수가 모이면 할인가로 발주해요.
// 예약·변경·취소는 Supabase 함수(docs/supabase-groupbuy.sql)가 저장하고 병 수를 세요. 여기서는 그 함수를 부르고 도하에게 알림만 보내요.
// 결제는 받지 않아요. 로그인한 손님이면 그 사람 토큰을 그대로 넘겨서(본인 예약 변경·취소, 회원 특가 확인) 써요.
async function sbRpc(name, args, token) {
  const call = (t) => fetch(SB + '/rest/v1/rpc/' + name, {
    method: 'POST',
    headers: { apikey: SB_KEY, 'content-type': 'application/json', ...(t ? { authorization: 'Bearer ' + t } : {}) },
    body: JSON.stringify(args),
  });
  let r = await call(token);
  if (r.status === 401 && token) r = await call(''); // 로그인이 풀렸으면 비회원으로 한 번 더
  if (!r.ok) throw new Error('sb-' + r.status);
  return r.json();
}
async function handleGroupBuy(req, res, body) {
  const cancel = body.action === 'cancel';
  const gb = String(body.gb || '');
  if (!/^[a-z0-9][a-z0-9-]{2,39}$/.test(gb)) { res.status(400).json({ ok: false, reason: 'gb' }); return; }
  const secret = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(String(body.secret || '')) ? String(body.secret) : null;
  const token = bearer(req);
  const qty = parseInt(body.qty, 10) || 0;
  const note = String(body.note || '').replace(/\s+$/g, '').slice(0, 300);
  let out;
  try {
    out = cancel
      ? await sbRpc('ty_gb_cancel', { p_gb: gb, p_secret: secret }, token)
      : await sbRpc('ty_gb_reserve', { p_gb: gb, p_name: String(body.name || '').slice(0, 80), p_phone: String(body.phone || '').slice(0, 30), p_qty: qty, p_note: note, p_secret: secret }, token);
  } catch (e) { res.status(502).json({ ok: false, reason: 'server' }); return; }
  // 규칙에 걸린 예약(마감·중복·번호 오류 등)은 손님 화면이 이유를 보여 줘요. 저장되지 않았으니 알림도 없어요.
  if (!out || !out.ok) { res.status(200).json({ ok: false, reason: String((out && out.reason) || 'server') }); return; }

  const reached = !cancel && out.before < out.goal && out.total >= out.goal;
  const left = out.goal - out.total;
  const progress = `${out.total}/${out.goal}병 · ${out.people}명` + (reached ? ' · 목표 달성! 발주할 때예요' : left > 0 ? ` · ${left}병 남음` : ' · 목표 넘음');
  const fields = {};
  if (cancel) {
    Object.assign(fields, { '구분': '예약 취소', '진행': progress, '와인': out.title, '이름': out.name, '휴대폰': fmtPhone(out.phone), '병 수': `${out.qty}병 취소` });
  } else {
    Object.assign(fields, { '구분': out.kind === 'change' ? `예약 변경 (${out.prev}병 → ${out.qty}병)` : '새 예약', '진행': progress, '와인': out.title, '이름': out.name, '휴대폰': fmtPhone(body.phone), '병 수': `${out.qty}병` });
    if (note) fields['남기실 말'] = note;
    let who = '비회원';
    if (token) {
      try {
        const mi = await memberInfo(token, [{ k: String(out.wine_key || ''), n: out.qty }]);
        if (mi) {
          who = (mi.linked ? '회원' : '준회원') + (mi.email ? ' ' + mi.email : '');
          if ((mi.linked || mi.assoc) && mi.priced) fields[mi.linked ? '회원 특가' : '준회원가(특가+10%)'] = `${(mi.total / out.qty).toLocaleString('ko-KR')}원 × ${out.qty}병 = ${mi.total.toLocaleString('ko-KR')}원`;
        }
      } catch (e) { who = '로그인 확인 실패'; }
    }
    fields['회원'] = who;
  }
  fields['예약자 보기'] = 'https://thankyouwine.com/admin/#gb';
  const m = meta(req, body);
  const jobs = [notify({ kind: 'gb', kindLabel: KINDS.gb, fields, ...m })];
  if (reached) jobs.push(notify({ kind: 'gb-reached', kindLabel: GB_REACHED, ...m,
    fields: { '와인': out.title, '진행': `${out.total}/${out.goal}병 · ${out.people}명`, '할 일': '목표 병 수가 모였어요. 예약하신 분들께 확인 연락을 드리고 수입사에 발주해 주세요.', '예약자 보기': 'https://thankyouwine.com/admin/#gb' } }));
  await Promise.all(jobs).catch(() => {}); // 알림이 실패해도 예약은 이미 저장돼 있어요(관리자 화면에서 보여요)
  res.status(200).json(cancel
    ? { ok: true, action: 'cancel', total: out.total, goal: out.goal, people: out.people }
    : { ok: true, action: 'reserve', kind: out.kind, qty: out.qty, total: out.total, goal: out.goal, people: out.people, secret: out.secret, reached });
}

module.exports = async (req, res) => {
  res.setHeader('cache-control', 'no-store');
  if (req.method !== 'POST') { res.status(405).json({ ok: false, reason: 'method' }); return; }

  let body = req.body;
  if (typeof body === 'string') { try { body = JSON.parse(body); } catch { body = null; } }
  if (!body || typeof body !== 'object') { res.status(400).json({ ok: false, reason: 'bad-json' }); return; }

  const kind = String(body.kind || '');
  if (!KINDS[kind]) { res.status(400).json({ ok: false, reason: 'kind' }); return; }
  if (body.website) { res.status(200).json({ ok: true }); return; } // 봇이 채우는 숨은 칸: 조용히 무시
  if (kind === 'gb') { await handleGroupBuy(req, res, body); return; }

  const fields = {};
  const src = body.fields && typeof body.fields === 'object' ? body.fields : {};
  for (const [k, v] of Object.entries(src).slice(0, MAX_FIELDS)) {
    const key = String(k).slice(0, 60), val = String(v ?? '').replace(/\s+$/g, '').slice(0, MAX_LEN);
    if (key && val) fields[key] = val;
  }
  if (!Object.keys(fields).length) { res.status(400).json({ ok: false, reason: 'empty' }); return; }

  let coupon = null, memberLines = null, items = [];
  if (kind === 'order') {
    items = (Array.isArray(body.items) ? body.items : []).slice(0, 60)
      .map(it => ({ k: String((it && it.k) || '').slice(0, 80), n: Math.max(1, Math.min(99, parseInt(it && it.n, 10) || 1)) }))
      .filter(it => it.k);
    if (!items.length || !fields['휴대폰']) { res.status(400).json({ ok: false, reason: 'empty' }); return; }
    const token = bearer(req);
    let who = '비회원';
    if (token) {
      try {
        const mi = await memberInfo(token, items);
        if (mi) {
          who = (mi.linked ? '회원' : '준회원') + (mi.email ? ' ' + mi.email : '');
          if ((mi.linked || mi.assoc) && mi.priced && !mi.missing.length) memberLines = Object.assign({ __bulk: mi.bulk || {} }, mi.lines);
          if ((mi.linked || mi.assoc) && mi.priced) fields[mi.linked ? '회원 특가 합계' : '준회원가 합계(특가+10%)'] = mi.total.toLocaleString('ko-KR') + '원' + (mi.missing.length ? ` (${mi.priced}종, 가격 없는 ${mi.missing.length}종 제외)` : '') + (mi.sets && mi.sets.length ? ` · 2+1 행사: ${mi.sets.join(', ')}` : '') + (mi.bulkNotes && mi.bulkNotes.length ? ` · 묶음 특가: ${mi.bulkNotes.length}종(${mi.bulkNotes[0]}${mi.bulkNotes.length > 1 ? ' 등' : ''})` : '');
        }
      } catch (e) { who = '로그인 확인 실패'; }
    }
    fields['회원'] = who;
    coupon = await couponFor(body.coupon, fields, memberLines, items);
  }

  const record = { kind, kindLabel: KINDS[kind], fields, ...meta(req, body) };
  const n = await notify(record);
  if (!n.configured) { res.status(503).json({ ok: false, reason: 'not-configured' }); return; }
  if (n.errors.length >= n.sent) { res.status(502).json({ ok: false, reason: n.errors.join(',') }); return; }
  // 쿠폰 사용 기록은 주문 요청이 도하에게 전달된 뒤에만 남겨요(전달이 안 되면 손님이 문자로 다시 보내니까 쿠폰이 날아가지 않게)
  if (coupon && coupon.ok) {
    await sbRpc('ty_coupon_use', { p_code: coupon.code, p_phone: String(fields['휴대폰'] || '').replace(/\D/g, ''), p_name: fields['이름'] || '',
      p_wines: fields['와인'] || '', p_member_total: coupon.base, p_discount: coupon.discount }, bearer(req)).catch(() => null);
  }
  res.status(200).json({ ok: true });
};
