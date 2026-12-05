/* 땡큐와인 '모이면 할인' 예약 공동구매 (2026-12-04 도하, 12/5 '모이면 발주'에서 이름 바꿈)
   - 수입사 할인은 6병·12병 이상 같은 수량 조건이 많아서, 예약을 먼저 받고 목표 병 수가 모이면 할인가로 발주해요. 결제는 받지 않아요.
   - 모으는 와인과 병 수는 Supabase 함수 ty_gb_list 로 받아요(이름·번호는 나오지 않아요).
     예약·변경·취소는 /api/submit(kind=gb)이 Supabase 함수(ty_gb_reserve·ty_gb_cancel)로 저장하고 도하에게 알림을 보내요. (docs/supabase-groupbuy.sql)
   - 예약을 바꾸거나 취소하려면 예약할 때 받은 비밀값이 필요해요. 이 브라우저에만 둬요(ty-gb). 로그인한 채 예약했으면 같은 계정으로도 돼요.
   - 그리는 곳: /together/(와인 카드·예약 창), 홈 첫 화면(띠), 와인 목록·와인 페이지('모으는 중' 한 줄)
   - 특가 숫자는 여기 없어요. 승인된 회원만 members.js 의 fillPrices 가 ty_prices 에서 받아 채워요. */
(function(){
  'use strict';
  const SB='https://bgkignhdshaclcgxrsbp.supabase.co', KEY='sb_publishable_Ep0Axlpg3mvLQuA1a4BFzw_orvuNKob';
  const $=(s,r)=>(r||document).querySelector(s);
  const $$=(s,r)=>[...(r||document).querySelectorAll(s)];
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const root=document.documentElement, REL=root.dataset.rel||'', PAGE=root.hasAttribute('data-preview')?'index.html':'';
  const PHONE=(window.TYW&&window.TYW.phone)||'010-8078-7493';
  const listEl=$('[data-gb-list]'), homeEl=$('[data-gb-home]'), wlist=$('#wlist'), wdetail=$('.wdetail[data-key]');
  if(!listEl&&!homeEl&&!wlist&&!wdetail) return;

  const won=n=>Number(n).toLocaleString('ko-KR')+'원';
  const digits=s=>String(s||'').replace(/\D/g,'');
  const fmtPhone=s=>{const d=digits(s);return d.length===11?`${d.slice(0,3)}-${d.slice(3,7)}-${d.slice(7)}`:d.length===10?`${d.slice(0,3)}-${d.slice(3,6)}-${d.slice(6)}`:String(s||'').trim()};
  const UUID=/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
  const safePath=p=>(/^[A-Za-z0-9_\-./%?=&~]+$/.test(p||'')&&!/^\/|\/\/|\.\./.test(p))?p:'';   // 사이트 안 경로만
  const STORE='ty-gb';
  const store={get(){try{const v=JSON.parse(localStorage.getItem(STORE)||'{}');return v&&typeof v==='object'&&!Array.isArray(v)?v:{}}catch(e){return{}}},
    set(v){try{localStorage.setItem(STORE,JSON.stringify(v))}catch(e){}}};
  const M=()=>window.TYMembers||null;
  async function token(){   // 로그인해 있으면 그 계정으로(같은 계정으로 한 예약을 다른 기기에서도 바꿀 수 있게)
    try{ const c=M()&&M().client; if(c){ const {data}=await c.auth.getSession(); return (data&&data.session&&data.session.access_token)||''; } }catch(e){}
    try{ const s=JSON.parse(localStorage.getItem('sb-bgkignhdshaclcgxrsbp-auth-token')||'null');
      if(s&&s.access_token&&(!s.expires_at||s.expires_at*1000>Date.now()+60000)) return s.access_token; }catch(e){}
    return '';
  }
  async function rpc(name,args,auth){
    const h={apikey:KEY,'content-type':'application/json'};
    const t=auth?await token():''; if(t) h.authorization='Bearer '+t;
    const call=()=>fetch(SB+'/rest/v1/rpc/'+name,{method:'POST',headers:h,body:JSON.stringify(args||{})});
    let r=await call();
    if(r.status===401&&t){ delete h.authorization; r=await call(); }
    if(!r.ok){ const e=new Error('rpc '+name+' '+r.status); e.status=r.status; throw e; }
    const x=await r.text(); return x?JSON.parse(x):null;
  }
  /* 날짜는 한국 날짜로 */
  const kstToday=()=>new Date(Date.now()+9*3600e3).toISOString().slice(0,10);
  const dayDiff=(a,b)=>Math.round((Date.parse(a+'T00:00:00Z')-Date.parse(b+'T00:00:00Z'))/864e5);
  const kday=iso=>{const [y,m,d]=String(iso).split('-').map(Number);return `${m}월 ${d}일(${'일월화수목금토'[new Date(Date.UTC(y,m-1,d)).getUTCDay()]})`};

  /* 상태: open(예약 받는 중) · reached(목표 달성, 발주 전이라 예약은 계속 받음) · ended(마감일 지남) · ordered(발주) · arrived(입고) */
  const stateOf=g=>g.status==='ordered'?'ordered':g.status==='arrived'?'arrived':!g.open?'ended':(g.reserved>=g.goal?'reached':'open');
  const live=g=>{const s=stateOf(g);return s==='open'||s==='reached'};
  let ROUNDS=[], MINE={}, lastSig='', loading=false, firstDone=false;

  async function loadMine(){
    const st=store.get(), ids=new Set(ROUNDS.map(g=>g.id));
    const secrets=Object.entries(st).filter(([id,v])=>ids.has(id)&&v&&UUID.test(v.s||'')).map(([,v])=>v.s);
    const local=()=>{const m={}; Object.entries(st).forEach(([id,v])=>{ if(ids.has(id)&&v&&UUID.test(v.s||'')) m[id]={gb_id:id,qty:+v.n||0,name:'',phone:'',note:'',secret:v.s}; }); return m;};
    if(!secrets.length&&!(await token())){ MINE={}; return; }
    try{
      const rows=await rpc('ty_gb_mine',{p_secrets:secrets},true);
      const m={}; (rows||[]).forEach(r=>{ if(r&&r.gb_id&&!m[r.gb_id]) m[r.gb_id]=r; });
      MINE=m;
      /* 서버에 없는 예약(취소됐거나 지워진 것)은 이 기기 기록에서도 지우고, 같은 로그인으로 다른 기기에서 한 예약은 받아 둬요 */
      let ch=false;
      ids.forEach(id=>{ const r=m[id];
        if(r){ if(!st[id]||st[id].s!==r.secret||st[id].n!==r.qty){ st[id]={s:r.secret,n:r.qty}; ch=true; } }
        else if(st[id]){ delete st[id]; ch=true; } });
      if(ch) store.set(st);
    }catch(e){ MINE=local(); }   // 잠깐 못 읽으면 이 기기 기록으로 보여 줘요
  }
  async function load(){
    if(loading) return; loading=true;
    try{
      let rows;
      try{ rows=await rpc('ty_gb_list',{}); }
      catch(e){ if(e.status===404) rows=[]; else throw e; }
      ROUNDS=Array.isArray(rows)?rows:[];
      if(listEl) await loadMine();
      paint();
    }catch(e){ if(listEl&&!firstDone) showError(); }
    finally{ loading=false; }
  }
  function paint(){
    firstDone=true;
    if(homeEl) paintHome();
    if(wlist||wdetail) paintLines();
    if(listEl) paintList();
  }

  /* ---------- 홈 첫 화면: 지금 모으는 와인 띠(마감이 가장 가까운 하나 + 여럿이면 '모두 보기') ---------- */
  function paintHome(){
    const L=ROUNDS.filter(live);
    homeEl.innerHTML=L.slice(0,1).map(g=>{ const left=g.goal-g.reserved;
      const parts=left<=0?[`목표 ${g.goal}병이 모였어요`,'발주 전까지 예약할 수 있어요']:g.reserved>0?[`${g.reserved}/${g.goal}병 모였어요`,`${left}병 더 모이면 할인받아요`]:[`${g.goal}병이 모이면 할인받아요`];
      if(g.closes_on) parts.push(`${kday(g.closes_on)}까지`);
      /* 한 마디씩 묶어서('12월 9일(수)까지'가 중간에서 끊기지 않게), 사이 점은 CSS(.gbdots)가 그려요. 줄 맨 앞·맨 끝에는 점이 남지 않아요 */
      const sub=parts.map(t=>`<i>${esc(t)}</i>`).join('');
      return `<a class="eventbar" href="${REL}together/${PAGE}#g-${esc(g.id)}"><span class="ev-k">모이면 할인</span><span class="ev-t"><b>${esc(g.title)}</b><span class="gbdots"><span>${sub}</span></span></span><span class="ev-c">예약하기 →</span></a>`; }).join('')
      +(L.length>1?`<a class="textlink gbmore" href="${REL}together/${PAGE}">지금 모으는 와인 ${L.length}종 모두 보기 →</a>`:'');
  }

  /* ---------- 와인 목록·와인 페이지: 이 와인을 모으는 중이면 한 줄 ---------- */
  function paintLines(){
    $$('[data-gb-line]').forEach(el=>el.remove());
    const by={}; ROUNDS.filter(live).forEach(g=>{ if(!by[g.wine_key]) by[g.wine_key]=g; });
    const line=g=>{ const p=document.createElement('p'); p.className='wgb'; p.setAttribute('data-gb-line','');
      p.innerHTML=`<a href="${REL}together/${PAGE}#g-${esc(g.id)}"><b>모이면 할인</b><span>${+g.reserved>0?`${+g.reserved}/${+g.goal}병 모였어요`:`${+g.goal}병이 모이면 할인받아요`}</span><i>예약하기 →</i></a>`; return p; };
    if(wdetail){ const g=by[wdetail.dataset.key], acts=$('.wbody .wacts',wdetail); if(g&&acts) acts.before(line(g)); }
    if(wlist) Object.values(by).forEach(g=>{ const li=$('.wine[data-key="'+String(g.wine_key).replace(/[^\w-]/g,'')+'"]',wlist), acts=li&&$('.wacts',li); if(acts) acts.before(line(g)); });
  }

  if(!listEl){ load(); return; }

  /* ================= /together/ ================= */
  const emptyEl=$('[data-gb-empty]'), errEl=$('[data-gb-error]'), footEl=$('[data-gb-foot]');
  const dlg=$('#gb-dlg'), form=$('[data-gb-form]',dlg), doneEl=$('[data-gb-done]',dlg), msgEl=$('[data-gb-msg]',dlg);
  const HERE=location.origin+location.pathname;
  const MARK=$('.logo .mark')?$('.logo .mark').outerHTML:'';
  const BADGE={open:'<span class="wbadge order">예약 받는 중</span>',reached:'<span class="wbadge now">목표 달성</span>',ended:'<span class="wbadge">예약 마감</span>',
    ordered:'<span class="wbadge now">발주 완료</span>',arrived:'<span class="wbadge now">입고 완료</span>'};

  function priceHtml(g){
    const lp=+g.list_price||0;
    /* 회원 특가가 등록된 와인: 와인 카드와 같은 자리(정가 + 로그인하고 특가 보기 → 승인 회원에겐 특가) */
    if(g.special) return `<p class="wprice locked" data-price="${esc(g.wine_key)}" data-price-hash="#g-${esc(g.id)}">${lp?`<s class="wlist">정가 ${won(lp)}</s> `:''}<a class="wlock" href="${REL}login/${PAGE}" data-price-login>로그인하고 특가 보기</a></p>`;
    return `<p class="wprice">${lp?`<span class="wlist">정가 ${won(lp)}</span> `:''}<span class="gbask">가격은 확인 연락 때 알려 드려요</span></p>`;
  }
  function card(g){
    const st=stateOf(g), mine=MINE[g.id], on=st==='open'||st==='reached';
    const left=Math.max(0,g.goal-g.reserved), pct=g.goal>0?Math.min(100,Math.round(g.reserved*100/g.goal)):0;
    const url=safePath(g.url), img=safePath(g.img);
    const pic=img?`<img src="${REL}${esc(img)}" alt="${esc(g.title)} 바틀" loading="lazy" width="300" height="480">`:MARK;
    const picBox=url?`<a class="wimg${img?'':' none'}" href="${REL}${esc(url)}"${img?'':' aria-hidden="true" tabindex="-1"'}>${pic}</a>`:`<div class="wimg${img?'':' none'}"${img?'':' aria-hidden="true"'}>${pic}</div>`;
    const who=g.people?`${g.people}명 예약 · `:'';
    const say={open:g.reserved?`${who}<b>${left}병</b> 더 모이면 할인받아요`:`첫 예약을 기다리고 있어요. ${g.goal}병이 모이면 할인받아요`,
      reached:`${who}목표가 모였어요. 확인 연락을 드리고 할인가로 발주해요`,
      ended:`${who}예약을 마감했어요. 예약하신 분들께 따로 연락드려요`,
      ordered:`${who}발주했어요. 와인이 들어오면 예약하신 분들께 연락드려요`,
      arrived:`${who}와인이 들어왔어요. 예약하신 분들께 연락드려요`}[st];
    const when=[];
    if(g.closes_on&&on){ const d=dayDiff(g.closes_on,kstToday()); when.push(`${kday(g.closes_on)}까지 예약 · <b>${d<=0?'오늘 마감':d===1?'내일 마감':d+'일 남음'}</b>`); }
    if(st==='reached') when.push('발주 전까지는 더 예약하실 수 있어요');
    if(g.eta) when.push('입고 안내: '+esc(g.eta));
    let mineRow='';
    if(mine) mineRow=`<p class="gbmine" data-gb-mine><span><b>내 예약 ${+mine.qty||0}병</b></span>`
      +(on?'<button class="textlink" type="button" data-gb-edit>병 수 바꾸기</button>':'')
      +(on||st==='ended'?'<button class="textlink" type="button" data-gb-cancel>예약 취소</button>':'')
      +'<span class="gbsay" data-gb-say hidden></span></p>';
    const share=`<button class="btn line sm wshare" type="button" data-share="${esc(HERE+'#g-'+g.id)}" data-title="${esc('모이면 할인: '+g.title)}">링크 보내기</button>`;
    const acts=on?`<div class="gbacts">${mine?'':'<button class="btn wine" type="button" data-gb-reserve>예약하기</button>'}${share}</div>`:'';
    return `<article class="gbcard" id="g-${esc(g.id)}" data-gb="${esc(g.id)}">${picBox}
      <div class="gbhead"><div class="wtop"><span class="wstyle">${esc(g.meta||'')}</span>${BADGE[st]}</div>
        <h3>${url?`<a href="${REL}${esc(url)}">${esc(g.title)}</a>`:esc(g.title)}</h3>
        ${priceHtml(g)}${g.note?`<p class="gbnote">${esc(g.note)}</p>`:''}</div>
      <div class="gbmain"><div class="gbprog">
          <div class="gbbar" role="progressbar" aria-label="예약 병 수" aria-valuemin="0" aria-valuemax="${+g.goal}" aria-valuenow="${Math.min(+g.reserved,+g.goal)}"><i style="width:${pct}%"></i></div>
          <p class="gbcount"><b>${+g.reserved}<small>/ ${+g.goal}병</small></b><span>${say}</span></p>
          ${when.length?`<p class="gbwhen">${when.join(' · ')}</p>`:''}
        </div>${mineRow}${acts}</div>
    </article>`;
  }
  function fill(){ const m=M(); if(m&&m.fillPrices) Promise.resolve(m.fillPrices($$('[data-price]',listEl))).catch(()=>{}); }
  function paintList(){
    const sig=JSON.stringify([ROUNDS,MINE]);
    if(sig===lastSig) return; lastSig=sig;
    errEl.hidden=true; emptyEl.hidden=ROUNDS.length>0; footEl.hidden=!ROUNDS.length; listEl.hidden=!ROUNDS.length;
    listEl.innerHTML=ROUNDS.map(card).join('');
    fill(); hashJump();
  }
  function showError(){ listEl.hidden=true; emptyEl.hidden=true; footEl.hidden=true; errEl.hidden=false; }
  $('[data-gb-retry]',errEl).addEventListener('click',()=>{ errEl.hidden=true; listEl.hidden=false; load(); });

  /* 카톡·알림에서 /together/#g-… 로 들어오면 그 와인으로 */
  let jumped=false;
  function hashJump(){
    if(jumped) return; jumped=true;
    const m=/^#g-([a-z0-9-]+)$/.exec(location.hash||''); if(!m) return;
    const el=document.getElementById('g-'+m[1]); if(!el) return;
    setTimeout(()=>{ el.scrollIntoView({behavior:'smooth',block:'center'}); el.classList.add('hit'); setTimeout(()=>el.classList.remove('hit'),2600); },150);
  }
  let toastT=null;
  function toast(text){
    let t=$('.carttoast'); if(!t){ t=document.createElement('div'); t.className='carttoast'; t.setAttribute('role','status'); document.body.appendChild(t); }
    t.textContent=text; t.classList.add('on'); clearTimeout(toastT); toastT=setTimeout(()=>t.classList.remove('on'),3200);
  }

  /* ---------- 예약 창 ---------- */
  const MAXQ=24;
  const REASON={closed:'이 와인은 예약이 마감됐어요. 다음에 모을 때 알려 드릴게요.',
    name:'이름을 확인해 주세요.',
    phone:'휴대폰 번호를 확인해 주세요. 010으로 시작하는 번호로 예약할 수 있어요.',
    qty:`병 수는 1병부터 ${MAXQ}병까지 예약할 수 있어요. 더 필요하시면 카톡으로 알려 주세요.`,
    dup:`이 번호로 이미 예약이 있어요. 예약하신 휴대폰이나 컴퓨터에서 바꾸시거나, 카톡·문자(${PHONE})로 알려 주시면 바꿔 드려요.`,
    busy:'지금 예약이 몰려서 잠시 받을 수 없어요. 조금 뒤에 다시 눌러 주세요.',
    _:`예약하지 못했어요. 잠시 뒤 다시 눌러 주시거나 카톡·문자(${PHONE})로 알려 주세요.`};
  let cur=null, qty=1, sending=false;
  const say=t=>{ msgEl.textContent=t||''; msgEl.hidden=!t; };
  function paintQty(){
    $('[data-gb-qty]',dlg).textContent=qty;
    const g=cur, mine=g&&MINE[g.id], note=$('[data-gb-qnote]',dlg);
    if(!g){ note.textContent=''; return; }
    const total=g.reserved-(mine?+mine.qty||0:0)+qty;
    note.textContent=qty>=MAXQ?`${MAXQ}병보다 많이 필요하시면 카톡으로 알려 주세요.`:total>=g.goal?`이 예약으로 목표 ${g.goal}병이 모여요.`:`이 예약으로 ${total}/${g.goal}병이 돼요.`;
  }
  /* 예약 창 맨 위 와인 칸(예약이 저장되면 새 병 수로 다시 그려요) */
  function wineBox(g){ const mine=MINE[g.id];
    $('[data-gb-wine]',dlg).innerHTML=`<b>${esc(g.title)}</b><span>지금 ${+g.reserved}/${+g.goal}병 모였어요${mine?` · 내 예약 ${+mine.qty||0}병`:''}</span>`; }
  function openDlg(g){
    cur=g; const mine=MINE[g.id], f=form.elements;
    $('#gb-dlg-t').textContent=mine?'예약 바꾸기':'예약하기';
    wineBox(g);
    form.hidden=false; doneEl.hidden=true; doneEl.innerHTML=''; say('');
    qty=mine?Math.max(1,Math.min(MAXQ,+mine.qty||1)):1; paintQty();
    /* 미리 채우기: 내 예약 → 로그인 회원 정보 → 이 기기에서 한 다른 예약 */
    const prof=(M()&&M().profile)||null, other=Object.values(MINE).find(r=>r&&r.name)||null;
    if(mine){ if(mine.name) f.name.value=mine.name; if(mine.phone) f.phone.value=fmtPhone(mine.phone); f.note.value=mine.note||''; }
    else { if(!f.name.value) f.name.value=(prof&&prof.name)||(other&&other.name)||'';
      if(!f.phone.value||f.phone.readOnly) f.phone.value=fmtPhone((prof&&prof.phone)||(other&&other.phone)||''); f.note.value=''; }
    f.phone.readOnly=!!(mine&&mine.phone); $('[data-gb-phonenote]',dlg).hidden=!f.phone.readOnly;
    $('[data-gb-consent]',dlg).hidden=!!mine; f.age.required=f.privacy.required=!mine;   // 바꿀 때는 처음 예약할 때 동의하셨으니 다시 묻지 않아요
    $('[data-gb-submit]',dlg).textContent=mine?'이대로 바꾸기':'예약하기';
    if(!dlg.open){ try{ dlg.showModal(); }catch(e){ dlg.setAttribute('open',''); } }
  }
  dlg.addEventListener('click',e=>{
    if(e.target===dlg||e.target.closest('[data-gb-close]')){ dlg.close(); return; }
    const q=e.target.closest('[data-gb-q]'); if(q){ qty=Math.max(1,Math.min(MAXQ,qty+(+q.dataset.gbQ))); paintQty(); return; }
    if(e.target.closest('[data-gb-back]')){ doneEl.hidden=true; form.hidden=false; }
  });
  form.addEventListener('input',()=>{ if(!msgEl.hidden) say(''); });   // 고치기 시작하면 앞의 안내는 지워요
  function fallback(g,name,phone,n,note){
    const text=`[땡큐와인 모이면 할인 예약]\n와인: ${g.title}\n이름: ${name}\n휴대폰: ${fmtPhone(phone)}\n병 수: ${n}병`+(note?`\n남기실 말: ${note}`:'');
    form.hidden=true;
    doneEl.innerHTML=`<b>자동 접수가 잠시 안 돼요</b><p class="small muted">아래 내용을 문자나 카카오톡(${esc(PHONE)})으로 보내 주시면 바로 예약해 드릴게요.</p><pre class="donelist"></pre>
      <div class="ctas"><a class="btn wine sm" href="sms:${PHONE.replace(/-/g,'')}?body=${encodeURIComponent(text)}">문자로 보내기</a><button class="btn line sm" type="button" data-copy-text="">내용 복사</button><button class="btn line sm" type="button" data-gb-back>돌아가기</button></div>`;
    $('pre',doneEl).textContent=text; $('[data-copy-text]',doneEl).setAttribute('data-copy-text',text);
    doneEl.hidden=false;
  }
  async function post(payload){   // 돌려주는 값: 서버 답(JSON) 또는 null(서버에 닿지 못했거나 저장 서버 오류)
    try{
      const headers={'content-type':'application/json'}; const t=await token(); if(t) headers.authorization='Bearer '+t;
      const r=await fetch(REL+'api/submit',{method:'POST',headers,body:JSON.stringify({kind:'gb',website:'',page:location.pathname,...payload})});
      let j=null; try{ j=await r.json(); }catch(e){}
      if(!j||typeof j!=='object') return null;
      if(!j.ok&&(!r.ok||j.reason==='server')) return null;
      return j;
    }catch(e){ return null; }
  }
  form.addEventListener('submit',async e=>{
    e.preventDefault(); if(sending||!cur) return;
    const f=form.elements, g=cur, mine=MINE[g.id];
    const bad=(el,t)=>{ say(t); try{ el.focus(); }catch(_){} };
    const name=f.name.value.trim().replace(/\s+/g,' ').slice(0,40), phone=digits(f.phone.value), note=f.note.value.trim().slice(0,300);
    if(!name) return bad(f.name,'이름을 적어 주세요.');
    if(!/^01\d{8,9}$/.test(phone)) return bad(f.phone,REASON.phone);
    if(!mine&&!f.age.checked) return bad(f.age,'만 19세 이상만 예약할 수 있어요. 확인 칸을 눌러 주세요.');
    if(!mine&&!f.privacy.checked) return bad(f.privacy,'개인정보 수집·이용에 동의해 주셔야 예약할 수 있어요.');
    say('');
    const btn=$('[data-gb-submit]',dlg), old=btn.textContent; btn.disabled=true; btn.textContent='보내는 중…'; sending=true;
    const st=store.get(), secret=(mine&&mine.secret)||(st[g.id]&&st[g.id].s)||'';
    const j=await post({action:'reserve',gb:g.id,name,phone,qty,note,secret,website:f.website.value});
    btn.disabled=false; btn.textContent=old; sending=false;
    if(!j){ fallback(g,name,phone,qty,note); return; }
    if(!j.ok){ say(REASON[j.reason]||REASON._); if(j.reason==='closed') load(); return; }
    if(!j.secret){ say(REASON._); return; }   // 저장됐다는 표시(비밀값)가 없으면 예약된 게 아니에요
    const s2=store.get(); s2[g.id]={s:j.secret,n:j.qty}; store.set(s2);
    MINE[g.id]={gb_id:g.id,qty:j.qty,name,phone,note,secret:j.secret};
    g.reserved=j.total; g.people=j.people; g.goal=j.goal; lastSig=''; paintList(); wineBox(g);
    const left=j.goal-j.total;
    form.hidden=true;
    doneEl.innerHTML=`<b>${j.kind==='change'?'예약을 바꿨어요':'예약했어요'}</b>
      <p>${esc(name)}님 ${+j.qty}병 · 지금까지 ${+j.total}/${+j.goal}병 모였어요.</p>
      <p>${left>0?`${left}병 더 모이면`:'목표가 모였어요. 곧'} ${esc(fmtPhone(phone))}(으)로 카톡이나 문자로 확인 연락을 드릴게요. 결제는 그때 안내해 드려요.</p>
      <p class="muted small">병 수를 바꾸거나 취소하려면 이 화면의 '내 예약'에서 하시면 돼요. 발주 전까지 할 수 있어요.</p>
      <div class="ctas"><button class="btn wine sm" type="button" data-gb-close>확인</button>${left>0?`<button class="btn line sm wshare" type="button" data-share="${esc(HERE+'#g-'+g.id)}" data-title="${esc('모이면 할인: '+g.title)}">같이 모을 분께 링크 보내기</button>`:''}</div>`;
    doneEl.hidden=false;
    load();
  });

  /* ---------- 카드 버튼: 예약하기 · 병 수 바꾸기 · 예약 취소(한 번 더 물어봐요) ---------- */
  async function cancel(g,cardEl){
    const row=$('[data-gb-mine]',cardEl), sayEl=$('[data-gb-say]',row), btns=$$('button',row);
    const tell=t=>{ sayEl.textContent=t; sayEl.hidden=!t; };
    btns.forEach(b=>b.disabled=true); tell('취소하는 중이에요…');
    const st=store.get(), mine=MINE[g.id]||{};
    const j=await post({action:'cancel',gb:g.id,secret:mine.secret||(st[g.id]&&st[g.id].s)||''});
    if(!j){ btns.forEach(b=>b.disabled=false); tell(`지금은 여기서 취소가 안 돼요. 카톡이나 문자(${PHONE})로 알려 주시면 바로 취소해 드릴게요.`); return; }
    if(!j.ok&&j.reason==='ordered'){ tell(`이미 발주해서 여기서는 취소할 수 없어요. 카톡이나 문자(${PHONE})로 알려 주세요.`); load(); return; }
    /* 취소됐거나(ok), 이미 없는 예약(none) */
    delete st[g.id]; store.set(st); delete MINE[g.id];
    if(j.ok){ g.reserved=j.total; g.people=j.people; }
    lastSig=''; paintList();
    toast(j.ok?'예약을 취소했어요.':'취소할 예약을 찾지 못했어요. 이미 취소됐을 수 있어요.');
    load();
  }
  listEl.addEventListener('click',e=>{
    const cardEl=e.target.closest('[data-gb]'); if(!cardEl) return;
    const g=ROUNDS.find(x=>x.id===cardEl.dataset.gb); if(!g) return;
    if(e.target.closest('[data-gb-reserve],[data-gb-edit]')){ openDlg(g); return; }
    if(e.target.closest('[data-gb-cancel]')){ const mine=MINE[g.id]; if(!mine) return;
      $('[data-gb-mine]',cardEl).innerHTML=`<span>내 예약 <b>${+mine.qty||0}병</b>을 취소할까요?</span><button class="btn wine sm" type="button" data-gb-cancel-yes>네, 취소할게요</button><button class="btn line sm" type="button" data-gb-cancel-no>아니요</button><span class="gbsay" data-gb-say hidden></span>`;
      return; }
    if(e.target.closest('[data-gb-cancel-no]')){ lastSig=''; paintList(); return; }
    if(e.target.closest('[data-gb-cancel-yes]')) cancel(g,cardEl);
  });

  /* 로그인 상태가 바뀌면 특가·내 예약을 다시 */
  if(M()&&M().onAuth) M().onAuth(()=>{ if(!firstDone) return; fill(); load(); });
  /* 병 수는 화면을 보고 있는 동안 가끔 새로 받아요(예약 창이 열려 있을 땐 그대로) */
  const fresh=()=>{ if(!document.hidden&&!dlg.open&&$('[data-gb-cancel-yes]',listEl)===null) load(); };
  setInterval(fresh,45000);
  document.addEventListener('visibilitychange',fresh);
  load();
})();
