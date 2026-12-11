/* 땡큐와인 설·연말연초 선물세트 예약 (2026-12-11)
   세트 카드의 수량 → 아래 예약 폼 요약 → /api/submit kind 'giftset'. 결제 없음.
   고른 수량은 이 브라우저에만 잠깐 저장해요(localStorage 'ty-giftset'). */
(function(){
  const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
  const CFG=window.TYW||{}, PHONE=CFG.phone||'';
  const REL=document.documentElement.getAttribute('data-rel')||'';
  const KEY='ty-giftset';
  const cards=$$('.gs[data-gs]'); if(!cards.length) return;
  const won=n=>n.toLocaleString('ko-KR')+'원';
  const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let saved={}; try{saved=JSON.parse(localStorage.getItem(KEY)||'{}')||{}}catch(e){}

  const inp=c=>$('.qty input',c);
  const clamp=v=>Math.max(0,Math.min(999,parseInt(v,10)||0));
  cards.forEach(c=>{
    const i=inp(c); if(saved[c.dataset.gs]) i.value=clamp(saved[c.dataset.gs]);
    $$('.qty button',c).forEach(b=>b.addEventListener('click',()=>{i.value=clamp(+i.value+(+b.dataset.d));update()}));
    i.addEventListener('input',()=>update()); i.addEventListener('change',()=>{i.value=clamp(i.value);update()});
  });

  function picked(){
    return cards.map(c=>({id:c.dataset.gs,name:c.dataset.name,price:+c.dataset.price||0,n:clamp(inp(c).value)})).filter(x=>x.n>0);
  }
  const sum=$('[data-gs-sum]'), bar=$('[data-gs-bar]'), barT=$('[data-gs-bar-t]');
  function update(){
    const p=picked(), store={};
    p.forEach(x=>{store[x.id]=x.n});
    try{localStorage.setItem(KEY,JSON.stringify(store))}catch(e){}
    cards.forEach(c=>c.classList.toggle('on',clamp(inp(c).value)>0));
    const sets=p.reduce((a,x)=>a+x.n,0), total=p.reduce((a,x)=>a+x.price*x.n,0);
    if(!p.length){
      sum.innerHTML='<p class="muted">위에서 세트 수량을 골라 주세요.</p>'; bar.hidden=true; return;
    }
    sum.innerHTML='<b>고른 세트</b><ul>'+p.map(x=>`<li><span>${esc(x.name)}</span><span>${x.n}세트</span></li>`).join('')+'</ul>'+
      `<p class="gstotal">모두 <b>${sets}세트</b> <span class="muted small">· 소비자가 기준 ${won(total)}. 실제 금액은 견적으로 보내 드려요.</span></p>`;
    barT.textContent=`${sets}세트 골랐어요`;
    bar.hidden=false;
  }

  // 고르기 칩
  const chips=$('#gs-chips');
  if(chips) chips.addEventListener('click',e=>{
    const b=e.target.closest('.chip'); if(!b) return;
    $$('.chip',chips).forEach(x=>x.setAttribute('aria-pressed',String(x===b)));
    const f=b.dataset.f||'';
    cards.forEach(c=>{
      const pr=+c.dataset.price||0, g=c.dataset.group;
      let show=true;
      if(f==='g1') show=g==='1'; else if(f==='g2') show=g==='2';
      else if(f==='p1') show=pr>0&&pr<=60000; else if(f==='p2') show=pr>60000&&pr<150000; else if(f==='p3') show=!pr||pr>=150000;
      c.hidden=!show;
    });
  });

  // 예약 폼이 화면에 보이면 아래 띠는 숨겨요
  const rsv=$('#rsv');
  if(rsv&&'IntersectionObserver' in window){
    new IntersectionObserver(es=>{es.forEach(en=>document.body.classList.toggle('gs-atform',en.isIntersecting))},{threshold:0.05}).observe(rsv);
  }

  const f=$('#f-giftset'), done=f&&f.parentElement.querySelector('.done');
  if(f) f.addEventListener('submit',async e=>{
    e.preventDefault();
    const p=picked();
    if(!p.length){ sum.innerHTML='<p class="gswarn">세트를 하나 이상 골라 주세요. 위 카드에서 + 를 누르면 돼요.</p>'; $('#sets').scrollIntoView({behavior:'smooth'}); return; }
    if(!f.checkValidity()){ f.reportValidity(); return; }
    const v=id=>{const el=document.getElementById(id);return el?el.value.trim():''};
    const sets=p.reduce((a,x)=>a+x.n,0), total=p.reduce((a,x)=>a+x.price*x.n,0);
    const fields={
      '이름(회사)':v('gs-name'),'휴대폰':v('gs-phone'),
      '예약 세트':p.map(x=>`${x.name} × ${x.n}`).join('\n'),
      '세트 수':sets+'세트','소비자가 합계':won(total),
      '받으실 날':v('gs-date'),'받는 방법':v('gs-how'),'세금계산서':v('gs-tax'),'쇼핑백':v('gs-bag'),'남기실 말':v('gs-note')
    };
    Object.keys(fields).forEach(k=>{if(!fields[k]) delete fields[k]});
    const btn=f.querySelector('[type="submit"]'), old=btn.textContent; btn.disabled=true; btn.textContent='보내는 중…';
    const text='[선물세트 예약]\n'+Object.entries(fields).map(([k,x])=>k+': '+x).join('\n');
    try{
      const r=await fetch(REL+'api/submit',{method:'POST',headers:{'content-type':'application/json'},
        body:JSON.stringify({kind:'giftset',fields,items:p.map(x=>({k:x.id,n:x.n})),website:(f.querySelector('.hp input')||{}).value||'',page:location.pathname})});
      let j=null; try{j=await r.json()}catch(_){}
      if(!r.ok||!j||!j.ok) throw new Error('fail');
      f.hidden=true; sum.hidden=true;
      done.innerHTML=`<b>예약이 접수됐어요</b><p>${sets}세트 예약을 받았어요. 수량을 확인하고 영업일 하루 안에 견적을 카톡이나 문자로 보내 드릴게요. 결제는 그때 안내해 드려요.</p>`;
      done.hidden=false; bar.hidden=true;
      try{localStorage.removeItem(KEY)}catch(_){}
      done.scrollIntoView({behavior:'smooth',block:'center'});
    }catch(err){
      f.hidden=true;
      done.innerHTML=`<div class="fallback"><b>예약 내용을 직접 보내 주세요</b><p class="small muted">지금은 자동 접수가 잠시 안 돼요. 아래 내용을 문자나 카카오톡(${esc(PHONE)})으로 보내 주시면 바로 봐 드릴게요.</p><pre></pre><div class="acts"><a class="btn wine sm" data-sms>문자로 보내기</a><button class="btn line sm" type="button" data-copy>내용 복사</button><button class="btn line sm" type="button" data-back>폼으로 돌아가기</button></div></div>`;
      $('pre',done).textContent=text;
      $('[data-sms]',done).href='sms:'+PHONE.replace(/-/g,'')+'?body='+encodeURIComponent(text);
      $('[data-copy]',done).onclick=function(){navigator.clipboard&&navigator.clipboard.writeText(text).then(()=>{this.textContent='복사했어요'})};
      $('[data-back]',done).onclick=()=>{done.hidden=true;f.hidden=false};
      done.hidden=false; done.scrollIntoView({behavior:'smooth',block:'center'});
    }finally{btn.disabled=false;btn.textContent=old}
  });
  update();
})();
