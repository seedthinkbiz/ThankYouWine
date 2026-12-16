/* 여경협 송년회 특가 주문서 (2026-12-16 도하)
   가입 없이: 와인 담기(장바구니 ty-cart 그대로) → 같은 페이지 주문서에 이름·휴대폰 → /api/submit kind 'order' → 도하에게 메일·시트 알림.
   결제는 여기서 하지 않아요(확인 문자 때 입금 계좌 안내).
   배송: 와인(무알콜 와인 포함) 한 번에 6병 이상 택배 무료배송(12/16 도하: 무료배송은 택배만, 퀵은 추가 비용, 선물 포장 별도), 12병 이상이면 와인 10% 추가 할인. 논알콜 칵테일(올카인드)은 한 병부터 무료배송.
   그보다 적은 와인은 택배 6,000원, 퀵은 거리에 따라. 매장 픽업은 배송비 없음. */
(function(){
  const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
  const box=$('[data-yk-order]'); if(!box) return;
  const REL=document.documentElement.getAttribute('data-rel')||'';
  const PHONE=(window.TYW&&window.TYW.phone)||'010-8078-7493';
  let D={}; try{D=JSON.parse(($('#yk-data')||{}).textContent||'{}')}catch(e){}
  const won=n=>Math.round(n).toLocaleString('ko-KR')+'원';
  const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const digits=s=>String(s||'').replace(/\D/g,'');
  const fmtPhone=s=>{const d=digits(s);return d.length===11?`${d.slice(0,3)}-${d.slice(3,7)}-${d.slice(7)}`:d.length===10?`${d.slice(0,3)}-${d.slice(3,6)}-${d.slice(6)}`:d};
  const list=$('[data-yk-list]',box), sumEl=$('[data-yk-sum]',box), form=$('[data-yk-form]',box), doneEl=$('[data-yk-done]',box);
  const bar=$('[data-yk-bar]'), barT=$('[data-yk-bar-t]'), addr=$('[data-yk-addr]',box);
  const Cart=()=>window.TYCart;
  const items=()=>Cart()?Cart().get():[];
  const getWay=()=>(($('input[name="y-get"]:checked',form)||{}).value)||'택배';

  function calc(){
    const v=items(); const way=getWay();
    let wineN=0, wineSum=0, mixSum=0, other=0;
    v.forEach(it=>{const d=D[it.k]; if(!d){other++;return}
      if(d.g==='mix') mixSum+=d.p*it.n; else {wineN+=it.n; wineSum+=d.p*it.n}});
    const disc=wineN>=12?Math.round(wineSum*0.1):0;
    let ship=0, shipTxt='';
    if(way==='매장 픽업') shipTxt='매장에서 받기';
    else if(way==='택배'){ if(wineN && wineN<6){ ship=6000; shipTxt='택배비'; } else shipTxt='무료배송(택배)'; }
    else shipTxt='퀵 비용은 거리에 따라 확인 문자로 알려 드려요';
    return {v,wineN,wineSum,mixSum,disc,ship,shipTxt,other,total:wineSum+mixSum-disc+ship,n:v.reduce((a,x)=>a+x.n,0)};
  }
  function line(it){
    const d=D[it.k]||{}, name=d.n||it.name||'와인';
    const pic=d.i?`<img src="${REL}${esc(d.i)}" alt="" width="48" height="80" loading="lazy">`:'<span class="ykni"></span>';
    const price=d.so?'<span class="ykso">품절이라 빼 주세요</span>':d.p?`${won(d.p*it.n)}`:'<span class="muted small">가격 확인 후 안내</span>';
    return `<li data-k="${esc(it.k)}">${pic}<div class="ykli"><b>${esc(name)}</b><div class="ykrow"><div class="qty"><button type="button" data-q="-1" aria-label="한 병 빼기">−</button><input type="text" inputmode="numeric" value="${it.n}" aria-label="병 수" readonly><button type="button" data-q="1" aria-label="한 병 더">+</button></div><span class="ykamt">${price}</span><button type="button" class="textlink" data-rm>빼기</button></div></div></li>`;
  }
  function paint(){
    /* 한정 수량(m): 담을 수 있는 병 수를 넘으면 맞춰 줘요 */
    const cur=items(); let fixed=false;
    cur.forEach(it=>{const d=D[it.k]; if(d&&d.m&&it.n>d.m){it.n=d.m;fixed=true}});
    if(fixed&&Cart()){ Cart().set(cur); return; }
    const c=calc();
    if(!c.v.length){
      list.innerHTML='<p class="muted">위에서 와인을 담아 주세요. 담은 와인이 여기에 보여요.</p>';
      sumEl.hidden=true; if(bar) bar.hidden=true; return;
    }
    list.innerHTML='<ul class="yklist">'+c.v.map(line).join('')+'</ul>';
    let h=`<div><span>상품 합계 (${c.n}병)</span><b>${won(c.wineSum+c.mixSum)}</b></div>`;
    if(c.disc) h+=`<div class="ykdisc"><span>와인 12병 이상 10% 추가 할인</span><b>−${won(c.disc)}</b></div>`;
    h+=`<div><span>${c.ship?'택배비':'배송'}</span><b>${c.ship?won(c.ship):esc(c.shipTxt)}</b></div>`;
    h+=`<div class="big"><span>결제하실 금액</span><b>${won(c.total)}${getWay()==='퀵'?' + 퀵비':''}${c.other?' + α':''}</b></div>`;
    if(c.wineN && c.wineN<6 && getWay()!=='매장 픽업') h+=`<p class="muted small">와인을 ${6-c.wineN}병 더 담으시면 택배 무료배송이에요.</p>`;
    else if(c.wineN>=6 && c.wineN<12) h+=`<p class="muted small">와인을 ${12-c.wineN}병 더 담으시면 10% 더 할인돼요.</p>`;
    if(c.other) h+=`<p class="muted small">특가 목록 밖의 와인 ${c.other}종은 가격을 확인해서 알려 드려요.</p>`;
    sumEl.innerHTML=h; sumEl.hidden=false;
    if(bar){ barT.textContent=`${c.n}병 담았어요 · ${won(c.total)}`; bar.hidden=false; }
  }
  list.addEventListener('click',e=>{
    const li=e.target.closest('[data-k]'); if(!li||!Cart()) return;
    const k=li.dataset.k, v=items(), it=v.find(x=>x.k===k); if(!it) return;
    const q=e.target.closest('[data-q]');
    if(q){ const d=D[k]||{}; it.n=Math.max(1,Math.min(d.m||99,it.n+(+q.dataset.q))); Cart().set(v); return; }
    if(e.target.closest('[data-rm]')) Cart().set(v.filter(x=>x.k!==k));
  });
  document.addEventListener('ty-cart',paint);
  window.addEventListener('storage',e=>{if(e.key==='ty-cart') paint()});
  const syncWay=()=>{const pick=getWay()==='매장 픽업'; addr.hidden=pick; $('#y-addr',form).required=!pick; paint();};
  $$('input[name="y-get"]',form).forEach(r=>r.addEventListener('change',syncWay));
  /* 주문서가 화면에 보이면 아래 막대는 숨겨요 */
  if(bar && 'IntersectionObserver' in window){
    new IntersectionObserver(es=>es.forEach(x=>document.body.classList.toggle('yk-atform',x.isIntersecting)),{threshold:.15}).observe(box);
  }
  const start=()=>{ syncWay(); };
  if(window.TYCart) start(); else document.addEventListener('DOMContentLoaded',start);

  form.addEventListener('submit',async e=>{
    e.preventDefault();
    const c=calc();
    if(!c.v.length){ list.scrollIntoView({behavior:'smooth',block:'center'}); return; }
    if(c.v.some(it=>D[it.k]&&D[it.k].so)){ list.scrollIntoView({behavior:'smooth',block:'center'}); return; }
    if(!form.checkValidity()){ form.reportValidity(); return; }
    const ph=$('#y-phone',form), phone=digits(ph.value);
    if(phone.length<9){ ph.setCustomValidity('휴대폰 번호를 확인해 주세요'); form.reportValidity(); ph.setCustomValidity(''); return; }
    const btn=$('[type="submit"]',form), old=btn.textContent; btn.disabled=true; btn.textContent='보내는 중…';
    const val=id=>($('#'+id,form).value||'').trim(), way=getWay();
    const wineLines=c.v.map(it=>{const d=D[it.k]; return `${(d&&d.n)||it.name} × ${it.n}병`+(d?` (${won(d.p*it.n)})`:' (가격 확인 필요)')}).join('\n');
    const fields={'주문 경로':'여경협 송년회 특가','이름':val('y-name'),'휴대폰':fmtPhone(phone),'와인':wineLines,'병 수':`${c.v.length}종 ${c.n}병`,
      '받는 방법':way,'받는 주소':way==='매장 픽업'?'':val('y-addr'),
      '금액':`상품 ${won(c.wineSum+c.mixSum)}`+(c.disc?` − 할인 ${won(c.disc)}`:'')+(c.ship?` + 택배비 ${won(c.ship)}`:'')+` = ${won(c.total)}`+(c.shipTxt&&!c.ship?` (${c.shipTxt})`:'')+(c.other?' + 목록 밖 와인 가격 확인':''),
      '남기실 말':val('y-note')};
    const text='[땡큐와인 주문]\n'+Object.entries(fields).filter(([,x])=>x).map(([k,x])=>`${k}: ${x}`).join('\n');
    try{
      const r=await fetch(REL+'api/submit',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({kind:'order',fields,items:c.v.map(it=>({k:it.k,n:it.n})),website:($('.hp input',form)||{}).value||'',page:location.pathname})});
      let j=null; try{j=await r.json()}catch(_){}
      if(!r.ok||!j||!j.ok) throw new Error((j&&j.reason)||'http-'+r.status);
      Cart().set([]);
      form.hidden=true;
      doneEl.innerHTML=`<b>주문을 접수했어요</b><p>${esc(fmtPhone(phone))}(으)로 확인 문자와 입금 계좌를 보내 드릴게요. 입금이 확인되면 바로 보내 드려요.</p><pre class="donelist"></pre>`;
      $('.donelist',doneEl).textContent=wineLines+'\n'+fields['금액'];
      doneEl.hidden=false; doneEl.scrollIntoView({behavior:'smooth',block:'center'});
    }catch(err){
      doneEl.innerHTML=`<b>자동 접수가 잠시 안 돼요</b><p class="small muted">아래 내용을 문자로 보내 주시면 바로 확인해 드릴게요. 담은 와인은 그대로 있어요.</p><pre></pre><div class="ctas"><a class="btn wine sm" href="sms:${PHONE.replace(/-/g,'')}?body=${encodeURIComponent(text)}">문자로 보내기</a><button class="btn line sm" type="button" data-back>돌아가기</button></div>`;
      $('pre',doneEl).textContent=text;
      $('[data-back]',doneEl).onclick=()=>{doneEl.hidden=true;form.hidden=false};
      form.hidden=true; doneEl.hidden=false;
    }finally{ btn.disabled=false; btn.textContent=old; }
  });
})();
