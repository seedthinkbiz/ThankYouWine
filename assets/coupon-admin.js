/* 관리자 화면(/admin/) 5번 '쿠폰' (2026-12-23 도하)
   - 관리자 계정일 때만 보여요(is_admin). 쿠폰별 사용 기록(주문 요청에 붙어 온 것)을 보고, 주문이 취소되면 '되돌리기'로 그 번호가 다시 쓸 수 있게 해요.
   - 표: ty_coupons · ty_coupon_uses (docs/supabase-coupons.sql). 쿠폰 켜기·끄기도 여기서 해요. 새 쿠폰은 비서실에 말하면 만들어 드려요. */
(function(){
  'use strict';
  const box=document.querySelector('[data-cp-admin]'); if(!box) return;
  const $=(s,r)=>(r||box).querySelector(s);
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const won=n=>Number(n).toLocaleString('ko-KR')+'원';
  const fmtPhone=s=>{const d=String(s||'').replace(/\D/g,'');return d.length===11?`${d.slice(0,3)}-${d.slice(3,7)}-${d.slice(7)}`:d};
  const fmtT=t=>{const d=new Date(t);return isNaN(d)?'':`${d.getMonth()+1}/${d.getDate()} ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`};
  const client=()=>window.TYMembers&&window.TYMembers.client;
  const msg=$('[data-cp-msg]'), list=$('[data-cp-list]'), count=$('[data-cp-count]');
  let CPS=[], USES=[];
  box.hidden=true;
  async function load(){
    const c=client(); if(!c) return;
    let adm=null; try{ adm=(await c.rpc('is_admin')).data; }catch(e){}
    if(adm!==true){ box.hidden=true; return; }
    box.hidden=false;
    const [a,b]=await Promise.all([c.from('ty_coupons').select('*').order('created_at',{ascending:false}),
      c.from('ty_coupon_uses').select('*').order('created_at',{ascending:false}).limit(3000)]);
    if(a.error||b.error){ const e=a.error||b.error; list.innerHTML=`<p class="muted small">${(e.code==='PGRST205'||e.code==='42P01')?"서버에 쿠폰 표가 아직 없어요. docs/supabase-coupons.sql 을 Supabase 에서 한 번 실행하면 쓸 수 있어요.":'불러오지 못했어요. '+esc(e.message||'')}</p>`; return; }
    CPS=a.data||[]; USES=b.data||[]; render();
  }
  function render(){
    const live=USES.filter(u=>!u.cancelled_at);
    count.textContent=CPS.length?`사용 ${live.length}건`:'';
    list.innerHTML=CPS.map(cp=>{
      const us=USES.filter(u=>u.code===cp.code), n=us.filter(u=>!u.cancelled_at).length;
      const rows=us.map(u=>`<li class="${u.cancelled_at?'muted':''}"><b>${esc(u.name||'이름 없음')}</b> ${esc(fmtPhone(u.phone))} · ${fmtT(u.created_at)}${u.member_total!=null?` · 회원 특가 ${won(u.member_total)}${u.discount?` → −${won(u.discount)}`:''}`:' · 비회원(금액 확인 후 할인)'}
        <br><span class="small muted">${esc(u.wines).replace(/\n/g,' / ')}</span>
        <br>${u.cancelled_at?`<span class="small">되돌림 ${fmtT(u.cancelled_at)}</span> <button class="textlink" type="button" data-cp-restore="${u.id}">다시 사용으로</button>`:`<button class="textlink" type="button" data-cp-cancel="${u.id}">되돌리기(주문 취소됨)</button>`}</li>`).join('');
      return `<div class="aorder"><p><b>${esc(cp.code)}</b> ${esc(cp.title)} · ${cp.pct}%${cp.max_off?` 최대 ${won(cp.max_off)}`:''}${cp.min_total?` · ${won(cp.min_total)} 이상`:''} · ${esc(cp.ends_on)}까지 · 번호당 ${cp.per_phone}번
        · <b>${cp.active?'켜짐':'꺼짐'}</b> <button class="textlink" type="button" data-cp-toggle="${esc(cp.code)}">${cp.active?'끄기':'켜기'}</button></p>
        <p class="small muted">손님 링크: https://thankyouwine.com/wines/?coupon=${esc(cp.code)} (들어오면 장바구니에 코드가 자동으로 들어가요)${cp.note?' · '+esc(cp.note):''}</p>
        <p class="small">사용 ${n}건</p>${rows?`<ul class="cplist">${rows}</ul>`:''}</div>`;
    }).join('')||'<p class="muted small">아직 쿠폰이 없어요.</p>';
  }
  box.addEventListener('click',async e=>{
    const c=client(); if(!c) return;
    const t=e.target.closest('[data-cp-cancel],[data-cp-restore],[data-cp-toggle]'); if(!t) return;
    let r;
    if(t.dataset.cpCancel) r=await c.from('ty_coupon_uses').update({cancelled_at:new Date().toISOString()}).eq('id',+t.dataset.cpCancel);
    else if(t.dataset.cpRestore) r=await c.from('ty_coupon_uses').update({cancelled_at:null}).eq('id',+t.dataset.cpRestore);
    else { const cp=CPS.find(x=>x.code===t.dataset.cpToggle); if(!cp) return; r=await c.from('ty_coupons').update({active:!cp.active}).eq('code',cp.code); }
    msg.textContent=r&&r.error?'바꾸지 못했어요. '+(r.error.message||''):'바꿨어요.';
    await load();
  });
  const start=()=>{ if(!window.TYMembers){ setTimeout(start,200); return; } window.TYMembers.onAuth(u=>{ if(u) load(); else box.hidden=true; }); };
  start();
})();
