/* 관리자 화면(/admin/) '6. 주간 뉴스레터 보내기' (2026-12-22 도하: 일주일에 한 번 발송)
   - 관리자 계정일 때만 보여요(is_admin). 받는 사람은 Supabase ty_newsletter(docs/supabase-newsletter.sql).
   - '이번 주 소식 채우기': 빌드 때 넣어 둔 재료(#nl-data: 최근 30일 새 와인·특가 와인·새 글·행사)에서 기간 안의 것만 골라 체크해요.
   - 본문은 메일용 HTML(인라인 스타일)로 만들고, 보내기는 /api/newsletter 가 지메일로 해요. 가격은 넣지 않아요.
   - 쓰던 내용은 이 브라우저에 저장돼요(ty-nl-draft). */
(function(){
  'use strict';
  const box=document.querySelector('[data-nl-admin]'); if(!box) return;
  const $=s=>box.querySelector(s);
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const SITE='https://thankyouwine.com';
  let D={wines:[],posts:[],events:[]}; try{D=JSON.parse((document.getElementById('nl-data')||{}).textContent||'{}')}catch(e){}
  const el={subject:$('[data-na-subject]'),intro:$('[data-na-intro]'),outro:$('[data-na-outro]'),days:$('[data-na-days]'),
    nnew:$('[data-na-new]'),npromo:$('[data-na-promo]'),posts:$('[data-na-posts]'),events:$('[data-na-events]'),
    preview:$('[data-na-preview]'),msg:$('[data-na-msg]'),log:$('[data-na-log]'),subs:$('[data-na-subs]'),count:$('[data-na-count]'),send:$('[data-na-send]')};
  const DRAFT='ty-nl-draft';
  let COUNT=0;
  const kst=()=>new Date(Date.now()+9*3600e3);
  const ymd=d=>d.toISOString().slice(0,10);
  const night=()=>{const h=kst().getUTCHours();return h>=21||h<8};
  const fmt=t=>{const d=new Date(t);return `${d.getMonth()+1}/${d.getDate()} ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`};
  const md=s=>{const [,m,d]=String(s).split('-');return `${+m}/${+d}`};
  const utm=u=>{const x=new URL(u,SITE);x.searchParams.set('utm_source','newsletter');x.searchParams.set('utm_medium','email');x.searchParams.set('utm_campaign',ymd(kst()).replace(/-/g,''));return x.href};
  const abs=u=>u?new URL(u,SITE).href:'';
  const SRC={home:'홈 화면',page:'뉴스레터 페이지',signup:'회원가입',me:'내 정보'};

  /* ---------- 고르기 목록 ---------- */
  function wineMeta(w){ return [w.s,w.c,w.r].filter(Boolean).join(' · ')+(w.n?' · 지금 매장에':'')+(w.o?' · 품절':'') }
  function item(kind,i,label,meta,checked){
    return `<li><label class="check"><input type="checkbox" data-pick="${kind}" value="${i}"${checked?' checked':''}><span>${label}${meta?` <span class="muted small">${meta}</span>`:''}</span></label></li>`;
  }
  function paintLists(sel){
    const since=ymd(new Date(kst().getTime()-(+el.days.value||7)*864e5));
    const NEW=D.wines.map((w,i)=>({w,i})).filter(x=>(x.w.a||'')>=since&&!x.w.o)
      .sort((a,b)=>(b.w.a||'').localeCompare(a.w.a||'')||(!!b.w.i-!!a.w.i)||(b.w.n-a.w.n));
    const PROMO=D.wines.map((w,i)=>({w,i})).filter(x=>x.w.p&&!x.w.o)
      .sort((a,b)=>(!!b.w.i-!!a.w.i)||((b.w.a||'')>=since)-((a.w.a||'')>=since)||(b.w.a||'').localeCompare(a.w.a||''));   // 사진 있는 와인 먼저
    const POSTS=D.posts.map((p,i)=>({p,i})).filter(x=>x.p.d>=since);
    const pick=(kind,i,def)=>sel?(sel[kind]||[]).includes(i):def;
    // 처음 체크: 사진 있는 새 와인 6개, 특가는 이번 기간에 열린 것 중 사진 있는 4개, 새 글 3편, 행사 전부
    let nNew=0,nPromo=0; const newDef=new Set();
    el.nnew.innerHTML=NEW.map(x=>item('new',x.i,esc(x.w.k),`${md(x.w.a)} · ${esc(wineMeta(x.w))}${x.w.i?'':' · 사진 없음'}`,pick('new',x.i,!!x.w.i&&nNew<6&&(newDef.add(x.i),++nNew)))).join('')||'<li class="muted small">이 기간에 새로 등록한 와인이 없어요.</li>';
    el.npromo.innerHTML=PROMO.slice(0,80).map(x=>item('promo',x.i,esc(x.w.k),`${esc(x.w.p)} · ${esc(wineMeta(x.w))}`,pick('promo',x.i,!!x.w.i&&!newDef.has(x.i)&&nPromo++<4))).join('')||'<li class="muted small">특가 딱지 붙은 와인이 없어요.</li>';
    el.posts.innerHTML=POSTS.map((x,k)=>item('post',x.i,esc(x.p.t),md(x.p.d),pick('post',x.i,k<3))).join('')||'<li class="muted small">이 기간에 새 글이 없어요.</li>';
    el.events.innerHTML=D.events.map((e,i)=>item('event',i,esc(e.t),esc(e.w),pick('event',i,true))).join('')||'<li class="muted small">다가오는 행사가 없어요.</li>';
    $('[data-na-nnew]').textContent=NEW.length?`${NEW.length}종`:'';
    $('[data-na-npromo]').textContent=PROMO.length?`${PROMO.length}종`:'';
  }
  const picked=kind=>[...box.querySelectorAll(`[data-pick="${kind}"]:checked`)].map(b=>+b.value);

  function fill(){
    paintLists(null);
    const nw=picked('new').map(i=>D.wines[i]);
    el.subject.value=nw.length?`이번 주 땡큐와인: ${nw[0].k}${nw.length>1?` 외 ${nw.length-1}종`:''} 새로 들어왔어요`.slice(0,80):'이번 주 땡큐와인 소식';
    el.intro.value='안녕하세요, 땡큐와인이에요.\n이번 주에 새로 소개하는 와인과 지금 열린 특가를 모아 왔어요. 마음에 드는 와인은 담아서 주문 요청만 남겨 주세요. 확인하고 바로 연락드릴게요.';
    el.outro.value='궁금한 와인은 이 메일에 답장하시거나 카톡으로 편하게 물어봐 주세요. 다음 주에 또 소식 전할게요 :)';
    render();
  }

  /* ---------- 메일 본문 ---------- */
  const H2=t=>`<h2 style="font-size:17px;line-height:1.4;color:#7a1f33;margin:28px 0 12px;font-weight:700">${t}</h2>`;
  const BTN=(href,t,solid)=>`<a href="${esc(utm(href))}" style="display:inline-block;margin:6px 6px 0 0;padding:10px 18px;border-radius:999px;font-size:14px;font-weight:700;text-decoration:none;${solid?'background:#7a1f33;color:#ffffff':'border:1px solid #7a1f33;color:#7a1f33'}">${t}</a>`;
  const para=t=>esc(t).split(/\n{2,}/).map(p=>`<p style="margin:0 0 12px">${p.replace(/\n/g,'<br>')}</p>`).join('');
  function wineRows(list,promo){
    return '<table role="presentation" width="100%" cellpadding="0" cellspacing="0">'+list.map(w=>`<tr>
<td width="76" valign="top" style="padding:8px 12px 8px 0">${w.i?`<a href="${esc(utm(w.u))}"><img src="${esc(abs(w.i))}" width="64" alt="" style="display:block;width:64px;height:auto;max-height:96px;object-fit:contain;border-radius:8px;border:1px solid #eee"></a>`:''}</td>
<td valign="top" style="padding:8px 0;border-bottom:1px solid #f1ecee"><a href="${esc(utm(w.u))}" style="color:#1a1316;text-decoration:none;font-weight:700">${esc(w.k)}</a>${w.e?`<br><span style="color:#6e6367;font-size:12px">${esc(w.e)}</span>`:''}<br><span style="color:#6e6367;font-size:13px">${esc(wineMeta(w))}</span>${promo&&w.p?` <span style="display:inline-block;padding:1px 8px;border-radius:999px;background:#f7edf0;color:#7a1f33;font-size:12px;font-weight:700">${esc(w.p)}</span>`:''}</td></tr>`).join('')+'</table>';
  }
  function bodyHtml(){   // 두 칸에 다 고른 와인은 새 와인 칸에만(특가 딱지와 함께)
    const ni=picked('new'), nw=ni.map(i=>D.wines[i]), pr=picked('promo').filter(i=>!ni.includes(i)).map(i=>D.wines[i]), ps=picked('post').map(i=>D.posts[i]), ev=picked('event').map(i=>D.events[i]);
    let h=para(el.intro.value.trim());
    if(nw.length) h+=H2('이번 주 새로 소개하는 와인')+wineRows(nw,true)+(nw.some(w=>w.p)?'<p style="margin:6px 0 0;color:#6e6367;font-size:13px">특가 딱지가 붙은 와인은 로그인하면 회원 특가가 보여요.</p>':'');
    if(pr.length) h+=H2('회원 특가로 열린 와인')+'<p style="margin:0 0 6px;color:#6e6367;font-size:13px">회원 특가는 로그인하면 와인마다 보여요.</p>'+wineRows(pr,true);
    if(nw.length||pr.length) h+=`<p style="margin:16px 0 0">${BTN('/wines/','와인 보고 담기',true)}${BTN('/login/?next=/wines/','로그인하고 회원 특가 보기',false)}</p>`;
    if(ps.length) h+=H2('새 글')+ps.map(p=>`<p style="margin:0 0 14px"><a href="${esc(utm(p.u))}" style="color:#1a1316;font-weight:700;text-decoration:none">${esc(p.t)}</a><br><span style="color:#6e6367;font-size:13px">${esc(p.l)}</span></p>`).join('');
    if(ev.length) h+=H2('다가오는 행사')+ev.map(e=>`<p style="margin:0 0 12px"><a href="${esc(/^https?:/.test(e.u)?e.u:utm(e.u))}" style="color:#1a1316;font-weight:700;text-decoration:none">${esc(e.t)}</a><br><span style="color:#6e6367;font-size:13px">${esc([e.w,e.p].filter(Boolean).join(' · '))}</span></p>`).join('');
    if(el.outro.value.trim()) h+='<div style="margin-top:24px">'+para(el.outro.value.trim())+'</div>';
    return h;
  }
  function render(){
    const sel={new:picked('new'),promo:picked('promo'),post:picked('post'),event:picked('event')};
    try{localStorage.setItem(DRAFT,JSON.stringify({at:Date.now(),days:el.days.value,subject:el.subject.value,intro:el.intro.value,outro:el.outro.value,sel}))}catch(e){}
    const doc=`<!doctype html><html><head><meta charset="utf-8"></head><body style="margin:0;background:#f6f2f3;font-family:'Apple SD Gothic Neo','Malgun Gothic',sans-serif">
<div style="max-width:600px;margin:16px auto;background:#fff;border-radius:14px;color:#1a1316;line-height:1.7">
<div style="padding:22px 28px 6px;font-size:13px;color:#6e6367"><b>받는 사람 메일함 제목:</b> (광고) ${esc(el.subject.value||'제목')}</div>
<div style="padding:8px 28px 4px"><span style="color:#7a1f33;font-size:20px;font-weight:700">땡큐와인</span><span style="color:#6e6367;font-size:13px"> · 이번 주 와인 소식</span></div>
<div style="padding:8px 28px 24px;font-size:15px">${bodyHtml()}</div>
<div style="padding:18px 28px 24px;border-top:1px solid #eee;font-size:12px;color:#6e6367">이 메일은 ○○○○년 ○월 ○일에 땡큐와인 뉴스레터(광고성 정보) 받기에 동의하신 분께 보내 드려요.<br>더 받지 않으려면 수신거부를 눌러 주세요. (보낸 곳·연락처·수신거부 링크는 보낼 때 자동으로 붙어요)</div>
</div></body></html>`;
    el.preview.srcdoc=doc;
    el.send.textContent=COUNT?`구독자 ${COUNT}명에게 보내기`:'구독자에게 보내기';
    el.send.disabled=!COUNT;
  }
  box.addEventListener('input',e=>{ if(e.target.closest('[data-na-subject],[data-na-intro],[data-na-outro]')) render(); });
  box.addEventListener('change',e=>{ if(e.target.closest('[data-pick]')) render(); });
  $('[data-na-fill]').addEventListener('click',fill);
  el.days.addEventListener('change',fill);

  function restore(){
    let d=null; try{d=JSON.parse(localStorage.getItem(DRAFT)||'null')}catch(e){}
    if(!d||Date.now()-d.at>3*864e5){fill();return}   // 사흘 넘은 초안은 새로 채워요
    el.days.value=d.days||'7'; paintLists(d.sel||{});
    el.subject.value=d.subject||''; el.intro.value=d.intro||''; el.outro.value=d.outro||''; render();
  }

  /* ---------- 서버 ---------- */
  const client=()=>window.TYMembers&&window.TYMembers.client;
  async function load(){
    const c=client(); if(!c) return;
    const {data:adm}=await c.rpc('is_admin'); if(adm!==true){box.hidden=true;return}
    box.hidden=false;
    const {count,error}=await c.from('ty_newsletter').select('email',{count:'exact',head:true}).is('unsub_at',null);
    if(error){el.count.textContent='(받는 사람 표가 아직 없어요: docs/supabase-newsletter.sql 을 먼저 실행)';COUNT=0;render();return}
    COUNT=count||0;
    el.count.textContent=`받는 사람 ${COUNT}명`;
    const {data:subs}=await c.from('ty_newsletter').select('email,source,agreed_at,user_id').is('unsub_at',null).order('agreed_at',{ascending:false}).limit(300);
    el.subs.innerHTML=(subs||[]).map(s=>`<li>${esc(s.email)} <span class="muted small">· ${esc(SRC[s.source]||s.source||'-')} · ${fmt(s.agreed_at)}${s.user_id?' · 회원':''}</span></li>`).join('')||'<li class="muted">아직 없어요.</li>';
    const {data:log}=await c.from('ty_nl_log').select('*').order('sent_at',{ascending:false}).limit(12);
    el.log.innerHTML=(log||[]).map(l=>`<li><b>${esc(l.subject)}</b> <span class="muted small">· ${fmt(l.sent_at)} · ${l.test?'내 메일 시험':'구독자'} ${l.sent}명${l.failed?` · 실패 ${l.failed}`:''}</span></li>`).join('')||'<li class="muted">아직 보낸 뉴스레터가 없어요.</li>';
    render();
  }

  async function send(test){
    const subject=el.subject.value.trim(), html=bodyHtml();
    if(!subject){el.msg.textContent='제목을 적어 주세요.';el.subject.focus();return}
    if(!test){
      if(night()){el.msg.textContent='밤 9시~아침 8시(한국 시간)엔 구독자에게 보낼 수 없어요(광고성 정보 야간 전송 제한). 아침 8시 이후에 보내 주세요.';return}
      if(!confirm(`뉴스레터를 구독자 ${COUNT}명에게 보낼까요?\n\n(광고) ${subject}\n\n보내면 되돌릴 수 없어요.`)) return;
    }
    const c=client(); const {data}=await c.auth.getSession(); const tk=data&&data.session&&data.session.access_token;
    if(!tk){el.msg.textContent='다시 로그인해 주세요.';return}
    const btns=[...box.querySelectorAll('[data-na-test],[data-na-send]')]; btns.forEach(b=>b.disabled=true);
    const WHY={night:'밤 9시~아침 8시엔 구독자에게 보낼 수 없어요.','not-admin':'관리자 계정이 아니에요.',login:'다시 로그인해 주세요.','no-mailer':'메일 보내는 계정(GMAIL_USER·GMAIL_APP_PASSWORD)이 Vercel 에 아직 없어요.','mail-auth':'지메일 앱 비밀번호가 맞지 않아요.','no-email':'관리자 계정에 이메일이 없어요.'};
    let sent=0,failed=0,offset=0,fails=[];
    try{
      for(let round=0;round<400;round++){
        el.msg.textContent=test?'내 메일로 보내는 중…':`보내는 중… ${sent}/${COUNT}`;
        const r=await fetch('/api/newsletter',{method:'POST',headers:{authorization:'Bearer '+tk,'content-type':'application/json'},body:JSON.stringify({subject,html,test,offset})});
        const j=await r.json().catch(()=>({}));
        if(!r.ok||!j.ok){ el.msg.textContent=`보내지 못했어요${sent?` (${sent}명까지는 보냈어요)`:''}. `+(WHY[j.reason]||j.detail||('오류 '+r.status)); break; }
        sent+=j.sent||0; failed+=j.failed||0; fails=fails.concat(j.failedTo||[]);
        if(test){ el.msg.textContent=`${j.to} 로 보냈어요. 메일함에서 모양을 확인해 보세요.`; break; }
        if(j.next==null){ el.msg.textContent=`구독자 ${sent}명에게 보냈어요.`+(failed?` ${failed}명은 실패했어요: ${fails.slice(0,10).join(', ')}`:''); break; }
        offset=j.next;
      }
      if(sent||failed) await c.from('ty_nl_log').insert({subject,test,sent,failed});
    }catch(e){ el.msg.textContent=`보내지 못했어요${sent?` (${sent}명까지는 보냈어요)`:''}. 인터넷 연결을 확인해 주세요.`; }
    finally{ btns.forEach(b=>b.disabled=false); load(); }
  }
  $('[data-na-test]').addEventListener('click',()=>send(true));
  el.send.addEventListener('click',()=>send(false));

  restore();
  const start=()=>{ if(!window.TYMembers){setTimeout(start,200);return} window.TYMembers.onAuth(u=>{ if(u) load(); else box.hidden=true; }); };
  start();
})();
