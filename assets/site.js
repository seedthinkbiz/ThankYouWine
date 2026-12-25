/* 땡큐와인 공통 스크립트: 메뉴, 문의 팝업, 블로그 분류 필터·네이버 새 글, 견적·문의 폼 */
(function(){
  'use strict';
  const REL=document.documentElement.getAttribute('data-rel')||'';
  const PAGE=document.documentElement.hasAttribute('data-preview')?'index.html':'';
  const CFG=window.TYW||{};
  const PHONE=CFG.phone||'010-8078-7493';
  const $=(s,r)=>(r||document).querySelector(s);
  const $$=(s,r)=>[...(r||document).querySelectorAll(s)];
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

  /* ---------- 메뉴 ---------- */
  const navbtn=$('.navbtn'), nav=$('.nav');
  if(navbtn&&nav){
    navbtn.addEventListener('click',()=>{const open=nav.classList.toggle('open');navbtn.setAttribute('aria-expanded',String(open))});
    document.addEventListener('click',e=>{if(!nav.contains(e.target)&&!navbtn.contains(e.target)){nav.classList.remove('open');navbtn.setAttribute('aria-expanded','false')}});
  }
  $$('.year').forEach(el=>el.textContent=new Date().getFullYear());

  /* ---------- 복사 ---------- */
  async function copyText(btn,text){
    const old=btn.textContent;
    try{await navigator.clipboard.writeText(text);btn.textContent='복사됐어요'}
    catch(e){
      const ta=document.createElement('textarea');ta.value=text;ta.setAttribute('readonly','');ta.style.position='fixed';ta.style.left='-9999px';document.body.appendChild(ta);ta.select();
      let ok=false;try{ok=document.execCommand('copy')}catch(err){}
      document.body.removeChild(ta);btn.textContent=ok?'복사됐어요':'길게 눌러 복사해 주세요';
    }
    setTimeout(()=>{btn.textContent=old},1800);
  }
  document.addEventListener('click',e=>{
    const b=e.target.closest('[data-copy-text]'); if(!b) return;
    e.preventDefault(); copyText(b,b.getAttribute('data-copy-text'));
  });

  /* ---------- 문의 팝업 ---------- */
  const cd=$('#contact');
  if(cd){
    $$('[data-contact]').forEach(el=>el.addEventListener('click',e=>{e.preventDefault();if(!cd.open) cd.showModal();}));
    $('#cd-close').addEventListener('click',()=>cd.close());
    cd.addEventListener('click',e=>{if(e.target===cd) cd.close()});
    if(location.hash==='#contact'){try{cd.showModal()}catch(e){}}
  }


  /* ---------- 장바구니 (2026-11-30 도하) ----------
     이 브라우저에만 저장(와인 키·이름·병 수). 가격은 저장하지 않아요. 주문 요청은 장바구니 화면(cart/)에서. */
  const CART_KEY='ty-cart';
  const Cart={
    get(){try{const v=JSON.parse(localStorage.getItem(CART_KEY)||'[]');return Array.isArray(v)?v.filter(x=>x&&x.k&&x.n>0):[]}catch(e){return[]}},
    set(v){try{localStorage.setItem(CART_KEY,JSON.stringify(v))}catch(e){} Cart.paint(); document.dispatchEvent(new CustomEvent('ty-cart'));},
    add(k,name,n){const v=Cart.get(); const it=v.find(x=>x.k===k); if(it) it.n=Math.min(99,it.n+(n||1)); else v.push({k,name:String(name||'').slice(0,80),n:n||1}); Cart.set(v);},
    count(){return Cart.get().reduce((a,x)=>a+x.n,0)},
    paint(){const n=Cart.count(); $$('[data-cart-n]').forEach(el=>{el.textContent=n>99?'99+':n; el.hidden=!n});
      $$('[data-cart-link]').forEach(a=>a.setAttribute('aria-label',n?`장바구니 ${n}병`:'장바구니'));},
  };
  window.TYCart=Cart;
  Cart.paint();
  /* 쿠폰 링크(2026-12-23 도하): ?coupon=코드 로 들어오면 이 브라우저에 기억해 두고, 장바구니 주문 요청 때 자동으로 넣어요 */
  try{ const c0=(new URLSearchParams(location.search).get('coupon')||'').toUpperCase().replace(/[^A-Z0-9]/g,'').slice(0,20);
    if(c0) localStorage.setItem('ty-coupon',JSON.stringify(c0)); }catch(e){}
  window.addEventListener('storage',e=>{if(e.key===CART_KEY) Cart.paint()});
  let toastT=null;
  function cartToast(name){
    let t=$('.carttoast'); if(!t){t=document.createElement('div');t.className='carttoast';t.setAttribute('role','status');document.body.appendChild(t);}
    t.innerHTML=$('[data-yk-order]')?`<span><b>${esc(name)}</b> 담았어요</span><a class="textlink" href="#order">주문서 보기 ↓</a>`:`<span><b>${esc(name)}</b> 담았어요</span><a class="textlink" href="${REL}cart/${PAGE}">장바구니 보기 →</a>`;
    t.classList.add('on'); clearTimeout(toastT); toastT=setTimeout(()=>t.classList.remove('on'),3200);
  }
  document.addEventListener('click',e=>{
    const b=e.target.closest('[data-cart-add]'); if(!b) return;
    e.preventDefault(); e.stopPropagation();
    Cart.add(b.dataset.cartAdd,b.dataset.cartName,1);
    const old=b.dataset.label||b.textContent; b.dataset.label=old; b.textContent='담았어요 ✓'; b.classList.add('added');
    setTimeout(()=>{b.textContent=old;b.classList.remove('added')},1600);
    cartToast(b.dataset.cartName||'와인');
  },true);

  /* ---------- 와인 목록: 검색·나라·스타일·재고 필터, 가격 문의 때 와인 이름 보여 주기 ---------- */
  const wl=$('#wlist');
  if(wl){
    const q=$('#wq'), cs=$('#wcountry'), nw=$('#wnow'), wc=$('#wchips'), cnt=$('#wcount'), emp=$('#wempty');
    let style='';
    const norm=t=>String(t||'').toLowerCase().replace(/\s+/g,'');
    const run=()=>{
      const words=String(q.value||'').toLowerCase().split(/\s+/).filter(Boolean).map(norm);
      let n=0;
      $$('.wine',wl).forEach(li=>{
        const hay=norm(li.dataset.q);
        const ok=(!style||li.dataset.style===style)&&(!cs.value||li.dataset.country===cs.value)&&(!nw.checked||li.dataset.now==='1')&&words.every(w=>hay.includes(w));
        li.hidden=!ok; if(ok) n++;
      });
      cnt.textContent=n+'종'; emp.hidden=n>0;
    };
    q.addEventListener('input',run); const q0=new URLSearchParams(location.search).get('q'); if(q0){q.value=q0;run();} cs.addEventListener('change',run); nw.addEventListener('change',run);
    wc.addEventListener('click',e=>{const b=e.target.closest('.chip'); if(!b) return; style=b.dataset.style||''; $$('.chip',wc).forEach(x=>x.setAttribute('aria-pressed',String(x===b))); run();});
    const dlg=$('#contact');
    if(dlg){
      const box=document.createElement('p'); box.className='cdwine'; box.hidden=true;
      const t=document.createElement('span');
      const c=document.createElement('button'); c.type='button'; c.className='btn line sm'; c.style.marginLeft='8px';
      box.append(t,c); $('.cdbody',dlg).prepend(box);
      c.addEventListener('click',()=>{try{navigator.clipboard.writeText(c.dataset.copy);c.textContent='복사했어요'}catch(_){}});
      wl.addEventListener('click',e=>{
        const b=e.target.closest('[data-wine]'); if(!b) return;
        t.textContent='문의할 와인: '+b.dataset.wine; c.textContent='이름 복사'; c.dataset.copy=b.dataset.wine+' 가격 문의드려요'; box.hidden=false;
      },true);
      dlg.addEventListener('close',()=>{box.hidden=true});
    }
  }


  /* ---------- 와인 카드: 와인 이름·사진을 누르면 크게 보기 (11/25 도하) ---------- */
  if($('.wine [data-wcard]')||$('#wlist')){
    const wd=document.createElement('dialog'); wd.className='cd wcard'; wd.setAttribute('aria-label','와인 카드');
    document.body.appendChild(wd);
    let src=null;
    const open=li=>{
      src=li; const c=li.cloneNode(true); c.hidden=false; c.classList.add('big');
      $$('[data-wcard]',c).forEach(b=>{const h=document.createElement('span'); h.textContent=b.textContent; b.replaceWith(h);});
      $$('[id]',c).forEach(x=>x.removeAttribute('id'));
      if(li.dataset.page){ const acts=$('.wacts',c);
        const sh=document.createElement('button'); sh.type='button'; sh.className='btn line sm wshare'; sh.textContent='링크 보내기';
        sh.dataset.share=new URL(li.dataset.page,location.href).href; sh.dataset.title=(($('h3',c)||{}).textContent||'').trim();
        const a=document.createElement('a'); a.className='textlink'; a.href=li.dataset.page; a.textContent='자세한 정보 보기 →';
        if(acts){ const ct=$('[data-contact]',acts); ct?ct.after(sh):acts.prepend(sh); acts.append(a); } }
      wd.innerHTML='<button type="button" class="wclose" aria-label="닫기">×</button>'; wd.append(c);
      lock();
      try{wd.showModal()}catch(_){wd.setAttribute('open','')}
      const cb=$('.wclose',wd); if(cb) cb.focus({preventScroll:true});
    };
    /* 카드가 열려 있는 동안 뒤 화면을 그 자리에 고정, 닫으면 원래 자리로(11/25 도하) */
    let sy=null;
    const lock=()=>{ if(sy!==null) return; sy=window.scrollY; const b=document.body.style;
      b.position='fixed'; b.top=(-sy)+'px'; b.left='0'; b.right='0'; b.width='100%'; };
    const unlock=()=>{ if(sy===null) return; const y=sy; sy=null; const b=document.body.style;
      b.position=b.top=b.left=b.right=b.width='';
      const h=document.documentElement, sb=h.style.scrollBehavior; h.style.scrollBehavior='auto'; window.scrollTo(0,y); h.style.scrollBehavior=sb; };
    wd.addEventListener('close',unlock);
    document.addEventListener('click',e=>{
      if(wd.contains(e.target)) return;
      const t=e.target.closest('.wine [data-wcard], .wine .wimg'); if(!t) return;
      const li=t.closest('.wine'); if(!li||li.classList.contains('mywine')) return;
      e.preventDefault(); open(li);
    });
    wd.addEventListener('click',e=>{
      if(e.target===wd||e.target.closest('.wclose')){wd.close();return}
      const ct=e.target.closest('[data-contact]');
      if(ct){ e.preventDefault(); wd.close();
        const orig=src&&($('#wlist .wine[data-key="'+src.dataset.key+'"] [data-contact]')||$('[data-contact]',src));
        if(orig) orig.click(); else { const d=$('#contact'); if(d&&!d.open) d.showModal(); }
      }
    });
    const k0=new URLSearchParams(location.search).get('w');
    if(k0){ const li=$('#wlist .wine[data-key="'+k0.replace(/[^\w]/g,'')+'"]'); if(li) setTimeout(()=>open(li),50); }
  }


  /* ---------- 와인 링크 보내기: 휴대폰은 공유 창(카톡 등), PC는 주소 복사 (11/25 도하) ---------- */
  document.addEventListener('click',async e=>{
    const b=e.target.closest('[data-share]'); if(!b) return; e.preventDefault();
    const url=b.dataset.share, title=(b.dataset.title||document.title)+' · 땡큐와인';
    const done=t=>{ const o=b.textContent; b.textContent=t; b.disabled=true; setTimeout(()=>{b.textContent=o; b.disabled=false},1800); };
    if(navigator.share && matchMedia('(pointer:coarse)').matches){ try{ await navigator.share({title,url}); return }catch(err){ if(err&&err.name==='AbortError') return } }
    try{ await navigator.clipboard.writeText(url); done('주소를 복사했어요') }
    catch(_){ window.prompt('이 주소를 복사해서 보내 주세요',url) }
  });

  /* ---------- 와인 추천기: 자리·음식·맛 세 가지로 매장 와인 3병 고르기 ---------- */
  const wp=$('#wpick'), wlist=$('#wlist');
  if(wp&&wlist){
    const sel={occ:null,food:null,taste:null};
    const msg=$('#wpickmsg'), out=$('#wpickout'), res=$('#wpickres');
    $$('.pq',wp).forEach(g=>g.addEventListener('click',e=>{
      const b=e.target.closest('.chip'); if(!b) return;
      sel[g.dataset.q]=b.dataset.v;
      $$('.chip',g).forEach(x=>x.setAttribute('aria-pressed',String(x===b)));
      msg.textContent='';
    }));
    const score=(li,np)=>{
      const [body,sw,food,flags='']=(li.dataset.tags||'').split(' ');
      const st=li.dataset.style, occ=sel.occ, f=sel.food, t=sel.taste;
      if(occ==='N'){ if(st!=='논알콜') return -99; } else if(st==='논알콜') return -99;
      if(t==='s'&&sw==='d') return -99;
      let s=0;
      if(occ==='G'&&flags.includes('G')) s+=4;
      if(occ==='P'&&flags.includes('P')) s+=4;
      if(occ==='H'&&!flags.includes('G')) s+=1.5;
      if(f){ if(food.includes(f)) s+=4; else s-=1; }
      const sweetOK=(t==='s')||(f==='D');
      if(t==='s'){ s+= sw==='s'?4: sw==='o'?2:-2; }
      else if(t){ const o='lmf', d=Math.abs(o.indexOf(body)-o.indexOf(t)); s+= d===0?3: d===1?1:-1; }
      if(sw==='s'&&!sweetOK) s-=4;
      if(f==='D'&&sw!=='s') s-=2;
      if(!np) s+=(+li.dataset.push||0)*1.75;
      if(li.querySelector('.wimg img')) s+=.5;
      return s+Math.random()*.6;
    };
    const go=()=>{
      if(!sel.occ||sel.food===null||sel.taste===null){ msg.textContent='세 가지 질문에 하나씩 골라 주세요.'; return; }
      const cand=$$('.wine[data-now="1"][data-tags]',wlist).map(li=>[score(li),li]).filter(x=>x[0]>-50).sort((a,b)=>b[0]-a[0]);
      const picked=[], seen=new Set();
      for(const [,li] of cand){ const k=(li.querySelector('h3').textContent||'').split(' ')[0]; if(seen.has(k)) continue; seen.add(k); picked.push(li); if(picked.length===3) break; }
      if(!picked.some(li=>li.dataset.push==='3')){
        const must=cand.filter(([,li])=>li.dataset.push==='3').map(([,li])=>[score(li,1),li]).filter(x=>x[0]>=2).sort((a,b)=>b[0]-a[0])[0];
        if(must){ picked.pop(); picked.unshift(must[1]); }
      }
      res.replaceChildren(...picked.map(li=>{ const c=li.cloneNode(true); c.hidden=false; return c; }));
      out.hidden=false; msg.textContent='';
      res.scrollIntoView({behavior:'smooth',block:'start'});
    };
    $('#wpickbtn').addEventListener('click',go);
    $('#wpickagain').addEventListener('click',()=>{ out.hidden=true; Object.keys(sel).forEach(k=>{sel[k]=null}); $$('.chip',wp).forEach(x=>x.setAttribute('aria-pressed','false')); wp.scrollIntoView({behavior:'smooth',block:'start'}); });
    res.addEventListener('click',e=>{
      const b=e.target.closest('[data-contact]'); if(!b) return;
      e.preventDefault();
      const o=$$('[data-wine]',wlist).find(x=>x.dataset.wine===b.dataset.wine); if(o) o.click();
    });
  }


  /* ---------- 심리테스트 결과 카드 이미지 + 링크 (11/26 도하: 이미지만 말고 링크도 같이)
     카톡은 사진과 함께 보낸 글을 빼 버리는 경우가 있어서, 누르는 순간 링크를 복사해 두고 사진 공유 뒤 붙여넣기 안내.
     iOS는 누른 직후에만 공유 창을 열 수 있어서 결과가 나오면 이미지를 미리 받아 둬요. ---------- */
  const timgCache={};
  const tPrefetch=src=>timgCache[src]||(timgCache[src]=fetch(src).then(r=>{ if(!r.ok) throw 0; return r.blob(); }));
  const tNote=(b,msg)=>{ let n=b.closest('.tcard').querySelector('.tsharenote'); if(!n){ n=document.createElement('p'); n.className='tsharenote'; n.setAttribute('aria-live','polite'); b.closest('.tacts').after(n); } n.textContent=msg; n.hidden=false; };
  document.addEventListener('click',async e=>{
    const b=e.target.closest('[data-timg]'); if(!b) return; e.preventDefault();
    const url=b.dataset.url, src=b.dataset.timg;
    const fname='thankyouwine-'+(src.match(/taste\/(\w+)\.jpg/)||[,'wine'])[1]+'.jpg';
    let copied=false;
    try{ navigator.clipboard.writeText(url).then(()=>{copied=true},()=>{}); }catch(_){}
    const msg='나는 '+b.dataset.name+'! 너는 어떤 와인 유형이야? 테스트하고 우리 궁합 보기 👉 '+url;
    const after=()=>tNote(b,'링크도 복사해 뒀어요. 사진을 보낸 뒤 대화창에 붙여넣기 하면 친구가 바로 테스트하고 궁합을 볼 수 있어요.');
    let blob=null; try{ blob=await tPrefetch(src); }catch(_){}
    if(blob){
      const file=new File([blob],fname,{type:'image/jpeg'});
      if(navigator.canShare&&navigator.canShare({files:[file]})){
        try{ await navigator.share({files:[file],text:msg}); after(); return; }
        catch(err){ if(err&&err.name==='AbortError'){ after(); return; } }
      }
      const u=URL.createObjectURL(blob), a=document.createElement('a'); a.href=u; a.download=fname; document.body.appendChild(a); a.click(); a.remove(); setTimeout(()=>URL.revokeObjectURL(u),4000);
    } else { const a=document.createElement('a'); a.href=src; a.download=fname; document.body.appendChild(a); a.click(); a.remove(); }
    setTimeout(()=>tNote(b,copied?'이미지를 저장하고 링크도 복사해 뒀어요. 이미지와 함께 링크를 붙여넣기 해서 보내 주세요.':'이미지를 저장했어요. 이 링크도 함께 보내 주세요: '+url),60);
  });

  /* ---------- 와인 심리테스트 (/taste/): 8문항 → 8유형, 결과는 ?r=유형 주소로 공유 ---------- */
  const tq=$('#tqs');
  if(tq){
    const qs=$$('.tq',tq), intro=$('#tintro'), box=$('#tbox'), fill=$('#tbarfill'), back=$('#tback'), more=$('#tmore');
    const res=$$('.tres'), ans=[];
    const show=i=>{ qs.forEach((q,j)=>q.hidden=j!==i); fill.style.width=(i/qs.length*100)+'%'; back.hidden=i===0; };
    let TD={}; try{ TD=JSON.parse($('#tdata').textContent) }catch(_){}
    const from=((new URLSearchParams(location.search).get('from'))||'').replace(/[^\w]/g,'');
    const compat=k=>{   // 친구 링크(?from=)로 와서 테스트한 경우: 둘의 궁합
      $$('[data-compat]').forEach(el=>{ el.hidden=true; el.textContent=''; });
      if(!from||!TD.names||!TD.names[from]) return;
      const c=TD.compat[k+'|'+from], el=$('#t-'+k+' [data-compat]'); if(!c||!el) return;
      const h=document.createElement('p'); h.className='tcl'; h.textContent='친구('+TD.names[from]+')와 나('+TD.names[k]+')의 궁합';
      const n=document.createElement('b'); n.className='tcn'; n.textContent=c[0]+'점';
      const t=document.createElement('p'); t.textContent=c[1];
      el.append(h,n,t); el.hidden=false;
    };
    if(from&&TD.names&&TD.names[from]){ const f=$('#tfrom'); f.textContent='친구는 '+TD.names[from]+'예요. 나는 어떤 유형인지 테스트하고 둘의 궁합을 확인해 보세요.'; f.hidden=false; $('#tstart').textContent='테스트하고 궁합 보기'; }
    const result=k=>{
      intro.hidden=true; box.hidden=true; more.hidden=false; compat(k);
      const ib=$('#t-'+k+' [data-timg]'); if(ib) tPrefetch(ib.dataset.timg).catch(()=>{});
      res.forEach(r=>r.hidden=r.dataset.t!==k);
      const r=$('#t-'+k); if(r) r.scrollIntoView({behavior:'smooth',block:'start'});
    };
    const finish=()=>{
      const d={}; ans.forEach(a=>Object.entries(a).forEach(([k,v])=>d[k]=(d[k]||0)+v));
      let best=null, bs=-1e9;
      res.forEach(r=>{ const w=JSON.parse(r.dataset.wt); let s=0; for(const k in w) s+=(d[k]||0)*w[k]; if(s>bs+1e-9){bs=s;best=r.dataset.t} });
      try{ history.replaceState(null,'','?r='+best+(from?'&from='+from:'')) }catch(_){}
      result(best);
    };
    const start=()=>{ ans.length=0; res.forEach(r=>r.hidden=true); more.hidden=true; intro.hidden=true; box.hidden=false; show(0);
      try{ history.replaceState(null,'',location.pathname) }catch(_){}
      box.scrollIntoView({behavior:'smooth',block:'start'}); };
    $('#tstart').addEventListener('click',start);
    tq.addEventListener('click',e=>{
      const b=e.target.closest('.topt'); if(!b) return;
      const i=+b.closest('.tq').dataset.i; ans[i]=JSON.parse(b.dataset.w); ans.length=i+1;
      if(i+1<qs.length) show(i+1); else { fill.style.width='100%'; finish(); }
    });
    back.addEventListener('click',()=>{ const i=qs.findIndex(q=>!q.hidden); if(i>0) show(i-1); });
    document.addEventListener('click',e=>{ if(e.target.closest('[data-tagain]')){ e.preventDefault(); start(); } });
    const a0=new URLSearchParams(location.search).get('a');   // 홈에서 첫 질문을 누르고 온 경우 2번부터
    if(a0==='0'||a0==='1'){ start(); const b=$$('.topt',qs[0])[+a0]; if(b) b.click(); }
    const r0=(new URLSearchParams(location.search).get('r')||'').replace(/[^\w]/g,'');
    if(r0&&$('#t-'+r0)){ result(r0); intro.hidden=false; if(!from) $('#tstart').textContent='나도 해 보기'; else { $('#tfrom').hidden=true; } }
  }

  /* ---------- 블로그 글 (목록은 HTML에 미리 들어 있어요. 여기서는 분류 필터만) ---------- */
  const splitTitle=t=>{const s=String(t||'');const i=s.indexOf('｜');return i>0?[s.slice(0,i).trim(),s.slice(i+1).trim()]:[s,'']};
  const all=$('#posts-all'), chips=$('#post-chips');
  if(all&&chips){
    chips.addEventListener('click',e=>{
      const b=e.target.closest('.chip'); if(!b) return;
      const cat=b.dataset.cat||'';
      $$('.chip',chips).forEach(x=>x.setAttribute('aria-pressed',String(x===b)));
      let n=0; $$('.post',all).forEach(a=>{const show=!cat||(a.dataset.cat||'')===cat;a.hidden=!show;if(show)n++});
      const empty=$('.postsempty',all); if(empty) empty.hidden=n>0;
    });
  }
  // 네이버 새 글은 tools/import_naver_new.py(GitHub Actions, 3시간마다)가 사이트 글로 옮겨요. 목록에 네이버 링크 카드는 넣지 않아요.

  /* ---------- 폼 ---------- */
  const LABELS={
    party:[['인원','p-people'],['날짜','p-date'],['장소','p-place'],['자리 성격','p-type'],['예산','p-budget'],['와인잔 대여','p-glass'],['함께 나올 음식','p-food'],['연락처','p-contact'],['남기실 말','p-note']],
    gift:[['회사·이름','g-name'],['수량','g-qty'],['1병 예산','g-budget'],['필요한 날','g-date'],['받는 분','g-to'],['세금계산서','g-tax'],['연락처','g-contact'],['남기실 말','g-note']],
  };
  const TITLE={party:'모임·행사 와인 견적 요청',gift:'기업·명절 선물 문의'};
  const DONE={
    party:'견적 요청이 접수됐어요. 인원과 예산에 맞춰 구성 두세 가지를 정리해 영업일 하루 안에 연락드릴게요.',
    gift:'선물 문의가 접수됐어요. 예산과 수량에 맞는 와인을 골라 영업일 하루 안에 연락드릴게요.',
  };
  async function submitRequest(payload){
    const r=await fetch(REL+'api/submit',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(payload)});
    let j=null; try{j=await r.json()}catch(e){}
    if(!r.ok||!j||!j.ok) throw new Error((j&&j.reason)||('http-'+r.status));
    return j;
  }
  function fallbackBox(title,text){
    const d=document.createElement('div');d.className='fallback';
    const why=PAGE?'미리보기 화면이라 자동 접수는 안 돼요. 실제 사이트에서는 바로 접수돼요. 지금은 아래 내용을 메일·문자·카카오톡('+esc(PHONE)+' 친구 추가)으로 보내 주시면 바로 봐 드릴게요.'
                  :'지금은 자동 접수가 잠시 안 돼요. 아래 내용을 메일·문자·카카오톡('+esc(PHONE)+' 친구 추가)으로 보내 주시면 바로 봐 드릴게요.';
    d.innerHTML=`<b>${esc(title)}</b>
      <p class="small muted">${why}</p>
      <pre></pre><div class="acts"><a class="btn wine sm" data-mail>메일로 보내기</a><a class="btn line sm" data-sms>문자로 보내기</a><button class="btn line sm" type="button" data-copy>내용 복사</button>${CFG.kakao?`<a class="btn line sm" href="${esc(CFG.kakao)}" target="_blank" rel="noopener">카카오톡 채널 열기</a>`:''}</div>`;
    d.querySelector('pre').textContent=text;
    d.querySelector('[data-copy]').onclick=function(){copyText(this,text)};
    d.querySelector('[data-sms]').href='sms:'+PHONE.replace(/-/g,'')+'?body='+encodeURIComponent(text);
    d.querySelector('[data-mail]').href='mailto:'+(CFG.email||'')+'?subject='+encodeURIComponent(title.replace(/ 내용을 직접 보내 주세요$/,''))+'&body='+encodeURIComponent(text);
    return d;
  }
  $$('form[data-kind]').forEach(f=>{
    const kind=f.dataset.kind; if(!LABELS[kind]) return;
    const done=f.parentElement.querySelector('.done')||(()=>{const d=document.createElement('div');d.className='done';d.hidden=true;d.setAttribute('role','status');f.after(d);return d})();
    f.addEventListener('submit',async e=>{
      e.preventDefault();
      if(!f.checkValidity()){f.reportValidity();return}
      const btn=f.querySelector('[type="submit"]'); btn.disabled=true; const old=btn.textContent; btn.textContent='보내는 중…';
      const fields={}; LABELS[kind].forEach(([l,id])=>{const el=document.getElementById(id); if(el&&el.value.trim()) fields[l]=el.value.trim()});
      const hp=f.querySelector('.hp input');
      const text='['+TITLE[kind]+']\n'+Object.entries(fields).map(([k,v])=>k+': '+v).join('\n');
      try{
        await submitRequest({kind,fields,website:hp?hp.value:'',page:location.pathname});
        f.hidden=true; done.innerHTML=`<b>접수 완료</b><p>${DONE[kind]}</p>`; done.hidden=false; done.scrollIntoView({behavior:'smooth',block:'center'});
      }catch(err){
        f.hidden=true; done.innerHTML=''; done.appendChild(fallbackBox(TITLE[kind]+' 내용을 직접 보내 주세요',text));
        const back=document.createElement('button');back.type='button';back.className='btn line sm';back.textContent='폼으로 돌아가기';back.onclick=()=>{done.hidden=true;f.hidden=false};
        done.querySelector('.acts').appendChild(back);
        done.hidden=false; done.scrollIntoView({behavior:'smooth',block:'center'});
      }finally{btn.disabled=false;btn.textContent=old}
    });
  });
  /* ---------- 주간 뉴스레터 (2026-12-22 도하) ----------
     홈·/newsletter/ 의 이메일 칸 → Supabase ty_nl_subscribe(로그인 없이) → 바로 회원가입 화면(/login/?nl=done)으로 이어져요.
     /newsletter/?unsub=… 는 메일 속 수신거부 링크예요. */
  const NL={url:'https://bgkignhdshaclcgxrsbp.supabase.co',key:'sb_publishable_Ep0Axlpg3mvLQuA1a4BFzw_orvuNKob'};
  const nlRpc=(fn,body)=>fetch(NL.url+'/rest/v1/rpc/'+fn,{method:'POST',headers:{apikey:NL.key,authorization:'Bearer '+NL.key,'content-type':'application/json'},body:JSON.stringify(body)})
    .then(async r=>{const t=await r.text();let j=null;try{j=t?JSON.parse(t):null}catch(e){} if(!r.ok) throw new Error('rpc '+r.status); return j});
  $$('[data-nl-form]').forEach(f=>{
    const msg=$('[data-nl-msg]',f), btn=$('button[type=submit]',f);
    f.addEventListener('submit',async e=>{
      e.preventDefault();
      const email=f.email.value.trim().toLowerCase();
      if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)){msg.textContent='이메일 주소를 확인해 주세요.';f.email.focus();return}
      if(!f.ad.checked||!f.privacy.checked){msg.textContent='필수 항목 두 개에 동의해 주세요.';return}
      if(f.website&&f.website.value){msg.textContent='등록했어요.';return}
      btn.disabled=true; msg.textContent='등록하는 중…';
      try{
        const ok=await nlRpc('ty_nl_subscribe',{p_email:email,p_source:f.dataset.nlSrc||'home'});
        if(ok!==true) throw new Error('bad');
        try{localStorage.setItem('ty-nl-email',email)}catch(err){}
        msg.textContent='등록했어요. 이어서 회원가입 화면으로 갈게요…';
        setTimeout(()=>{location.href=REL+'login/'+PAGE+'?nl=done'},900);
      }catch(err){
        msg.innerHTML=`지금은 등록하지 못했어요. 잠시 뒤 다시 해 주시거나 <a class="textlink" href="sms:${PHONE}">문자</a>로 이메일을 보내 주세요.`;
        btn.disabled=false;
      }
    });
  });
  const nlPage=$('[data-nl-page]');
  if(nlPage){
    const t=new URLSearchParams(location.search).get('unsub'), box=$('[data-nl-unsub]',nlPage);
    if(t){
      box.hidden=false;
      if(t==='test'){box.innerHTML='<b>시험 메일의 수신거부 링크예요.</b><p>실제 메일에서는 누르면 바로 받지 않게 돼요.</p>';}
      else if(!/^[0-9a-f-]{36}$/i.test(t)){box.innerHTML='<b>수신거부 주소가 올바르지 않아요.</b><p>메일 속 링크를 다시 눌러 주시거나, 문자('+esc(PHONE)+')로 알려 주시면 바로 빼 드릴게요.</p>';}
      else{
        box.innerHTML='<p>수신거부하는 중…</p>';
        nlRpc('ty_nl_unsubscribe',{p_token:t}).then(m=>{
          box.innerHTML=m?`<b>수신거부했어요.</b><p>${esc(m)} 으로 더 이상 뉴스레터를 보내지 않아요. 수신거부는 ${new Date().toLocaleDateString('ko-KR')}에 처리됐어요. 그동안 읽어 주셔서 고마웠어요.</p>`
            :'<b>이미 수신거부된 주소예요.</b><p>더 이상 뉴스레터가 가지 않아요.</p>';
        }).catch(()=>{box.innerHTML='<b>지금은 처리하지 못했어요.</b><p>잠시 뒤 다시 눌러 주시거나, 문자('+esc(PHONE)+')로 알려 주시면 바로 빼 드릴게요.</p>';});
      }
    }
  }
})();
