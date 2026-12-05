/* 관리자 화면(/admin/) 4번 '모이면 할인' (2026-12-04 도하, 12/5 '모이면 발주'에서 이름 바꿈)
   - 관리자 계정일 때만 보여요(is_admin). 모을 와인(회차)을 열고 닫고, 예약자를 보고, 카톡·전화로 받은 예약을 직접 넣어요.
   - 표: ty_gb(회차) · ty_gb_rsv(예약). 둘 다 관리자만 직접 읽고 써요(docs/supabase-groupbuy.sql).
     손님 화면(/together/, assets/together.js)은 병 수와 사람 수만 받아요.
   - 와인 이름·사진·정가는 열 때 사이트 와인 목록(#gb-wine-index)에서 복사해요. 회원 특가는 ty_prices 에 올라가 있는 값을 그대로 써요(여기서 고치지 않아요).
   - 끝낸 지 1년이 지난 회차와 그 예약자 정보는 이 화면을 열 때 지워요(개인정보 보유 기간). */
(function(){
  'use strict';
  const box=document.querySelector('[data-gb-admin]'); if(!box) return;
  const $=(s,r)=>(r||box).querySelector(s);
  const $$=(s,r)=>[...(r||box).querySelectorAll(s)];
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const SITE='https://thankyouwine.com';
  let WI={}; try{WI=JSON.parse((document.getElementById('gb-wine-index')||{}).textContent||'{}')}catch(e){}
  const WINES=Object.keys(WI).map(key=>Object.assign({key},WI[key])).filter(w=>w.k&&!w.d);   // 수입사 단종 와인은 빼요
  const el={count:$('[data-ga-count]'),neu:$('[data-ga-new]'),q:$('[data-ga-q]'),results:$('[data-ga-results]'),picked:$('[data-ga-picked]'),
    goal:$('[data-ga-goal]'),close:$('[data-ga-close]'),note:$('[data-ga-note]'),eta:$('[data-ga-eta]'),msg:$('[data-ga-msg]'),list:$('[data-ga-list]')};
  box.hidden=true;

  const won=n=>Number(n).toLocaleString('ko-KR')+'원';
  const digits=s=>String(s||'').replace(/\D/g,'');
  const fmtPhone=s=>{const d=digits(s);return d.length===11?`${d.slice(0,3)}-${d.slice(3,7)}-${d.slice(7)}`:d.length===10?`${d.slice(0,3)}-${d.slice(3,6)}-${d.slice(6)}`:d};
  const kstToday=()=>new Date(Date.now()+9*3600e3).toISOString().slice(0,10);
  const kday=iso=>{const [y,m,d]=String(iso).split('-').map(Number);return `${m}월 ${d}일(${'일월화수목금토'[new Date(Date.UTC(y,m-1,d)).getUTCDay()]})`};
  const fmtT=t=>{const d=new Date(t);return isNaN(d)?'':`${d.getMonth()+1}/${d.getDate()} ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`};
  const norm=s=>String(s||'').toLowerCase().replace(/\s+/g,'');
  const client=()=>window.TYMembers&&window.TYMembers.client;
  const must=r=>{ if(r&&r.error) throw r.error; return r&&r.data; };
  const why=e=>{ const m=(e&&(e.message||e.details))||String(e||'');
    if(e&&(e.code==='PGRST205'||e.code==='42P01'||(/ty_gb/.test(m)&&/find|exist/i.test(m)))) return "서버에 '모이면 할인' 표가 아직 없어요. docs/supabase-groupbuy.sql 을 Supabase 에서 한 번 실행하면 쓸 수 있어요.";
    if(e&&e.code==='23505') return '같은 번호로 이미 예약이 있어요.';
    return m||'알 수 없는 오류예요.'; };
  let toastT=null;
  function tell(text,quiet){   // 줄 안내 + 화면 아래 잠깐 뜨는 안내(목록이 길어도 보이게)
    el.msg.textContent=text||'';
    if(!text||quiet) return;
    let t=document.querySelector('.carttoast'); if(!t){t=document.createElement('div');t.className='carttoast';t.setAttribute('role','status');document.body.appendChild(t);}
    t.textContent=text; t.classList.add('on'); clearTimeout(toastT); toastT=setTimeout(()=>t.classList.remove('on'),3800);
  }

  const ST={draft:'준비 중',open:'예약 받는 중',ordered:'발주 완료',arrived:'입고 완료',closed:'끝냄'};
  const ORDER={open:0,draft:1,ordered:2,arrived:3,closed:4};
  /* 상태마다 누를 수 있는 다음 단계: [바꿀 상태, 버튼 글, 버튼 모양] */
  const NEXT={draft:[['open','손님 화면에 열기','wine']],
    open:[['ordered','발주했어요','wine'],['draft','잠깐 내리기','line'],['closed','끝내기','line']],
    ordered:[['arrived','입고됐어요','wine'],['open','다시 예약 받기','line'],['closed','끝내기','line']],
    arrived:[['closed','끝내기','line']],
    closed:[['open','다시 열기','line']]};
  let ROUNDS=[], RSV={}, PRICES={}, picked=null, editing='', qtyEdit=0, cleaned=false, loading=false, again=false;
  const OPENED=new Set(), SEEN=new Set();   // 예약자 목록을 펼쳐 둔 회차 · 한 번 본 회차
  const act=id=>(RSV[id]||[]).filter(r=>!r.cancelled_at);
  const sum=id=>act(id).reduce((a,r)=>a+(+r.qty||0),0);

  /* ---------- 복사해서 보낼 글(도하가 고쳐서 직접 보내요) ---------- */
  function introText(g){
    const n=sum(g.id), goal=+g.goal;
    return ['[땡큐와인 모이면 할인]', g.title, '',
      n>=goal?`목표 ${goal}병이 모였어요. 발주 전까지 더 예약하실 수 있어요.`:n?`${goal}병이 모이면 할인받아요. 지금 ${n}병 모였어요.`:`${goal}병이 모이면 할인받아요.`,
      g.closes_on?`${kday(g.closes_on)}까지 예약받아요.`:null, g.note||null,
      '예약할 때는 결제하지 않아요. 모이면 확인 연락을 드려요.', '', '예약하기', `${SITE}/together/#g-${g.id}`].filter(x=>x!==null).join('\n');
  }
  /* 지금 예약 받는 와인 전체(마감일 지난 것은 빼고): 6병·12병 행사가 한꺼번에 들어왔을 때 목록으로 한 번에 알려요(2026-12-05 도하) */
  const openNow=()=>ROUNDS.filter(g=>g.status==='open'&&!(g.closes_on&&g.closes_on<kstToday()));
  function listText(L){
    return ['[땡큐와인 모이면 할인]','여럿이 예약해서 병 수가 모이면 할인받는 와인이에요.','']
      .concat(L.map(g=>{ const n=sum(g.id), goal=+g.goal;
        return `· ${g.title}: `+(n>=goal?`목표 ${goal}병이 모였어요`:`${goal}병이 모이면 할인`+(n?` (지금 ${n}병)`:''))+(g.closes_on?`, ${kday(g.closes_on)}까지`:''); }))
      .concat(['','예약할 때는 결제하지 않아요. 모이면 확인 연락을 드려요.','','예약하기',`${SITE}/together/`]).join('\n');
  }
  function namesText(g){
    const on=act(g.id);
    return [`[모이면 할인] ${g.title} · ${sum(g.id)}/${g.goal}병 · ${on.length}명`]
      .concat(on.map((r,i)=>`${i+1}. ${r.name} ${r.phone?fmtPhone(r.phone):'(번호 없음)'} ${r.qty}병${r.note?` (${r.note})`:''}`)).join('\n');
  }

  /* ---------- 목록 그리기 ---------- */
  function row(g){
    const rs=RSV[g.id]||[], on=act(g.id), n=sum(g.id), goal=+g.goal||12, pct=Math.min(100,Math.round(n*100/goal));
    const p=PRICES[g.wine_key], lp=+g.list_price||0, past=g.status==='open'&&g.closes_on&&g.closes_on<kstToday();
    const badge=past?'<span class="wbadge">마감일 지남</span>':`<span class="wbadge${g.status==='open'?' order':g.status==='ordered'||g.status==='arrived'?' now':''}">${ST[g.status]||esc(g.status)}</span>`;
    const price=(lp?`정가 ${won(lp)}`:'정가 없음')+' · '+(p?`회원 특가 ${won(p.price)}`:"회원 특가 없음(손님 화면엔 '가격은 확인 연락 때 알려 드려요')");
    const info=[g.closes_on?`${kday(g.closes_on)}까지 예약`:'마감일 없음', g.note&&`한 줄 안내: ${g.note}`, g.eta&&`입고 안내: ${g.eta}`].filter(Boolean).join(' · ');
    const warn=p&&lp&&+p.price>=lp?'<p class="small gawarn">정가가 회원 특가보다 높지 않아요. 비서실에 정가를 확인해 달라고 해 주세요.</p>':'';
    const hint=g.status==='open'&&n>=goal?`<p class="small gahit"><b>목표가 모였어요.</b> 예약하신 분들께 확인 연락을 드리고 발주한 뒤 '발주했어요'를 눌러 주세요. 그때까지는 예약을 계속 받아요.</p>`
      :past?`<p class="small gahit">마감일이 지나서 손님 화면엔 '예약 마감'으로 보여요. 더 받으려면 '고치기'에서 마감일을 바꾸고, 아니면 '발주했어요'나 '끝내기'를 눌러 주세요.</p>`:'';
    const btns=(NEXT[g.status]||[]).map(([to,label,kind])=>`<button class="btn ${kind} sm" type="button" data-ga-status="${to}">${label}</button>`).join('')
      +'<button class="btn line sm" type="button" data-ga-edit>고치기</button>'
      +(g.status==='draft'||g.status==='closed'?'<button class="btn line sm" type="button" data-ga-del>지우기</button>'
        :`<a class="textlink" href="/together/#g-${esc(g.id)}" target="_blank" rel="noopener">손님 화면 보기 →</a>`);
    const tools=(g.status==='open'?`<button class="btn line sm" type="button" data-copy-text="${esc(introText(g))}">소개 문구 복사</button><button class="btn line sm" type="button" data-ga-push>앱 알림 쓰기</button>`:'')
      +(on.length?`<button class="btn line sm" type="button" data-copy-text="${esc(namesText(g))}">예약자 목록 복사</button>`:'');
    const edit=editing===g.id?`<div class="gaedit" data-ga-editbox>
        <div class="row"><label>목표 병 수<input type="number" data-ge-goal min="2" max="600" value="${goal}" inputmode="numeric"></label>
          <label>예약 마감일 (비워 두면 마감 없음)<input type="date" data-ge-close value="${esc(g.closes_on||'')}"></label></div>
        <label>한 줄 안내 (선택)<input data-ge-note maxlength="200" value="${esc(g.note||'')}"></label>
        <label>입고 안내 (선택)<input data-ge-eta maxlength="80" value="${esc(g.eta||'')}"></label>
        <div class="ctas"><button class="btn wine sm" type="button" data-ga-save>저장</button><button class="btn line sm" type="button" data-ga-editoff>그만</button></div></div>`:'';
    const li=r=>{ const off=!!r.cancelled_at, ph=r.phone?`<a href="tel:${esc(r.phone)}">${esc(fmtPhone(r.phone))}</a>`:'번호 없음';
      const tags=[r.by_admin?'직접 추가':r.user_id?'회원':'', fmtT(r.created_at)+' 예약', off?fmtT(r.cancelled_at)+' 취소':''].filter(Boolean).join(' · ');
      const acts=qtyEdit===r.id?`<input type="number" min="1" max="99" value="${+r.qty}" data-ga-rq aria-label="병 수" inputmode="numeric"><button class="btn wine sm" type="button" data-ga-rsave>저장</button><button class="btn line sm" type="button" data-ga-rback>그만</button>`
        :off?'<button class="textlink" type="button" data-ga-rrestore>되살리기</button><button class="textlink" type="button" data-ga-rdel>지우기</button>'
        :'<button class="textlink" type="button" data-ga-rqty>병 수 고치기</button><button class="textlink" type="button" data-ga-rcancel>취소</button>';
      return `<li${off?' class="off"':''} data-rid="${+r.id}"><span><b>${esc(r.name)}</b> ${ph} · <b>${+r.qty}병</b> <span class="muted small">· ${esc(tags)}</span>${r.note?`<br><span class="muted small">“${esc(r.note)}”</span>`:''}</span><span class="gabtns">${acts}</span></li>`; };
    const add=g.status==='closed'||g.status==='arrived'?'':`<div class="gaadd" data-ga-add>
        <input data-ga-an placeholder="이름" maxlength="40" aria-label="이름" autocomplete="off">
        <input data-ga-ap type="tel" inputmode="tel" placeholder="휴대폰 번호 (선택)" maxlength="20" aria-label="휴대폰 번호" autocomplete="off">
        <input data-ga-aq type="number" min="1" max="99" value="1" aria-label="병 수" inputmode="numeric">
        <input data-ga-ao placeholder="메모 (선택)" maxlength="300" aria-label="메모" autocomplete="off">
        <button class="btn line sm" type="button" data-ga-radd>직접 추가</button></div>
        <p class="muted small" style="margin:6px 0 0">카톡·전화로 받은 예약은 여기서 직접 넣어요. 같은 번호로 손님이 또 예약하면 겹치지 않게 막아 줘요.</p>`;
    return `<article class="arow garow" data-ga="${esc(g.id)}">
      <div class="ahead2"><b>${esc(g.title)}</b>${badge}<span class="muted small">${n}/${goal}병 · ${on.length}명</span></div>
      <div class="gabar"><i style="width:${pct}%"></i></div>
      <p class="muted small gainfo">${esc(price)} · ${esc(info)}</p>${warn}${hint}
      <div class="linkrow">${btns}</div>${tools?`<div class="linkrow">${tools}</div>`:''}${edit}
      <details class="garsv" data-ga-rsv${OPENED.has(g.id)?' open':''}><summary>예약자 ${on.length}명 · ${n}병${rs.length>on.length?` · 취소 ${rs.length-on.length}건`:''}</summary>
        ${rs.length?`<ul>${rs.map(li).join('')}</ul>`:'<p class="muted small" style="margin:8px 0 0">아직 예약이 없어요.</p>'}${add}</details>
    </article>`;
  }
  function render(){
    const n=s=>ROUNDS.filter(g=>g.status===s).length;
    el.count.textContent=[n('open')&&`예약 받는 중 ${n('open')}종`,n('draft')&&`준비 중 ${n('draft')}종`,n('ordered')&&`발주 완료 ${n('ordered')}종`].filter(Boolean).join(' · ');
    const L=openNow();
    el.list.innerHTML='<div class="linkrow"><button class="btn line sm" type="button" data-ga-reload>새로고침</button>'
      +(L.length>1?`<button class="btn line sm" type="button" data-copy-text="${esc(listText(L))}">전체 목록 소개 문구 복사</button><button class="btn line sm" type="button" data-ga-pushall>전체 목록으로 앱 알림 쓰기</button>`:'')+'</div>'
      +(ROUNDS.length?ROUNDS.map(row).join(''):"<p class=\"muted\" style=\"margin-top:10px\">아직 모으는 와인이 없어요. 위 '새로 모으기'에서 와인을 골라 열어 보세요.</p>");
  }

  /* ---------- 불러오기 ---------- */
  async function cleanup(c){   // 끝낸 지(또는 마감일이 지난 지) 1년 넘은 회차는 예약자 정보와 함께 지워요
    try{
      const cut=new Date(Date.now()-365*864e5).toISOString(), day=new Date(Date.now()+9*3600e3-365*864e5).toISOString().slice(0,10);
      const a=await c.from('ty_gb').delete().in('status',['ordered','arrived','closed']).lt('updated_at',cut).select('id');
      const b=await c.from('ty_gb').delete().eq('status','open').lt('closes_on',day).select('id');
      const n=((a&&a.data)||[]).length+((b&&b.data)||[]).length;
      if(n) tell(`끝난 지 1년이 지난 회차 ${n}건과 그 예약자 정보를 지웠어요.`,true);
    }catch(e){}
  }
  async function load(){
    if(loading){ again=true; return; } loading=true;
    try{
      const c=client(); if(!c) return;
      let adm=null; try{ adm=(await c.rpc('is_admin')).data; }catch(e){}
      if(adm!==true){ box.hidden=true; return; }
      box.hidden=false;
      if(!cleaned){ cleaned=true; await cleanup(c); }
      const [a,b]=await Promise.all([
        c.from('ty_gb').select('*').order('created_at',{ascending:false}).limit(500),
        c.from('ty_gb_rsv').select('*').order('created_at',{ascending:true}).limit(5000)]);
      if(a.error||b.error){ el.count.textContent=''; el.list.innerHTML=`<p class="muted small">불러오지 못했어요. ${esc(why(a.error||b.error))}</p><div class="linkrow"><button class="btn line sm" type="button" data-ga-reload>다시 불러오기</button></div>`; return; }
      ROUNDS=(a.data||[]).slice().sort((x,y)=>((ORDER[x.status]??9)-(ORDER[y.status]??9))||String(y.created_at).localeCompare(String(x.created_at)));
      RSV={}; (b.data||[]).forEach(r=>{ (RSV[r.gb_id]=RSV[r.gb_id]||[]).push(r); });
      ROUNDS.forEach(g=>{ if(!SEEN.has(g.id)){ SEEN.add(g.id); if(g.status==='open'&&(RSV[g.id]||[]).length) OPENED.add(g.id); } });
      const keys=[...new Set(ROUNDS.map(g=>g.wine_key))];
      if(keys.length){ const r=await c.from('ty_prices').select('wine_key,price,list_price').in('wine_key',keys);
        if(!r.error){ keys.forEach(k=>{ delete PRICES[k]; }); (r.data||[]).forEach(p=>{ PRICES[p.wine_key]=p; }); } }
      render();
    }finally{ loading=false; if(again){ again=false; load(); } }
  }

  /* ---------- 새로 모으기: 와인 고르기 ---------- */
  function search(){
    const q=norm(el.q.value);
    if(!q){ el.results.hidden=true; el.results.innerHTML=''; return; }
    const hit=WINES.filter(w=>norm(w.k).includes(q)||norm(w.c).includes(q)||norm(w.s).includes(q))
      .sort((a,b)=>((b.x||0)-(a.x||0))||((b.n||0)-(a.n||0))||a.k.localeCompare(b.k,'ko'));
    el.results.innerHTML=(hit.slice(0,12).map(w=>`<li><button type="button" data-ga-pick="${esc(w.key)}">${esc(w.k)}<span>${esc([w.s,w.c].filter(Boolean).join(' · '))}${w.x?' · 회원 특가 있음':''}</span></button></li>`).join('')
      +(hit.length>12?`<li class="muted small" style="padding:8px 14px">${hit.length-12}개 더 있어요. 이름을 더 적어 주세요.</li>`:''))
      ||'<li class="muted small" style="padding:10px 14px">찾는 와인이 없어요. 목록에 없는 와인은 비서실에 먼저 올려 달라고 해 주세요.</li>';
    el.results.hidden=false;
  }
  function unpick(){ picked=null; el.picked.hidden=true; el.picked.innerHTML=''; }
  async function pick(key){
    const w=WINES.find(x=>x.key===key); if(!w) return;
    picked=w; el.results.hidden=true; el.results.innerHTML=''; el.q.value=''; tell('');
    const lp=+w.l||0;
    el.picked.innerHTML=`<b>${esc(w.k)}</b><span class="muted small">${esc([w.s,w.c].filter(Boolean).join(' · '))}${lp?` · 정가 ${won(lp)}`:''}</span><span class="small" data-ga-pp>회원 특가를 확인하는 중이에요…</span><span><button class="textlink" type="button" data-ga-unpick>다른 와인 고르기</button></span>`;
    el.picked.hidden=false;
    let p=null, failed=false;
    try{ const r=await client().from('ty_prices').select('wine_key,price,list_price').in('wine_key',[key]); if(r.error) failed=true; else p=(r.data||[])[0]||null; }catch(e){ failed=true; }
    if(picked!==w) return;
    if(!failed){ if(p) PRICES[key]=p; else delete PRICES[key]; }
    const pp=$('[data-ga-pp]',el.picked); if(!pp) return;
    const dup=ROUNDS.find(g=>g.wine_key===key&&(g.status==='open'||g.status==='draft'));
    pp.innerHTML=(failed?'회원 특가를 확인하지 못했어요. 그래도 열 수 있어요.'
      :p?`회원 특가 <b>${won(p.price)}</b> · 승인된 회원에게만 보이고, 로그인 전에는 정가만 보여요.`
      :"<b>회원 특가가 아직 없어요.</b> 이대로 열면 손님 화면에 '가격은 확인 연락 때 알려 드려요'로 보여요. 특가를 보여 주려면 비서실에 이 와인 회원 특가를 올려 달라고 해 주세요.")
      +(dup?`<br><b>이 와인은 이미 아래 목록에 있어요(${ST[dup.status]}).</b> 새로 열지 말고 아래에서 고쳐 주세요.`:'');
  }
  const newId=()=>{ const a=new Uint8Array(4); crypto.getRandomValues(a);
    return kstToday().slice(2).replace(/-/g,'')+'-'+[...a].map(x=>'abcdefghijkmnpqrstuvwxyz23456789'[x%32]).join(''); };
  async function create(status,btn){
    if(!picked){ tell('먼저 와인을 골라 주세요.',true); el.q.focus(); return; }
    const goal=parseInt(el.goal.value,10), closes=el.close.value||null, note=el.note.value.trim().slice(0,200), eta=el.eta.value.trim().slice(0,80);
    if(!(goal>=2&&goal<=600)){ tell('목표 병 수는 2병부터 600병 사이로 적어 주세요.',true); el.goal.focus(); return; }
    if(closes&&closes<kstToday()){ tell('마감일은 오늘이나 그 뒤 날짜로 골라 주세요.',true); el.close.focus(); return; }
    const dup=ROUNDS.find(g=>g.wine_key===picked.key&&(g.status==='open'||g.status==='draft'));
    if(dup){ tell(`이 와인은 이미 아래 목록에 있어요(${ST[dup.status]}). 아래에서 고쳐 주세요.`,true); return; }
    const p=PRICES[picked.key];
    const r={id:newId(),wine_key:picked.key,title:String(picked.k).slice(0,120),meta:[picked.s,picked.c].filter(Boolean).join(' · ').slice(0,120),
      img:String(picked.i||'').slice(0,200),url:String(picked.u||'').slice(0,200),list_price:(+picked.l||(p&&+p.list_price)||null),goal,closes_on:closes,note,eta,status};
    const btns=$$('[data-ga-create]'); btns.forEach(b=>{ b.disabled=true; });
    try{
      const c=client(); let x=await c.from('ty_gb').insert(r);
      if(x.error&&x.error.code==='23505'){ r.id=newId(); x=await c.from('ty_gb').insert(r); }
      must(x);
      unpick(); el.goal.value=12; el.close.value=''; el.note.value=''; el.eta.value=''; el.neu.open=false; OPENED.add(r.id);
      await load();
      tell(status==='open'?`'${r.title}' 회차를 열었어요. 손님 화면에 바로 보여요. 아래 '소개 문구 복사'나 '앱 알림 쓰기'로 알려 보세요.`:`'${r.title}' 회차를 준비해 뒀어요. '손님 화면에 열기'를 누르면 손님에게 보여요.`);
    }catch(e){ tell('열지 못했어요. '+why(e)); }
    finally{ btns.forEach(b=>{ b.disabled=false; }); }
  }

  /* ---------- 회차: 상태 바꾸기 · 고치기 · 지우기 ---------- */
  async function setStatus(g,to){
    const n=sum(g.id), ppl=act(g.id).length, t=g.title;
    if(to==='open'&&g.closes_on&&g.closes_on<kstToday()){ tell(`마감일(${kday(g.closes_on)})이 지나 있어요. '고치기'에서 마감일을 바꾸거나 비운 뒤 열어 주세요.`); return; }
    const ask={open:g.status==='ordered'?`'${t}' 회차 예약을 다시 받을까요?\n\n손님 화면에 다시 '예약 받는 중'으로 보이고, 예약과 취소를 받을 수 있어요.`:`'${t}' 회차를 손님 화면에 열까요?\n\n열면 바로 예약을 받을 수 있어요.`,
      draft:`'${t}' 회차를 손님 화면에서 잠깐 내릴까요?\n\n예약 기록은 그대로 남아요.`,
      ordered:`'${t}' 회차를 발주 완료로 바꿀까요?\n\n지금 ${n}병 · ${ppl}명이에요. 손님 화면에 '발주 완료'로 보이고, 예약과 취소를 더 받지 않아요.`,
      arrived:`'${t}' 회차를 입고 완료로 바꿀까요?\n\n손님 화면에 '입고 완료'로 보여요. 예약하신 분들께는 따로 연락해 주세요.`,
      closed:`'${t}' 회차를 끝낼까요?\n\n손님 화면에서 내려가요.${ppl&&g.status==='open'?` 예약하신 ${ppl}명께는 따로 연락해 주세요.`:''} 예약 기록은 1년 뒤 자동으로 지워져요.`}[to];
    if(!ask||!confirm(ask)) return;
    must(await client().from('ty_gb').update({status:to}).eq('id',g.id));
    await load();
    tell({open:"손님 화면에 열었어요. '소개 문구 복사'나 '앱 알림 쓰기'로 알려 보세요.",draft:'손님 화면에서 내렸어요.',ordered:"발주 완료로 바꿨어요. 와인이 들어오면 '입고됐어요'를 눌러 주세요.",
      arrived:'입고 완료로 바꿨어요.',closed:'이 회차를 끝냈어요.'}[to]);
  }
  async function saveEdit(g,art){
    const goal=parseInt($('[data-ge-goal]',art).value,10), closes=$('[data-ge-close]',art).value||null,
      note=$('[data-ge-note]',art).value.trim().slice(0,200), eta=$('[data-ge-eta]',art).value.trim().slice(0,80);
    if(!(goal>=2&&goal<=600)){ tell('목표 병 수는 2병부터 600병 사이로 적어 주세요.'); $('[data-ge-goal]',art).focus(); return; }
    if(closes&&closes<kstToday()&&closes!==g.closes_on){ tell('마감일은 오늘이나 그 뒤 날짜로 골라 주세요.'); $('[data-ge-close]',art).focus(); return; }
    must(await client().from('ty_gb').update({goal,closes_on:closes,note,eta}).eq('id',g.id));
    editing=''; await load(); tell('고쳤어요. 손님 화면에도 바로 바뀌어요.');
  }
  async function removeRound(g){
    const all=(RSV[g.id]||[]).length;
    if(!confirm(`'${g.title}' 회차를 지울까요?\n\n${all?`예약 기록 ${all}건도 같이 지워지고, `:''}되돌릴 수 없어요.`)) return;
    must(await client().from('ty_gb').delete().eq('id',g.id));
    OPENED.delete(g.id); await load(); tell('지웠어요.');
  }

  /* ---------- 예약: 직접 추가 · 병 수 고치기 · 취소 · 되살리기 · 지우기 ---------- */
  async function addRsv(g,art){
    const fn=$('[data-ga-an]',art), fp=$('[data-ga-ap]',art), fq=$('[data-ga-aq]',art), fo=$('[data-ga-ao]',art);
    const name=fn.value.trim().replace(/\s+/g,' ').slice(0,40), phone=digits(fp.value), qty=parseInt(fq.value,10), note=fo.value.trim().slice(0,300);
    if(!name){ tell('이름을 적어 주세요.'); fn.focus(); return; }
    if(phone&&!/^01\d{8,9}$/.test(phone)){ tell('휴대폰 번호를 확인해 주세요. 모르면 비워 두셔도 돼요.'); fp.focus(); return; }
    if(!(qty>=1&&qty<=99)){ tell('병 수는 1병부터 99병까지 적어 주세요.'); fq.focus(); return; }
    const same=phone&&(RSV[g.id]||[]).find(r=>r.phone===phone);
    if(same){ tell(same.cancelled_at?`이 번호는 취소된 예약이 있어요(${same.name}). 목록에서 '되살리기'를 누른 뒤 병 수를 고쳐 주세요.`:`이 번호로 이미 예약이 있어요(${same.name} ${same.qty}병). '병 수 고치기'로 바꿔 주세요.`); OPENED.add(g.id); return; }
    must(await client().from('ty_gb_rsv').insert({gb_id:g.id,name,phone,qty,note,by_admin:true}));
    OPENED.add(g.id); await load(); tell(`${name}님 ${qty}병을 넣었어요.`);
  }
  async function rsvAct(g,r,what,art){
    const c=client(), now=new Date().toISOString();
    if(what==='qty'){ qtyEdit=r.id; render(); const i=$(`[data-ga="${g.id}"] [data-ga-rq]`); if(i){ i.focus(); i.select(); } return; }
    if(what==='back'){ qtyEdit=0; render(); return; }
    if(what==='save'){ const q=parseInt($('[data-ga-rq]',art).value,10);
      if(!(q>=1&&q<=99)){ tell('병 수는 1병부터 99병까지 적어 주세요.'); return; }
      must(await c.from('ty_gb_rsv').update({qty:q,updated_at:now}).eq('id',r.id)); qtyEdit=0; await load(); tell(`${r.name}님 예약을 ${q}병으로 고쳤어요.`); return; }
    if(what==='cancel'){ if(!confirm(`${r.name}님 ${r.qty}병 예약을 취소로 바꿀까요?\n\n병 수에서 빠지고, 목록에는 '취소'로 남아요.`)) return;
      must(await c.from('ty_gb_rsv').update({cancelled_at:now,updated_at:now}).eq('id',r.id)); await load(); tell(`${r.name}님 예약을 취소로 바꿨어요.`); return; }
    if(what==='restore'){ must(await c.from('ty_gb_rsv').update({cancelled_at:null,updated_at:now}).eq('id',r.id)); await load(); tell(`${r.name}님 예약을 되살렸어요.`); return; }
    if(what==='del'){ if(!confirm(`${r.name}님 예약 기록을 지울까요? 되돌릴 수 없어요.`)) return;
      must(await c.from('ty_gb_rsv').delete().eq('id',r.id)); await load(); tell('지웠어요.'); }
  }

  /* ---------- 앱 알림 쓰기: 위 '3. 앱 알림 보내기'에 문구를 넣어 줘요(보내는 건 거기서 확인하고) ---------- */
  function pushBox(){
    const pb=document.querySelector('[data-push-admin]'), f=pb&&pb.querySelector('[data-pa-form]');
    if(!pb||pb.hidden||!f||f.hidden){ tell("앱 알림은 위 '3. 앱 알림 보내기'에서 알림 기능을 먼저 켜야 쓸 수 있어요."); return null; }
    const q=s=>pb.querySelector(s);
    const o={pb,topic:q('[data-pa-topic]'),wine:q('[data-pa-wine]'),title:q('[data-pa-title]'),body:q('[data-pa-body]'),url:q('[data-pa-url]')};
    return o.topic&&o.wine&&o.title&&o.body&&o.url?o:null;
  }
  function writePush(o,wineTitle,title,body,url){
    const fire=(x,t)=>x.dispatchEvent(new Event(t,{bubbles:true}));
    o.topic.value='sale';
    const opt=wineTitle?[...o.wine.options].find(x=>x.textContent===wineTitle):null; o.wine.value=opt?opt.value:''; fire(o.wine,'change');   // 병 사진을 알림에 같이 넣어요
    o.title.value=title.slice(0,40); o.body.value=body.slice(0,120); o.url.value=url;
    fire(o.topic,'change'); fire(o.title,'input'); fire(o.body,'input'); fire(o.url,'input');
    o.pb.scrollIntoView({behavior:'smooth',block:'start'});
    tell("위 '3. 앱 알림 보내기'에 문구를 넣어 뒀어요. 고친 뒤 '내 폰으로 먼저 받아 보기'로 확인하고 보내 주세요.");
  }
  function toPush(g){
    const o=pushBox(); if(!o) return;
    const n=sum(g.id), goal=+g.goal;
    writePush(o,g.title,'모이면 할인 · '+g.title,
      (n>=goal?`목표 ${goal}병이 모였어요. 발주 전까지 예약할 수 있어요.`:n?`${goal}병이 모이면 할인받아요. 지금 ${n}병 모였어요.`:`${goal}병이 모이면 할인받아요.`)
        +(g.closes_on?` ${kday(g.closes_on)}까지 예약받아요.`:'')+' 예약할 때는 결제하지 않아요.','/together/#g-'+g.id);
  }
  /* 전체 목록 알림: 와인 이름은 들어가는 만큼만 적고 나머지는 '외 N종'. 문장은 120자 안에 들어가는 것까지만 붙여요 */
  function toPushAll(){
    const L=openNow(); if(!L.length){ tell('지금 예약 받는 와인이 없어요.'); return; }
    const o=pushBox(); if(!o) return;
    const goals=[...new Set(L.map(g=>+g.goal))].sort((a,b)=>a-b);
    const first=L.map(g=>g.closes_on).filter(Boolean).sort()[0];
    const head=L.length>1?`${L[0].title} 외 ${L.length-1}종.`:`${L[0].title}.`;
    let body=head;
    [goals.length<=3?`${goals.map(n=>n+'병').join('·')}이 모이면 할인받아요.`:'와인마다 정해진 병 수가 모이면 할인받아요.', first?`가장 빠른 마감은 ${kday(first)}이에요.`:'', '예약할 때는 결제하지 않아요.']
      .forEach(t=>{ if(t&&(body+' '+t).length<=120) body+=' '+t; });
    writePush(o,'',`모이면 할인 · 지금 모으는 와인 ${L.length}종`,body,'/together/');
  }

  /* ---------- 누르기 ---------- */
  let working=false;
  async function run(btn,fn){   // 한 번에 하나씩, 실패하면 이유를 보여 줘요
    if(working) return; working=true; if(btn) btn.disabled=true;
    try{ await fn(); }
    catch(e){ tell('하지 못했어요. '+why(e)); try{ await load(); }catch(_){} }
    finally{ working=false; if(btn&&btn.isConnected) btn.disabled=false; }
  }
  box.addEventListener('click',e=>{
    const t=e.target;
    const rl=t.closest('[data-ga-reload]'); if(rl){ run(rl,async()=>{ await load(); tell('새로 불러왔어요.',true); }); return; }
    const pk=t.closest('[data-ga-pick]'); if(pk){ pick(pk.dataset.gaPick); return; }
    if(t.closest('[data-ga-unpick]')){ unpick(); el.q.focus(); return; }
    const cr=t.closest('[data-ga-create]'); if(cr){ create(cr.dataset.gaCreate,cr); return; }
    if(t.closest('[data-ga-pushall]')){ toPushAll(); return; }
    const art=t.closest('[data-ga]'); if(!art) return;
    const g=ROUNDS.find(x=>x.id===art.dataset.ga); if(!g) return;
    const sb=t.closest('[data-ga-status]'); if(sb){ run(sb,()=>setStatus(g,sb.dataset.gaStatus)); return; }
    if(t.closest('[data-ga-edit]')){ editing=editing===g.id?'':g.id; render(); return; }
    if(t.closest('[data-ga-editoff]')){ editing=''; render(); return; }
    const sv=t.closest('[data-ga-save]'); if(sv){ run(sv,()=>saveEdit(g,art)); return; }
    const dl=t.closest('[data-ga-del]'); if(dl){ run(dl,()=>removeRound(g)); return; }
    if(t.closest('[data-ga-push]')){ toPush(g); return; }
    const ad=t.closest('[data-ga-radd]'); if(ad){ run(ad,()=>addRsv(g,art)); return; }
    const li=t.closest('[data-rid]'); if(!li) return;
    const r=(RSV[g.id]||[]).find(x=>String(x.id)===li.dataset.rid); if(!r) return;
    const map={'[data-ga-rqty]':'qty','[data-ga-rback]':'back','[data-ga-rsave]':'save','[data-ga-rcancel]':'cancel','[data-ga-rrestore]':'restore','[data-ga-rdel]':'del'};
    for(const s in map){ const b=t.closest(s); if(b){ run(map[s]==='qty'||map[s]==='back'?null:b,()=>rsvAct(g,r,map[s],li)); return; } }
  });
  el.q.addEventListener('input',search);
  el.neu.addEventListener('input',()=>{ if(el.msg.textContent) tell(''); });   // 고치기 시작하면 앞의 안내는 지워요
  box.addEventListener('keydown',e=>{
    if(e.key!=='Enter'||e.isComposing) return;
    if(e.target===el.q){ e.preventDefault(); const f=$('[data-ga-pick]',el.results); if(f) f.click(); return; }
    if(e.target.closest('[data-ga-add]')){ e.preventDefault(); const b=$('[data-ga-radd]',e.target.closest('[data-ga-add]')); if(b) b.click(); return; }
    if(e.target.matches('[data-ga-rq]')){ e.preventDefault(); const b=$('[data-ga-rsave]',e.target.closest('[data-rid]')); if(b) b.click(); return; }
    if(e.target.closest('[data-ga-editbox]')){ e.preventDefault(); const b=$('[data-ga-save]',e.target.closest('[data-ga-editbox]')); if(b) b.click(); }
  });
  /* 펼쳐 둔 예약자 목록은 다시 그려도 그대로 */
  box.addEventListener('toggle',e=>{ const d=e.target; if(!d||!d.matches||!d.matches('[data-ga-rsv]')) return;
    const a=d.closest('[data-ga]'); if(!a) return; if(d.open) OPENED.add(a.dataset.ga); else OPENED.delete(a.dataset.ga); },true);
  /* 다른 창에 다녀오면 새 예약이 보이게(적던 것이 있으면 그대로 둬요) */
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden||box.hidden||working||editing||qtyEdit) return;
    if($$('[data-ga-add] input',el.list).some(i=>i.type!=='number'&&i.value)) return;
    load();
  });

  const start=()=>{ if(!window.TYMembers){ setTimeout(start,200); return; } window.TYMembers.onAuth(u=>{ if(u) load(); else box.hidden=true; }); };
  start();
})();
