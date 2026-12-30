/* 땡큐와인 회원: 로그인(login/), 내 와인(me/), 관리자 연결·장부 반영(admin/)
   - 코르크매치·비노나루와 같은 Supabase 회원(카카오·구글). 아래 두 값은 공개돼도 되는 값이에요.
   - 내가 산 와인은 매장 장부와 '연결'된 회원에게만 보여요. 연결은 관리자가 휴대폰 번호를 확인하고 해요.
   - 별점·한 줄 메모는 산 와인에만 남길 수 있어요(서버 규칙으로도 막혀 있어요). 가격은 어디에도 없어요. */
(function(){
  'use strict';
  const CFG={url:'https://bgkignhdshaclcgxrsbp.supabase.co',key:'sb_publishable_Ep0Axlpg3mvLQuA1a4BFzw_orvuNKob'};
  const $=(s,r)=>(r||document).querySelector(s);
  const $$=(s,r)=>[...(r||document).querySelectorAll(s)];
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const REL=document.documentElement.dataset.rel||'';
  const AGREE_KEY='ty-agree';
  const store={get(k){try{return JSON.parse(localStorage.getItem(k)||'null')}catch(e){return null}},
    set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}},del(k){try{localStorage.removeItem(k)}catch(e){}}};
  const digits=s=>String(s||'').replace(/\D/g,'');
  const fmtPhone=s=>{const d=digits(s);return d.length===11?`${d.slice(0,3)}-${d.slice(3,7)}-${d.slice(7)}`:d.length===10?`${d.slice(0,3)}-${d.slice(3,6)}-${d.slice(6)}`:String(s||'').trim()};
  const fmtD=t=>{if(!t)return'';const [y,m,d]=String(t).slice(0,10).split('-');return `${y}.${+m}.${+d}`};
  const safeNext=n=>n&&n.startsWith('/')&&!n.startsWith('//')?n:'';

  let client=null, user=null, profile=null;
  try{ if(window.supabase&&window.supabase.createClient)
    client=window.supabase.createClient(CFG.url,CFG.key,{auth:{persistSession:true,autoRefreshToken:true,detectSessionInUrl:true,flowType:'pkce'}});
  }catch(e){client=null}
  const meta=u=>(u&&u.user_metadata)||{};
  const nameOf=u=>u?((profile&&profile.name)||meta(u).full_name||meta(u).name||meta(u).nickname||(u.email||'').split('@')[0]||'회원'):'';
  const providerOf=u=>{const p=u&&u.app_metadata&&u.app_metadata.provider;return p==='kakao'?'카카오':p==='google'?'구글':p==='email'?'이메일':(p||'')};

  /* 켜져 있는 로그인 수단만 보여요 (둘 다 꺼져 있으면 '곧 열려요') */
  const root=document.documentElement;
  root.classList.add('no-google','no-kakao','no-social');
  if(client) fetch(CFG.url+'/auth/v1/settings',{headers:{apikey:CFG.key}}).then(r=>r.ok?r.json():null).then(j=>{
    const ex=(j&&j.external)||{};
    root.classList.toggle('no-google',!ex.google); root.classList.toggle('no-kakao',!ex.kakao);
    root.classList.toggle('no-social',!ex.google&&!ex.kakao);
  }).catch(()=>{});

  async function login(provider,back){
    if(!client){alert('지금은 로그인을 쓸 수 없어요. 잠시 뒤 다시 해 주세요.');return}
    const opts={redirectTo:back};
    if(provider==='kakao') opts.scopes='profile_nickname profile_image account_email';
    const {error}=await client.auth.signInWithOAuth({provider,options:opts});
    if(error) alert('로그인 연결이 아직 준비 중이에요. 카톡으로 문의해 주세요.');
  }
  async function loadProfile(){
    profile=null; if(!client||!user) return null;
    const {data,error}=await client.from('ty_profiles').select('*').eq('id',user.id).maybeSingle();
    if(!error) profile=data||null; return profile;
  }
  async function saveProfile(d){
    if(!client||!user) return false;
    const row={id:user.id,name:(profile&&profile.name)||'',phone:(profile&&profile.phone)||'',agreed_at:(profile&&profile.agreed_at)||null,source:(profile&&profile.source)||'',referrer:(profile&&profile.referrer)||'',...d,email:user.email||'',updated_at:new Date().toISOString()};
    const {error}=await client.from('ty_profiles').upsert(row);
    if(error){console.warn('profile',error.message);return false}
    profile={...(profile||{}),...row}; return true;
  }
  /* 2026-12-11 도하: 휴대폰 번호는 꼭 받아요. 번호가 없으면 가입이 덜 끝난 거예요(예전에 번호 없이 가입한 회원도 다음 로그인 때 받아요) */
  const needsFinish=()=>!!user&&!(profile&&profile.agreed_at&&/^01\d{8,9}$/.test(digits(profile.phone))&&profile.source);
  const subs=[];
  let lastId='', authReady=false;
  async function setUser(u){ user=u; if((u&&u.id)!==lastId){lastId=u&&u.id; await loadProfile();} authReady=true; subs.forEach(f=>f(user)); }
  const onAuth=f=>{subs.push(f); if(!client) f(null); else if(authReady) f(user)};   // 늦게 붙어도 지금 상태를 바로 받아요
  if(client){
    client.auth.getSession().then(({data})=>setUser(data&&data.session?data.session.user:null));
    client.auth.onAuthStateChange((_e,s)=>{setTimeout(()=>setUser(s?s.user:null),0)});
  }

  document.addEventListener('click',e=>{
    const pb=e.target.closest('[data-login-provider]');
    if(!pb) return; e.preventDefault(); if(pb.disabled) return;
    if(pb.closest('[data-admin-login]')){ login(pb.dataset.loginProvider,location.href.split('#')[0]); return; }
    const back=new URL(REL+'me/',location.href); const n=safeNext(new URLSearchParams(location.search).get('next')||''); if(n) back.searchParams.set('next',n);
    login(pb.dataset.loginProvider,back.href);
  });
  document.addEventListener('click',async e=>{
    if(!e.target.closest('[data-logout]')) return; e.preventDefault();
    if(client) await client.auth.signOut().catch(()=>{}); location.href=REL||'./';
  });

  /* ---------- 특가: 로그인한 회원에게만 (2026-11-30 도하) ----------
     HTML 에는 정가와 '로그인하고 특가 보기'만 있어요. 로그인하면 ty_prices(로그인한 사람만 읽기)에서 받아 채워요.
     fillPrices(칸들): 나중에 그려지는 칸('모이면 할인' 카드 등)도 같은 규칙으로 채우려고 함수로 뒀어요(2026-12-04).
     돌려주는 값: ''(로그인 안 함) | 'wait'(가입 마무리 전) | 'assoc'(준회원가를 읽음) | 'ok'(특가를 읽음) | 'error'
     2026-12-27 도하: 구매 기록이 확인되기 전(ty_links 없음)은 '준회원' → 회원 특가 +10%(천원 올림) '준회원가'.
     준회원가는 Supabase 함수 ty_assoc_prices 가 계산해 줘요. 준회원 브라우저는 회원 특가 원본(ty_prices)을 못 읽어요. */
  /* 로그인하고 돌아올 곳: 지금 화면. 칸에 data-price-hash 가 있으면 그 자리까지('모이면 할인' 카드 #g-…) */
  const priceBack=el=>REL+'login/?next='+encodeURIComponent(location.pathname+location.search+((el&&el.dataset.priceHash)||''));
  let linkFor='', linkP=null;
  const isLinked=u=>{ if(linkFor!==u.id||!linkP){ linkFor=u.id;
      /* 잠깐 못 읽은 것(오류)은 기억해 두지 않아요. 다음에 다시 물어봐요 */
      const p=client.from('ty_links').select('ref').eq('user_id',u.id).maybeSingle()
        .then(({data,error})=>{ if(error&&linkP===p) linkP=null; return !!data; },()=>{ if(linkP===p) linkP=null; return false; });
      linkP=p; }
    return linkP; };
  /* 가격 읽기: 회원 → ty_prices, 준회원 → ty_assoc_prices(+10%). 돌려주는 값 {tier, rows} (tier: 'ok'|'assoc'|'wait') */
  async function readPrices(u,keys){
    if(await isLinked(u)){ const {data,error}=await client.from('ty_prices').select('wine_key,price,list_price,bulk_qty,bulk_price,bulk_group').in('wine_key',keys); if(error) throw error; return {tier:'ok',rows:data||[]}; }
    if(!(profile&&profile.phone)) return {tier:'wait',rows:[]};   // 휴대폰 번호 남기기 전(가입 마무리 전)
    const {data,error}=await client.rpc('ty_assoc_prices',{p_keys:keys}); if(error) throw error;
    return {tier:'assoc',rows:data||[]};
  }
  async function fillPrices(els){
    els=[...(els||[])].filter(el=>el&&el.dataset&&el.dataset.price&&!el.classList.contains('open'));
    if(!els.length) return '';
    els.forEach(el=>{const a=$('[data-price-login]',el); if(a&&!a.classList.contains('wait')) a.href=priceBack(el);});
    const u=user; if(!u||!client) return '';
    const keys=[...new Set(els.map(el=>el.dataset.price))];
    let got; try{ got=await readPrices(u,keys); }catch(e){ console.warn('prices',e&&e.message); return 'error'; }
    if(got.tier==='wait'){ els.forEach(el=>{const a=$('[data-price-login]',el); if(a){a.textContent='가입 마무리하고 준회원가 보기'; a.href=REL+'me/'; a.classList.add('wait');}}); return 'wait'; }
    const m={}; got.rows.forEach(r=>m[r.wine_key]=r);
    const won=n=>n.toLocaleString('ko-KR')+'원';
    const tag=got.tier==='ok'?'특가':'준회원가';
    els.forEach(el=>{const r=m[el.dataset.price]; if(!r) return;
      const p=+r.price, lp=+r.list_price||0;
      let h=lp>p?`<s class="wlist">정가 ${won(lp)}</s> <b class="woff">${Math.floor((lp-p)*100/lp)}%</b> <span class="wsale">${tag}</span> ${won(p)}`
        :(got.tier==='ok'?`<span class="wsale">특가</span> ${won(p)}`:`정가 ${won(p)}`);
      /* 12병 이상 특가(2026-12-29 도하): 1병 특가와 N병 이상 특가를 따로 보여 줘요 */
      const bq=+r.bulk_qty||0, bp=+r.bulk_price||0;
      if(bq>1&&bp>0&&bp<p){ const mix=r.bulk_group?' · 표시된 와인끼리 섞어도 돼요':'';
        h=el.classList.contains('big')
          ?`<span class="wtier"><span class="wtl">1병</span> ${h}</span><span class="wtier bulk"><span class="wtl">${bq}병 이상</span> <span class="wsale">${bq}병 ${tag}</span> ${won(bp)} <span class="wtn">병당 · ${Math.floor((p-bp)*100/p)}% 더 할인${mix}</span></span>`
          :`${h}<span class="wbulk">${bq}병↑ 병당 ${won(bp)}</span>`; }
      if(got.tier==='assoc'&&el.classList.contains('big')) h+=`<small class="wassoc">구매 기록이 확인되면 회원 특가로 보여요</small>`;
      const card=el.closest('.wine[data-page]');
      if(card&&!el.classList.contains('big')) h=`<a href="${esc(card.dataset.page)}">${h}</a>`;
      el.innerHTML=h; el.classList.add('open'); el.classList.toggle('locked',false);});
    return got.tier;
  }
  const PR=$$('[data-price]');
  if(PR.length){
    fillPrices(PR);   // 로그인 전: '로그인하고 특가 보기'가 지금 화면으로 돌아오게
    let done='';
    onAuth(async u=>{
      if(!u||!client||done===u.id) return; done=u.id;
      if(['ok','assoc'].includes(await fillPrices(PR))) $$('[data-price-note]').forEach(n=>n.hidden=false);
    });
  }

  /* 사이트 와인 목록(키 → 이름·사진·스타일·나라·소개 글) */
  let WI={}; try{WI=JSON.parse(($('#wine-index')||{}).textContent||'{}')}catch(e){}

  /* ---------- 장바구니 화면 (2026-11-30 도하) ----------
     담은 와인(이 브라우저 저장) → 주문 요청(/api/submit kind=order) → 도하에게 메일·시트 알림.
     결제는 여기서 하지 않아요(확인 연락 후 계좌이체 또는 매장 결제). 특가는 승인된 회원 브라우저에서만 ty_prices 로 채워요. */
  const cp=$('[data-cart-page]');
  /* site.js(아래쪽에서 읽힘)의 window.TYCart 가 준비된 뒤 시작 */
  if(cp) document.addEventListener('DOMContentLoaded',()=>{
    const Cart=window.TYCart; if(!Cart) return;
    const listEl=$('[data-cart-list]',cp), sumEl=$('[data-cart-sum]',cp), emptyEl=$('[data-cart-empty]',cp), fullEl=$('[data-cart-full]',cp);
    const loginEl=$('[data-cart-login]',cp), form=$('[data-cart-form]',cp), doneEl=$('[data-cart-done]',cp);
    const won=n=>Number(n).toLocaleString('ko-KR')+'원';
    let PRICES=null, MEMBER='';   // MEMBER: ''(로그인 안 함) | 'wait'(가입 마무리 전) | 'assoc'(준회원, 2026-12-27) | 'ok'(회원)
    const PRICED=()=>(MEMBER==='ok'||MEMBER==='assoc')&&PRICES;
    const SL=()=>MEMBER==='assoc'?'준회원가':'특가', SUM=()=>MEMBER==='assoc'?'준회원가 합계':'회원 특가 합계';
    /* 쿠폰(2026-12-23 도하, docs/supabase-coupons.sql): 결제는 여기서 안 하니까 할인은 확인 연락 때 최종 금액에서 빼요.
       승인 회원이라 모든 와인 특가가 보이면 할인 금액을 미리 보여 줘요. 번호 하나당 한 번(서버가 다시 확인해요). */
    let COUPON=null;
    const cpnIn=$('#o-coupon',form), cpnMsg=$('[data-coupon-msg]',form), cpnBtn=$('[data-coupon-apply]',form);
    const cpnRule=c=>`${c.pct}% 할인${c.max_off?`(최대 ${won(c.max_off)})`:''}${c.min_total?` · ${won(c.min_total)} 이상 주문`:''}${(c.exclude||[]).length?' · 일부 품목 제외':''} · ${+String(c.ends_on).slice(5,7)}/${+String(c.ends_on).slice(8,10)}까지`;
    const cpnOff=(c,t)=>{const d=Math.floor(t*c.pct/100/10)*10; return c.max_off?Math.min(d,c.max_off):d};
    const cpnCode=()=>String(cpnIn&&cpnIn.value||'').toUpperCase().replace(/[^A-Z0-9]/g,'').slice(0,20);
    async function cpnCheck(code,phone){
      const r=await fetch(CFG.url+'/rest/v1/rpc/ty_coupon_check',{method:'POST',headers:{apikey:CFG.key,'content-type':'application/json'},body:JSON.stringify({p_code:code,p_phone:phone||''})});
      if(!r.ok) throw new Error('sb-'+r.status); return r.json();
    }
    const CPN_WHY={none:'없는 쿠폰 코드예요. 다시 한번 확인해 주세요.',early:'아직 쓸 수 없는 쿠폰이에요.',expired:'사용 기간이 끝난 쿠폰이에요.',used:'이 휴대폰 번호로 이미 쓴 쿠폰이에요.'};
    function cpnSay(t,bad){ if(!cpnMsg) return; cpnMsg.hidden=!t; cpnMsg.textContent=t||''; cpnMsg.classList.toggle('bad',!!bad); }
    async function applyCoupon(quiet){
      const code=cpnCode(); if(cpnIn) cpnIn.value=code;
      if(!code){ COUPON=null; store.del('ty-coupon'); cpnSay(''); paint(); return; }
      if(cpnBtn) cpnBtn.disabled=true;
      try{
        const j=await cpnCheck(code,'');
        if(j&&j.ok){ COUPON=j; store.set('ty-coupon',code); cpnSay(`✓ ${j.title} · ${cpnRule(j)}`); }
        else { COUPON=null; if(!quiet||(j&&j.reason!=='none')) cpnSay(CPN_WHY[j&&j.reason]||'쿠폰을 확인하지 못했어요.',true); if(j&&(j.reason==='none'||j.reason==='expired')) store.del('ty-coupon'); }
      }catch(e){ COUPON=null; cpnSay('지금은 쿠폰을 확인하지 못했어요. 그대로 주문 요청을 보내 주시면 확인 연락 때 적용해 드려요.',true); }
      finally{ if(cpnBtn) cpnBtn.disabled=false; }
      paint();
    }
    if(cpnBtn) cpnBtn.addEventListener('click',()=>applyCoupon(false));
    if(cpnIn) cpnIn.addEventListener('keydown',e=>{ if(e.key==='Enter'){ e.preventDefault(); applyCoupon(false); } });
    const items=()=>Cart?Cart.get():[];
    /* 12병 이상 특가(2026-12-29 도하): 같은 와인(bulk_group 이 있으면 그 묶음끼리 섞어서) 병 수가 bulk_qty 이상이면 병당 bulk_price.
       서버 api/submit.js bulkCount 와 같은 계산이에요. 2+1 행사 와인은 세지 않아요. */
    const bgOf=(k,r)=>r.bulk_group?'g:'+r.bulk_group:'w:'+k;
    const hasBulk=(r,w)=>r&&+r.bulk_qty>1&&+r.bulk_price>0&&+r.bulk_price<+r.price&&!(+((w||{}).b)>1);
    function bulkCount(){ const c={}; items().forEach(it=>{const r=PRICES&&PRICES[it.k]; if(hasBulk(r,WI[it.k])){const g=bgOf(it.k,r); c[g]=(c[g]||0)+it.n;}}); return c; }
    const bulkOn=(it,r,w)=>hasBulk(r,w)&&(bulkCount()[bgOf(it.k,r)]||0)>=+r.bulk_qty;
    function lineTotal(it,r,w){   // 2+1·1+1 행사 와인은 세트 단위 병만 특가, 남는 병은 정가(서버 api/submit.js 와 같은 계산)
      const p=+r.price, lp=+r.list_price||+w.l||p, b=+w.b||0;
      if(b>1){ const inSet=Math.floor(it.n/b)*b; return inSet*p+(it.n-inSet)*lp; }
      if(bulkOn(it,r,w)) return +r.bulk_price*it.n;
      return p*it.n;
    }
    function line(it){
      const w=WI[it.k]||{}, name=w.k||it.name||'와인';
      const pic=w.i?`<div class="wimg"><img src="${REL}${esc(w.i)}" alt="" loading="lazy" width="300" height="480"></div>`:`<div class="wimg none" aria-hidden="true">${$('.logo .mark')?$('.logo .mark').outerHTML:''}</div>`;
      const meta=[w.s,w.c].filter(Boolean).join(' · ');
      const r=PRICES&&PRICES[it.k];
      let price='';
      if(r){ const p=+r.price, lp=+r.list_price||+w.l||0, b=+w.b||0;
        if(b>1){   // 2+1·1+1 행사(12/17 도하): b병 단위로 담을 때만 특가, 남는 병은 정가
          const inSet=Math.floor(it.n/b)*b, rest=it.n-inSet, tag=`${b-1}+1`;
          price=(lp>p?`<s class="wlist">${won(lp)}</s> `:'')+`<span class="wsale">${tag} ${SL()}</span> <b>${won(p)}</b> <span class="muted small">(${b}병 단위로 담으면)</span>`+
            `<br><span class="muted small">${inSet?`${inSet}병 특가 ${won(p*inSet)}`:''}${inSet&&rest?' + ':''}${rest?`${rest}병 정가 ${won((lp||p)*rest)}`:''} = ${won(lineTotal(it,r,w))}${rest?` · ${b-rest}병 더 담으면 모두 특가`:''}</span>`;
        } else
        if(bulkOn(it,r,w)){ const bp=+r.bulk_price, bq=+r.bulk_qty;
          price=(lp>p?`<s class="wlist">${won(lp)}</s> `:'')+`<s class="wlist">1병 ${won(p)}</s> <span class="wsale">${bq}병 이상 ${SL()}</span> <b>${won(bp)}</b>`+(it.n>1?` <span class="muted small">× ${it.n} = ${won(bp*it.n)}</span>`:'');
        } else {
        price=(lp>p?`<s class="wlist">${won(lp)}</s> <span class="wsale">${SL()}</span> `:(MEMBER==='assoc'?'정가 ':'<span class="wsale">특가</span> '))+`<b>${won(p)}</b>`+(it.n>1?` <span class="muted small">× ${it.n} = ${won(p*it.n)}</span>`:'');
          if(hasBulk(r,w)){ const have=bulkCount()[bgOf(it.k,r)]||0, need=+r.bulk_qty-have;
            price+=`<br><span class="muted small">${r.bulk_qty}병 이상이면 병당 <b>${won(r.bulk_price)}</b>${r.bulk_group?'(표시된 와인끼리 섞어도 돼요)':''} · ${need}병 더 담으면 적용돼요</span>`; }
        } }
      else if(w.l) price=`<span class="muted">정가 ${won(w.l)}</span>`;
      else price=`<span class="muted">가격은 확인 후 안내</span>`;
      const st=w.n?'<span class="wbadge now">지금 매장에</span>':'<span class="wbadge order">입고 확인 필요</span>';
      return `<li class="cartit" data-k="${esc(it.k)}">${pic}<div class="cbody">
        <div class="wtop"><span class="wstyle">${esc(meta)}</span>${st}</div>
        <h3>${w.u?`<a href="${REL}${esc(w.u)}">${esc(name)}</a>`:esc(name)}</h3>
        <p class="cprice">${price}</p>
        <div class="cqty"><button type="button" class="qb" data-q="-1" aria-label="한 병 빼기">−</button><span aria-live="polite"><b>${it.n}</b>병</span><button type="button" class="qb" data-q="1" aria-label="한 병 더">+</button>
          <button type="button" class="textlink crm" data-rm>빼기</button></div>
      </div></li>`;
    }
    function paint(){
      const v=items(); const n=v.reduce((a,x)=>a+x.n,0);
      emptyEl.hidden=!!v.length; fullEl.hidden=!v.length;
      if(!v.length){ return; }
      listEl.innerHTML=v.map(line).join('');
      let h=`<div><span>모두</span><b>${v.length}종 · ${n}병</b></div>`;
      if(PRICED()){
        const priced=v.filter(it=>PRICES[it.k]), rest=v.length-priced.length;
        const tot=priced.reduce((a,it)=>a+lineTotal(it,PRICES[it.k],WI[it.k]||{}),0);
        if(priced.length&&COUPON&&!rest){
          // 12병 이상 특가가 붙은 와인은 쿠폰에서 빼요(2026-12-29, 이미 수량 할인)
          const ex=new Set(COUPON.exclude||[]), base=priced.filter(it=>!ex.has(it.k)&&!bulkOn(it,PRICES[it.k],WI[it.k])).reduce((a,it)=>a+lineTotal(it,PRICES[it.k],WI[it.k]||{}),0);
          if(base>=COUPON.min_total){ const off=cpnOff(COUPON,base);
            h+=`<div><span>${SUM()}</span><b>${won(tot)}</b></div><div class="cpnline"><span>쿠폰 ${esc(COUPON.code)} (${COUPON.pct}%)</span><b>−${won(off)}</b></div><div class="big"><span>쿠폰 적용 예상 금액</span><b>${won(tot-off)}</b></div>`;
          } else {
            h+=`<div class="big"><span>${SUM()}</span><b>${won(tot)}</b></div><p class="small cpnwarn">쿠폰은 ${won(COUPON.min_total)} 이상부터 써요${base<tot?'(쿠폰 제외 와인·12병 이상 특가 와인 빼고)':''}. ${won(COUPON.min_total-base)} 더 담으면 ${COUPON.pct}% 할인돼요.</p>`;
          }
        } else if(priced.length) h+=`<div class="big"><span>${SUM()}${rest?` (${priced.length}종)`:''}</span><b>${won(tot)}</b></div>`;
        if(rest) h+=`<p class="muted small">${rest}종은 가격을 확인해서 연락드릴 때 알려 드려요.${COUPON?` 쿠폰은 최종 금액이 정해지면 그때 빼 드려요.`:''}</p>`;
        { const bIn=priced.filter(it=>bulkOn(it,PRICES[it.k],WI[it.k])); if(bIn.length) h+=`<p class="small cpnok">${bIn.length}종은 병 수 조건이 차서 묶음 특가(병당 더 싼 값)로 계산했어요.${COUPON?' 이 와인은 쿠폰 할인에서 빠져요.':''}</p>`; }
        if(MEMBER==='assoc') h+=`<p class="muted small">지금은 준회원이라 회원 특가보다 10% 높은 준회원가로 보여요. 매장 구매 기록이 확인되면 회원 특가로 바뀌어요.</p>`;
        h+=`<p class="muted small">${SL()}는 수입사 가격에 따라 달라질 수 있어요. 확인 연락 때 최종 금액을 알려 드려요.</p>`;
      } else if(MEMBER==='wait'){
        h+=`<p class="muted small">휴대폰 번호를 남겨 가입을 마치면 준회원가가 보여요. <a class="textlink" href="${REL}me/">가입 마무리하기</a></p>`;
      } else {
        h+=`<p class="muted small">가격은 재고를 확인하고 연락드릴 때 알려 드려요.</p>`;
      }
      if(COUPON){ const ex=new Set(COUPON.exclude||[]), exIn=v.filter(it=>ex.has(it.k));
        if(exIn.length) h+=`<p class="small cpnwarn">쿠폰 할인에서 빠지는 와인: ${exIn.map(it=>esc((WI[it.k]&&WI[it.k].k)||it.name)).join(', ')} (이미 크게 할인된 특가예요)</p>`; }
      if(COUPON&&!PRICED()) h+=`<div class="cpnline"><span>쿠폰 ${esc(COUPON.code)}</span><b>${COUPON.pct}% 할인</b></div><p class="muted small">확인 연락 때 최종 금액에서 빼 드려요(${won(COUPON.min_total)} 이상 주문, 최대 ${won(COUPON.max_off)}${(COUPON.exclude||[]).length?', 일부 품목 제외':''}).</p>`;
      sumEl.innerHTML=h;
      if(loginEl) loginEl.hidden=!!MEMBER;
    }
    listEl.addEventListener('click',e=>{
      const li=e.target.closest('[data-k]'); if(!li) return;
      const k=li.dataset.k, v=items(), it=v.find(x=>x.k===k); if(!it) return;
      const q=e.target.closest('[data-q]');
      if(q){ it.n=Math.max(1,Math.min(99,it.n+(+q.dataset.q))); Cart.set(v); paint(); return; }
      if(e.target.closest('[data-rm]')){ Cart.set(v.filter(x=>x.k!==k)); paint(); }
    });
    window.addEventListener('storage',e=>{if(e.key==='ty-cart') paint()});
    paint();
    { const saved=store.get('ty-coupon'); if(saved&&cpnIn&&!cpnIn.value){ cpnIn.value=String(saved); applyCoupon(true); } }

    onAuth(async u=>{
      if(!u||!client){ MEMBER=''; PRICES=null; paint(); return; }
      /* 2026-12-27 도하: 회원 → 회원 특가, 준회원(구매 기록 확인 전) → 준회원가(+10%), 가입 마무리 전 → 가격 없음 */
      const keys=[...new Set(items().map(x=>x.k))];
      let got; try{ got=await readPrices(u,keys.length?keys:['-']); }catch(e){ got={tier:'',rows:[]}; }
      MEMBER=got.tier||'err';   // 잠깐 못 읽으면 가격 없이(확인 연락 때 안내)
      PRICES={}; got.rows.forEach(r=>PRICES[r.wine_key]=r);
      const nm=$('#o-name',form); if(nm&&!nm.value) nm.value=(profile&&profile.name)||'';
      const ph=$('#o-phone',form); if(ph&&!ph.value&&profile&&profile.phone) ph.value=fmtPhone(profile.phone);
      paint();
    });

    /* 퀵은 매장에서 결제한 와인만(2026-11-29 도하) */
    const syncPay=()=>{
      const quick=['퀵 배송','택배 배송'].includes(($('input[name="o-get"]:checked',form)||{}).value||'');
      const pre=$('input[name="o-pay"][value="미리 계좌이체"]',form), shop=$('input[name="o-pay"][value="매장에서 결제"]',form);
      if(quick){ shop.checked=true; pre.disabled=true; pre.closest('label').classList.add('off'); }
      else { pre.disabled=false; pre.closest('label').classList.remove('off'); }
    };
    $$('input[name="o-get"]',form).forEach(r=>r.addEventListener('change',syncPay)); syncPay();

    form.addEventListener('submit',async e=>{
      e.preventDefault();
      const v=items(); if(!v.length){ paint(); return; }
      if(!form.checkValidity()){ form.reportValidity(); return; }
      const phone=digits($('#o-phone',form).value);
      if(phone.length<9){ $('#o-phone',form).setCustomValidity('휴대폰 번호를 확인해 주세요'); form.reportValidity(); $('#o-phone',form).setCustomValidity(''); return; }
      const code=cpnCode();
      if(code){   // 이 번호로 이미 쓴 쿠폰인지 보내기 전에 한 번 더(서버도 다시 봐요)
        try{ const j=await cpnCheck(code,phone);
          if(j&&!j.ok){ COUPON=null; paint(); cpnSay((CPN_WHY[j.reason]||'쓸 수 없는 쿠폰이에요.')+' 쿠폰 칸을 비우면 쿠폰 없이 주문할 수 있어요.',true); cpnIn.focus(); return; }
          if(j&&j.ok&&!COUPON){ COUPON=j; cpnSay(`✓ ${j.title} · ${cpnRule(j)}`); paint(); }
        }catch(_){}
      }
      const btn=$('[type="submit"]',form), old=btn.textContent; btn.disabled=true; btn.textContent='보내는 중…';
      const val=id=>($('#'+id,form).value||'').trim();
      const get=$('input[name="o-get"]:checked',form).value, pay=$('input[name="o-pay"]:checked',form).value;
      const wineLines=v.map(it=>`${(WI[it.k]&&WI[it.k].k)||it.name} × ${it.n}병`).join('\n');
      const fields={'이름':val('o-name'),'휴대폰':fmtPhone(phone),'와인':wineLines,'병 수':`${v.length}종 ${v.reduce((a,x)=>a+x.n,0)}병`,
        '받는 방법':get,'결제 방법':pay,'방문 희망':val('o-when'),'남기실 말':val('o-note')};
      const text='[땡큐와인 주문 요청]\n'+Object.entries(Object.assign({},fields,code?{'쿠폰':code}:{})).filter(([,x])=>x).map(([k,x])=>`${k}: ${x}`).join('\n');
      const headers={'content-type':'application/json'};
      try{ if(client){ const {data}=await client.auth.getSession(); const t=data&&data.session&&data.session.access_token; if(t) headers.authorization='Bearer '+t; } }catch(_){}
      try{
        const r=await fetch(REL+'api/submit',{method:'POST',headers,body:JSON.stringify({kind:'order',fields,coupon:code,items:v.map(it=>({k:it.k,n:it.n})),website:($('.hp input',form)||{}).value||'',page:location.pathname})});
        let j=null; try{j=await r.json()}catch(_){}
        if(!r.ok||!j||!j.ok) throw new Error((j&&j.reason)||'http-'+r.status);
        Cart.set([]); if(code) store.del('ty-coupon');
        form.hidden=true;
        doneEl.innerHTML=`<b>주문 요청을 받았어요</b><p>재고와 가격을 확인해서 ${esc(fmtPhone(phone))}(으)로 카톡이나 문자로 연락드릴게요. 결제와 방문 시간은 그때 같이 정해요.${code&&COUPON?` 쿠폰(${esc(code)})은 최종 금액에서 빼 드려요.`:''}</p><pre class="donelist"></pre><div class="ctas" style="margin-top:4px"><a class="btn line sm" href="${REL}wines/">와인 더 보기</a></div>`;
        $('.donelist',doneEl).textContent=wineLines;
        doneEl.hidden=false; $('.cartgrid > div:first-child',cp).hidden=true; doneEl.scrollIntoView({behavior:'smooth',block:'center'});
      }catch(err){
        const PH='010-8078-7493';
        doneEl.innerHTML=`<b>자동 접수가 잠시 안 돼요</b><p class="small muted">아래 내용을 문자나 카카오톡(${PH})으로 보내 주시면 바로 봐 드릴게요. 담은 와인은 그대로 있어요.</p><pre></pre><div class="ctas"><a class="btn wine sm" href="sms:${PH.replace(/-/g,'')}?body=${encodeURIComponent(text)}">문자로 보내기</a><button class="btn line sm" type="button" data-copy-text="">내용 복사</button><button class="btn line sm" type="button" data-back>돌아가기</button></div>`;
        $('pre',doneEl).textContent=text; $('[data-copy-text]',doneEl).setAttribute('data-copy-text',text);
        $('[data-back]',doneEl).onclick=()=>{doneEl.hidden=true;form.hidden=false};
        form.hidden=true; doneEl.hidden=false;
      }finally{ btn.disabled=false; btn.textContent=old; }
    });
  });

  /* 번호·경로를 아직 안 남긴 회원: 다른 페이지 맨 위에 한 줄 안내 */
  onAuth(()=>{
    const old=$('.phonebar'); if(old) old.remove();
    if(!needsFinish()||$('[data-me-page]')||$('[data-login-page]')||$('[data-admin-page]')) return;
    const bar=document.createElement('div'); bar.className='phonebar';
    bar.innerHTML=`휴대폰 번호와 알게 된 경로를 남겨 주시면 가입이 끝나요.<a href="${REL}me/">지금 적기</a>`;
    const top=$('header.top'); if(top) top.append(bar); else document.body.prepend(bar);
  });

  /* ---------- 로그인·가입 ---------- */
  const lp=$('[data-login-page]');
  if(lp){
    const req=$$('[data-agree][required]',lp), all=$('[data-agree-all]',lp), boxes=$$('[data-agree]',lp);
    const sync=()=>{const ok=req.every(b=>b.checked);
      $$('[data-login-provider]',lp).forEach(b=>b.disabled=!ok);
      $('[data-login-hint]',lp).hidden=ok; all.checked=boxes.every(b=>b.checked);
      const nl=$('[data-agree="newsletter"]',lp);
      if(ok) store.set(AGREE_KEY,{at:new Date().toISOString(),nl:!!(nl&&nl.checked)});};
    /* 홈의 뉴스레터 칸에서 이메일을 등록하고 넘어온 경우(?nl=done): 안내를 보여 주고 뉴스레터 받기를 미리 체크 */
    if(new URLSearchParams(location.search).get('nl')==='done'){
      const d=$('[data-nl-done]',lp); if(d) d.hidden=false;
      const h=$('h1',lp); if(h) h.innerHTML='이어서 1분 회원가입하고<br>회원 특가를 보세요';
      const nl=$('[data-agree="newsletter"]',lp); if(nl) nl.checked=true;
    }
    all.addEventListener('change',()=>{boxes.forEach(b=>b.checked=all.checked);sync()});
    boxes.forEach(b=>b.addEventListener('change',sync)); sync();
    onAuth(u=>{ if(u&&profile&&profile.agreed_at) location.replace(safeNext(new URLSearchParams(location.search).get('next')||'')||REL+'me/'); });
  }

  /* ---------- 내 와인 ---------- */
  const mp=$('[data-me-page]');
  if(mp){
    const out=$('[data-me-out]',mp), inn=$('[data-me-in]',mp), form=$('[data-me-form]',mp), msg=$('[data-me-msg]',mp);
    const consent=$('[data-me-consent]',mp), wait=$('[data-me-wait]',mp), box=$('[data-me-wines]',mp), list=$('[data-me-list]',mp);
    const tabs=$('[data-me-tabs]',mp), sum=$('[data-me-sum]',mp);
    let WINES=[], ORDERS=[], REV={}, TAB='all';

    function group(rows){
      const m=new Map();
      rows.forEach(r=>{const g=m.get(r.wine_key)||{key:r.wine_key,wine:r.wine,times:0,qty:0,last:'',first:''};
        g.times++; g.qty+=r.qty||0; if(!g.last||(r.date||'')>g.last) g.last=r.date||''; if(!g.first||(r.date||'')<g.first) g.first=r.date||'';
        m.set(r.wine_key,g)});
      return [...m.values()].sort((a,b)=>(b.last||'').localeCompare(a.last||''));
    }
    const STAR='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.8l2.8 5.9 6.4.8-4.7 4.4 1.2 6.4L12 17.2l-5.7 3.1 1.2-6.4-4.7-4.4 6.4-.8z"/></svg>';
    function stars(key,v){
      return `<div class="stars" role="radiogroup" aria-label="별점">${[1,2,3,4,5].map(n=>`<button type="button" class="st${v>=n?' on':''}" role="radio" aria-checked="${v===n}" aria-label="${n}점" data-star="${n}" data-key="${esc(key)}">${STAR}</button>`).join('')}</div>`;
    }
    function card(g){
      const w=WI[g.key]||null, r=REV[g.key]||{};
      const pic=w&&w.i?`<div class="wimg"><img src="${REL}${esc(w.i)}" alt="" loading="lazy" width="300" height="480"></div>`:`<div class="wimg none" aria-hidden="true">${$('.logo .mark')?$('.logo .mark').outerHTML:''}</div>`;
      const metaLine=[w&&w.s,w&&w.c].filter(Boolean).join(' · ');
      const post=w&&w.p?(w.p.startsWith('http')?`<a class="textlink" href="${esc(w.p)}" target="_blank" rel="noopener">소개 글 →</a>`:`<a class="textlink" href="${REL}${esc(w.p)}">소개 글 →</a>`):'';
      const bought=g.qty?`${g.qty}병`:(g.times>1?`${fmtD(g.last)} 외 ${g.times-1}번 더 샀어요`:`${fmtD(g.last)}에 샀어요`);
      return `<li class="wine mywine" data-key="${esc(g.key)}">${pic}<div class="wbody">
        ${metaLine?`<div class="wtop"><span class="wstyle">${esc(metaLine)}</span></div>`:''}
        <h3>${w?`<a href="${REL}wines/?w=${esc(g.key)}">${esc(w.k)}</a>`:esc(g.wine)}</h3>
        <p class="wmeta bought">${esc(bought)}</p>
        ${stars(g.key,+r.stars||0)}
        <label class="memo"><span class="sr">한 줄 메모</span><input type="text" maxlength="100" placeholder="한 줄 메모 (예: 고기랑 최고, 다음엔 두 병)" value="${esc(r.note||'')}" data-note="${esc(g.key)}"></label>
        <p class="savemsg muted small" data-save-msg="${esc(g.key)}" aria-live="polite"></p>
        <div class="wacts"><button class="btn line sm" type="button" data-again="${esc(w?w.k:g.wine)}">다시 주문하기</button>${post}</div>
      </div></li>`;
    }
    function paint(){
      const rated=WINES.filter(g=>REV[g.key]&&REV[g.key].stars).length;
      sum.textContent=`구매 ${ORDERS.length}건 · 산 와인 ${WINES.length}종 · 별점 ${rated}개`;
      $$('.chip',tabs).forEach(b=>{b.setAttribute('aria-pressed',b.dataset.tab===TAB);
        const n=b.dataset.tab==='todo'?WINES.length-rated:b.dataset.tab==='done'?rated:WINES.length; $('span',b).textContent=n;});
      // 2026-11-30 도하: 손님 화면도 와인별 말고 구매 건별로(날짜마다 그날 산 와인)
      const ok=k=>TAB==='all'||(TAB==='done')===!!(REV[k]&&REV[k].stars);
      list.innerHTML=ORDERS.map(o=>{const its=o.items.filter(r=>ok(r.wine_key)); if(!its.length) return '';
        return `<li class="morder-h"><b>${fmtD(o.date)}</b> <span class="muted small">구매 · ${o.items.reduce((a,r)=>a+(r.qty||1),0)}병</span></li>`+
          its.map(r=>card({key:r.wine_key,wine:r.wine,times:1,qty:r.qty||1,last:r.date||''})).join('')}).join('')||`<p class="muted">${TAB==='todo'?'모든 와인에 별점을 남기셨어요. 고마워요!':'아직 별점을 남긴 와인이 없어요.'}</p>`;
    }
    async function saveReview(key,patch){
      const cur=REV[key]||{};
      const row={user_id:user.id,wine_key:key,stars:cur.stars??null,note:cur.note||'',...patch,updated_at:new Date().toISOString()};
      const m=$(`[data-save-msg="${CSS.escape(key)}"]`,list); if(m) m.textContent='저장하는 중…';
      const {error}=await client.from('ty_reviews').upsert(row);
      if(error){ if(m) m.textContent='저장하지 못했어요. 잠시 뒤 다시 해 주세요.'; return false }
      REV[key]={...cur,...row}; if(m) m.textContent='저장했어요'; return true;
    }
    list.addEventListener('click',async e=>{
      const s=e.target.closest('[data-star]');
      if(s){ const key=s.dataset.key, n=+s.dataset.star, cur=+((REV[key]||{}).stars||0);
        const v=cur===n?null:n;  // 같은 별을 다시 누르면 지워요
        $$(`[data-key="${CSS.escape(key)}"][data-star]`,list).forEach(b=>{b.classList.toggle('on',v>=+b.dataset.star);b.setAttribute('aria-checked',v===+b.dataset.star)});
        if(await saveReview(key,{stars:v})) sum.textContent=`구매 ${ORDERS.length}건 · 산 와인 ${WINES.length}종 · 별점 ${WINES.filter(g=>REV[g.key]&&REV[g.key].stars).length}개`;
        return; }
      const a=e.target.closest('[data-again]');
      if(a){ const d=$('#contact'); if(!d) return;
        let p=$('.cdwine',d); if(!p){p=document.createElement('p');p.className='cdwine';$('.cdbody',d).prepend(p);
          d.addEventListener('close',()=>{p.hidden=true});}
        p.innerHTML=`다시 주문할 와인: <b>${esc(a.dataset.again)}</b> <button type="button" class="btn line sm" style="margin-left:8px">이름 복사</button>`;
        p.hidden=false; $('button',p).onclick=ev=>{try{navigator.clipboard.writeText(a.dataset.again+' 다시 주문하고 싶어요');ev.target.textContent='복사했어요'}catch(_){}};
        d.showModal(); }
    });
    list.addEventListener('change',e=>{const i=e.target.closest('[data-note]'); if(!i) return;
      const v=i.value.trim().slice(0,100); if(v===((REV[i.dataset.note]||{}).note||'')) return; saveReview(i.dataset.note,{note:v});});
    list.addEventListener('keydown',e=>{const i=e.target.closest('[data-note]'); if(i&&e.key==='Enter'){e.preventDefault();i.blur()}});
    tabs.addEventListener('click',e=>{const b=e.target.closest('[data-tab]'); if(!b) return; TAB=b.dataset.tab; paint();});

    async function loadWines(){
      // 관리자도 자기 구매만 보이게 연결된 장부 id로 꼭 거릅니다
      const {data:link}=await client.from('ty_links').select('ref,linked_at,since').eq('user_id',user.id).maybeSingle();
      const [{data:rows},{data:revs}]=await Promise.all([
        link?client.from('ty_purchases').select('id,date,wine_key,wine,qty').eq('ref',link.ref).order('date',{ascending:false}).limit(2000):Promise.resolve({data:[]}),
        client.from('ty_reviews').select('wine_key,stars,note,updated_at').eq('user_id',user.id)]);
      REV={}; (revs||[]).forEach(r=>REV[r.wine_key]=r);
      if(link){ const {data:pp}=await client.from('ty_prepaid').select('id,date,kind,amount,label').eq('ref',link.ref).order('date',{ascending:true}).limit(500); paintPrepaid(pp||[]); }
      else paintPrepaid([]);
      WINES=group(rows||[]);
      { const O=new Map(); (rows||[]).forEach(r=>{const k=String(r.id).split(':')[0], o=O.get(k)||{date:r.date||'',items:[]}; o.items.push(r); O.set(k,o)});
        ORDERS=[...O.values()].sort((a,b)=>b.date.localeCompare(a.date)); }
      wait.hidden=!!link; box.hidden=!link;
      $('[data-me-wait-msg]',mp).textContent=profile&&profile.phone
        ?`지금은 준회원이라 회원 특가보다 10% 높은 준회원가로 와인 가격을 볼 수 있어요. ${fmtPhone(profile.phone)} 번호로 매장 구매 기록이 확인되면 회원으로 바뀌고, 그때부터 회원 특가와 산 와인을 볼 수 있어요.`
        :'휴대폰 번호를 남겨 가입을 마치면 준회원이 되어 준회원가(회원 특가 +10%)를 볼 수 있어요. 매장 구매 기록이 확인되면 회원 특가가 열려요.';
      if(link){ if(!WINES.length) list.innerHTML=link.since
          ?`<p class="muted">${fmtD(link.since)} 가입하셨어요. 이제부터 매장에서 사시는 와인이 여기에 차곡차곡 쌓여요.</p>`
          :'<p class="muted">연결됐어요. 아직 기록된 구매가 없어요.</p>'; else paint(); }
    }
    const ppBox=$('[data-me-prepaid]',mp);
    const won=n=>Math.abs(n).toLocaleString('ko-KR')+'원';
    function paintPrepaid(rows){
      if(!ppBox) return;
      if(!rows.length){ppBox.hidden=true;return}
      const bal=rows.reduce((a,r)=>a+(r.amount||0),0);
      $('[data-pp-bal]',ppBox).textContent=won(bal);
      $('[data-pp-list]',ppBox).innerHTML=rows.slice().reverse().map(r=>`<li><span class="ppd">${fmtD(r.date)}</span><span class="ppl"><b>${esc(r.kind)}</b> ${esc(r.label||'')}</span><span class="ppa${r.amount<0?' out':''}">${r.amount<0?'−':'+'}${won(r.amount)}</span></li>`).join('');
      ppBox.hidden=false;
    }
    async function render(u){
      if(!u){out.hidden=false;inn.hidden=true;return}
      out.hidden=true; inn.hidden=false;
      if(!profile||!profile.agreed_at){
        const ag=store.get(AGREE_KEY);
        if(ag){ await saveProfile({name:nameOf(u),agreed_at:ag.at||new Date().toISOString()}); store.del(AGREE_KEY);
          if(ag.nl){ if(u.email) await nlSub(u.email,'signup'); else nlWant=true; }   // 가입 화면에서 [선택] 뉴스레터를 골랐으면 받기 등록
          $('[data-me-welcome]',mp).hidden=false;
          const n=safeNext(new URLSearchParams(location.search).get('next')||''); if(n&&n!==location.pathname&&!needsFinish()){location.replace(n);return} }
      }
      const agreed=!!(profile&&profile.agreed_at);
      consent.hidden=agreed;
      $('[data-me-hello]',mp).textContent=`${nameOf(u)}님의 와인`;
      $('[data-me-sub]',mp).textContent=`${providerOf(u)} 계정으로 로그인했어요${u.email?' · '+u.email:''}`;
      form.name.value=(profile&&profile.name)||nameOf(u); form.phone.value=(profile&&profile.phone)||'';
      fillSource(); setFinishing(); await loadNl(u);
      if(agreed) await loadWines(); else {wait.hidden=true; box.hidden=true}
    }
    /* 뉴스레터 받기(2026-12-22 도하). SQL(docs/supabase-newsletter.sql) 실행 전이면 칸을 숨겨요 */
    const nlBox=$('[data-me-nl]',mp), nlEmailBox=$('[data-me-nl-email]',mp);
    let nlWant=false, NL=null;   // NL: {email, on} 지금 서버 상태
    const syncNl=()=>{nlEmailBox.hidden=!form.nl.checked||(!!(user&&user.email)&&!(NL&&NL.on&&NL.email!==String(user.email).toLowerCase()))};
    form.nl.addEventListener('change',syncNl);
    async function nlSub(email,src){ const {data,error}=await client.rpc('ty_nl_subscribe',{p_email:email,p_source:src}); return !error&&data===true; }
    async function loadNl(u){
      const {data,error}=await client.rpc('ty_nl_mine');
      if(error){nlBox.hidden=true;return}
      nlBox.hidden=false;
      const on=(data||[]).find(r=>r.subscribed);
      NL=on?{email:on.email,on:true}:null;
      form.nl.checked=!!on||nlWant;
      form.nl_email.value=(on&&on.email)||u.email||'';
      syncNl();
    }
    const SRC=[...form.source.options].map(o=>o.value).filter(Boolean), etcBox=$('[data-me-src-etc]',mp);
    const syncEtc=()=>{etcBox.hidden=form.source.value!=='기타'};
    form.source.addEventListener('change',syncEtc);
    function fillSource(){
      const v=(profile&&profile.source)||'';
      if(!v) form.source.value=''; else if(SRC.includes(v)) form.source.value=v;
      else {form.source.value='기타'; form.source_etc.value=v.replace(/^기타:\s*/,'');}
      syncEtc();
      const r=String((profile&&profile.referrer)||''), m=r.match(/^(.*?)\s*·\s*(\d{4})$/);
      form.ref_name.value=m?m[1]:r; form.ref_phone4.value=m?m[2]:'';
    }
    function setFinishing(){
      const f=needsFinish(); mp.classList.toggle('finishing',f);
      $('[data-me-finish-note]',mp).hidden=!f;
      $('h2',form).textContent=f?'가입 마무리':'내 정보';
      $('button[type=submit]',form).textContent=f?'가입 마치기':'저장';
    }
    form.addEventListener('submit',async e=>{e.preventDefault();
      const upd={};
      if(!profile||!profile.agreed_at){ if(!form.age.checked||!form.privacy.checked){msg.textContent='필수 항목에 동의해 주세요.';return} upd.agreed_at=new Date().toISOString(); }
      if(!form.name.value.trim()){msg.textContent='이름을 적어 주세요.';form.name.focus();return}
      const ph=digits(form.phone.value); if(!/^01\d{8,9}$/.test(ph)){msg.textContent=ph?'휴대폰 번호를 확인해 주세요.':'휴대폰 번호를 적어 주세요.';form.phone.focus();return}
      let src=form.source.value; if(!src){msg.textContent='땡큐와인을 어떻게 알게 되셨는지 골라 주세요.';form.source.focus();return}
      if(src==='기타'){const t=form.source_etc.value.trim().slice(0,30); if(t) src='기타: '+t;}
      const rn=form.ref_name.value.trim().slice(0,30), r4=digits(form.ref_phone4.value);
      if(r4&&r4.length!==4){msg.textContent='추천인 휴대폰 뒷자리는 4자리로 적어 주세요.';form.ref_phone4.focus();return}
      if(r4&&!rn){msg.textContent='추천인 이름도 같이 적어 주세요.';form.ref_name.focus();return}
      Object.assign(upd,{name:form.name.value.trim().slice(0,50),phone:fmtPhone(ph),source:src,referrer:rn?(r4?`${rn} · ${r4}`:rn):''});
      let nlTo='';
      if(!nlBox.hidden&&form.nl.checked){
        nlTo=(nlEmailBox.hidden?(user.email||''):form.nl_email.value).trim().toLowerCase();
        if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(nlTo)){msg.textContent='뉴스레터 받을 이메일을 확인해 주세요.';nlEmailBox.hidden=false;form.nl_email.focus();return}
      }
      msg.textContent='저장하는 중…';
      const ok=await saveProfile(upd);
      if(ok&&!nlBox.hidden){
        if(nlTo&&!(NL&&NL.email===nlTo)){ if(NL) await client.rpc('ty_nl_stop_mine'); await nlSub(nlTo,'me'); }
        else if(!form.nl.checked&&NL) await client.rpc('ty_nl_stop_mine');
        nlWant=false; await loadNl(user);
      }
      msg.textContent=ok?'저장했어요.':'저장하지 못했어요. 잠시 뒤 다시 해 주세요.';
      if(ok){consent.hidden=true; const was=mp.classList.contains('finishing'); setFinishing(); loadWines();
        if(was){ $('[data-me-welcome]',mp).hidden=false; const n=safeNext(new URLSearchParams(location.search).get('next')||''); if(n&&n!==location.pathname){location.replace(n);return} window.scrollTo({top:0,behavior:'smooth'}); }}
    });
    $('[data-me-delete]',mp).addEventListener('click',async()=>{
      if(!confirm('탈퇴하면 땡큐와인 회원 정보와 별점·메모가 바로 지워져요. 매장 장부의 구매 기록(세금·영수증용)은 그대로 남아요. 탈퇴할까요?')) return;
      const {error}=await client.rpc('ty_leave');
      if(error){alert('탈퇴하지 못했어요. 010-8078-7493으로 문자 주시면 바로 처리할게요.');return}
      await client.auth.signOut().catch(()=>{}); alert('탈퇴했어요. 그동안 고마웠어요.'); location.href=REL||'./';
    });
    let chain=Promise.resolve();
    if(!client){out.hidden=false}
    onAuth(u=>{ if(client) chain=chain.then(()=>render(u)).catch(err=>console.warn(err)) });
  }

  /* ---------- 관리자: 회원 ↔ 장부 손님 연결, 구매 내역 반영 ---------- */
  const ap=$('[data-admin-page]');
  if(ap){
    const bar=$('[data-admin-bar]',ap), st=$('[data-admin-status]',ap), pend=$('[data-admin-pending]',ap), linked=$('[data-admin-linked]',ap);
    const fileIn=$('[data-admin-file]',ap), fileMsg=$('[data-admin-file-msg]',ap);
    let LEDGER=null, PROFILES=[], LINKS=[];
    const custOf=ref=>LEDGER&&LEDGER.customers.find(c=>c.ref===ref);
    const isNew=ref=>/^new-/.test(ref||'');
    const today=()=>new Date(Date.now()+9*3600e3).toISOString().slice(0,10);
    const after=(rows,since)=>since?rows.filter(r=>r.date&&r.date>=since):rows;
    function preview(ref,since){  // 연결하면 손님 '내 와인'에 보일 내용
      if(!LEDGER||!ref) return '';
      const ps=after(LEDGER.purchases.filter(p=>p.ref===ref),since), pp=after((LEDGER.prepaid||[]).filter(p=>p.ref===ref),since);
      const g={}; ps.forEach(p=>{const k=p.key||p.wine; (g[k]=g[k]||{wine:p.wine,n:0,last:''}); g[k].n+=(p.qty||1); if((p.date||'')>g[k].last) g[k].last=p.date||''});
      const ws=Object.values(g).sort((a,b)=>b.last.localeCompare(a.last));
      const bal=pp.reduce((a,r)=>a+(r.amount||0),0);
      return `<details class="aprev" open><summary>손님에게 보일 내용 · 와인 ${ws.length}종${pp.length?` · 선불권 잔액 ${bal.toLocaleString('ko-KR')}원`:''}</summary>`+
        (ws.length?`<ul>${ws.slice(0,40).map(w=>`<li><span>${esc(w.wine)}</span><span class="muted small">${w.n}병 · ${fmtD(w.last)}</span></li>`).join('')}${ws.length>40?`<li class="muted small">외 ${ws.length-40}종</li>`:''}</ul>`:'<p class="muted small">보일 구매가 없어요.</p>')+`</details>`;
    }
    function render(){
      const linkedIds=new Set(LINKS.map(l=>l.user_id));
      const srcLine=p=>p.source||p.referrer?`<span class="muted small">알게 된 경로: ${esc(p.source||'-')}${p.referrer?` · 추천인 <b>${esc(p.referrer)}</b>`:''}</span>`:'';
      const waiting=PROFILES.filter(p=>!linkedIds.has(p.id)&&p.agreed_at);
      const taken=new Set(LINKS.filter(l=>!isNew(l.ref)).map(l=>l.ref));
      const opts=LEDGER?LEDGER.customers.filter(c=>!taken.has(c.ref)).map(c=>`<option value="${esc(c.ref)}">${esc(c.name)}${c.phone?' · '+esc(c.phone):''}</option>`).join(''):'';
      const hitsOf=p=>LEDGER&&digits(p.phone)?LEDGER.customers.filter(c=>!taken.has(c.ref)&&digits(c.phone)===digits(p.phone)):[];
      // 신규로 시작한 회원 중 장부에 같은 번호 손님(=가입 뒤 첫 구매)이 생긴 사람
      const newbuy=LINKS.filter(l=>isNew(l.ref)).map(l=>{const p=PROFILES.find(x=>x.id===l.user_id)||{}, h=hitsOf(p); return {l,p,h}}).filter(x=>x.h.length===1);
      const card=(p,body)=>`<article class="arow" data-uid="${esc(p.id)}"><div class="ahead2"><b>${esc(p.name||'(이름 없음)')}</b><span class="muted small">${esc(p.phone||'번호 없음')} · ${esc(p.email||'')} · ${fmtD(p.created_at)} 가입</span>${srcLine(p)}</div>${body}</article>`;
      let h='';
      h+=newbuy.map(({l,p,h:hit})=>card(p,`<div class="linkrow"><span class="okmark">신규 회원 첫 구매</span><span class="muted small">장부 ${esc(hit[0].name)} · ${esc(hit[0].phone)} · ${fmtD(l.since)} 이후 구매만</span></div>${preview(hit[0].ref,l.since)}
          <div class="linkrow"><input type="hidden" data-ref value="${esc(hit[0].ref)}"><button class="btn wine sm" type="button" data-adopt>확인하고 보여 주기</button></div>`)).join('');
      h+=waiting.map(p=>{
        const hit=hitsOf(p), sel=hit.length===1?hit[0].ref:'';
        if(!LEDGER) return card(p,'<p class="muted small">장부 파일을 열면 같은 번호 손님을 찾아 드려요. 장부와 상관없이 바로 승인할 수도 있어요.</p><div class="linkrow"><button class="btn line sm" type="button" data-new>구매 기록 없이 승인</button></div>');
        const status=hit.length===1?'<span class="okmark">번호 일치 · 기존 손님</span>':hit.length>1?'<span class="muted small">같은 번호 손님이 여럿이에요. 골라 주세요.</span>':p.phone?'<span class="muted small">장부에 같은 번호 없음 · 신규 손님으로 보여요</span>':'<span class="muted small">번호를 아직 안 남겼어요</span>';
        return card(p,`<div class="linkrow">${status}</div>${sel?preview(sel):''}
          <div class="linkrow"><select data-ref aria-label="장부 손님"><option value="">장부 손님 고르기</option>${opts.replace(`value="${esc(sel)}"`,`value="${esc(sel)}" selected`)}</select>
          <button class="btn wine sm" type="button" data-link>${sel?'확인하고 연결':'연결'}</button>
          <button class="btn line sm" type="button" data-new>구매 기록 없이 승인</button></div>`)}).join('');   // 2026-11-30 도하: 구매 내역이 없어도 수동 승인
      pend.innerHTML=h||'<p class="muted">검토할 회원이 없어요.</p>';
      linked.innerHTML=LINKS.length?LINKS.map(l=>{const p=PROFILES.find(x=>x.id===l.user_id)||{}, c=custOf(l.ref);
        const to=isNew(l.ref)?`수동 승인 · ${fmtD(l.since)}부터 쌓는 중(아직 구매 없음)`:`장부 ${esc(c?c.name:l.ref)}${l.since?` · ${fmtD(l.since)} 이후 구매만`:''}`;
        return `<article class="arow" data-uid="${esc(l.user_id)}"><div class="ahead2"><button class="aname" type="button" data-view aria-expanded="false" title="손님이 보는 구매 목록 보기"><b>${esc(p.name||'(이름 없음)')}</b> <span aria-hidden="true">▾</span></button><span class="muted small">${esc(p.phone||'')} → ${to} · ${fmtD(l.linked_at)} 연결</span>${srcLine(p)}
          <button class="btn line sm" type="button" data-unlink>연결 끊기</button></div><div class="aview" data-view-box hidden></div></article>`}).join(''):'<p class="muted">연결된 회원이 아직 없어요.</p>';
      const cnt=$('[data-admin-count]',ap); if(cnt) cnt.textContent=(newbuy.length+waiting.length)?`검토할 회원 ${newbuy.length+waiting.length}명`:'';
    }
    async function load(){
      if(!client||!user){bar.hidden=true;return}
      const [{data:ps,error:e1},{data:ls}]=await Promise.all([
        client.from('ty_profiles').select('*').order('created_at',{ascending:false}).limit(2000),
        client.from('ty_links').select('*').limit(2000)]);
      if(e1){st.textContent='불러오지 못했어요: '+e1.message;bar.hidden=true;return}
      PROFILES=ps||[]; LINKS=ls||[];
      if(PROFILES.length<=1&&!LINKS.length&&!(PROFILES[0]&&PROFILES[0].id!==user.id)){
        st.textContent=PROFILES.length?'아직 다른 회원이 없거나, 관리자로 등록된 계정이 아니에요.':'보이는 회원이 없어요. 관리자로 등록된 계정이 아니면 비어 보여요.'; }
      else st.textContent=`회원 ${PROFILES.length}명 · 연결 ${LINKS.length}명`;
      bar.hidden=false; render();
    }
    function rowsFor(ref,since){ return after(LEDGER.purchases.filter(p=>p.ref===ref),since).map(p=>({id:p.id,ref:p.ref,date:p.date||null,wine_key:p.key,wine:String(p.wine).slice(0,120),qty:p.qty||null,updated_at:new Date().toISOString()})) }
    async function push(ref,since){  // 이 손님 구매 줄만 올리고(신규 회원은 가입 이후 것만), 장부에서 지워진 줄은 서버에서도 지워요
      if(isNew(ref)) return 0;
      const rows=rowsFor(ref,since);
      if(rows.length){ const {error}=await client.from('ty_purchases').upsert(rows); if(error) throw error; }
      const {data:have}=await client.from('ty_purchases').select('id').eq('ref',ref).limit(5000);
      const keep=new Set(rows.map(r=>r.id)), gone=(have||[]).map(r=>r.id).filter(id=>!keep.has(id));
      if(gone.length){ const {error}=await client.from('ty_purchases').delete().in('id',gone); if(error) throw error; }
      // 선불권(이 손님 것만)
      const pp=after((LEDGER.prepaid||[]).filter(p=>p.ref===ref),since).map(p=>({id:p.id,ref,date:p.date||null,kind:p.kind,amount:p.amount,label:String(p.label||'').slice(0,120),updated_at:new Date().toISOString()}));
      if(pp.length){ const {error}=await client.from('ty_prepaid').upsert(pp); if(error) throw error; }
      const {data:havePP}=await client.from('ty_prepaid').select('id').eq('ref',ref).limit(2000);
      const keepPP=new Set(pp.map(r=>r.id)), gonePP=(havePP||[]).map(r=>r.id).filter(id=>!keepPP.has(id));
      if(gonePP.length){ const {error}=await client.from('ty_prepaid').delete().in('id',gonePP); if(error) throw error; }
      return rows.length;
    }
    fileIn.addEventListener('change',async()=>{
      const f=fileIn.files[0]; if(!f) return;
      try{ const j=JSON.parse(await f.text()); if(j.kind!=='thankyouwine-ledger'||!Array.isArray(j.customers)||!Array.isArray(j.purchases)) throw new Error('형식');
        LEDGER=j; fileMsg.textContent=`${f.name} · 손님 ${j.customers.length}명 · ${fmtD(j.made)} 만든 파일 (파일은 이 브라우저 안에서만 읽어요)`; render();
      }catch(e){ LEDGER=null; fileMsg.textContent='장부 파일이 아니에요. ledger_export.py 로 만든 파일을 골라 주세요.'; }
    });
    // 2026-11-30 도하: 관리자 화면에서 회원 이름을 누르면 그 손님 '내 와인'에 보이는 구매 목록을 그대로 봐요
    async function showView(row){
      const box=$('[data-view-box]',row), btn=$('[data-view]',row), uid=row.dataset.uid, l=LINKS.find(x=>x.user_id===uid);
      const open=box.hidden; box.hidden=!open; btn.setAttribute('aria-expanded',open); if(!open||!l) return;
      box.innerHTML='<p class="muted small">불러오는 중…</p>';
      const [{data:rows,error},{data:pp},{data:revs}]=await Promise.all([
        client.from('ty_purchases').select('id,date,wine_key,wine,qty').eq('ref',l.ref).order('date',{ascending:false}).limit(2000),
        client.from('ty_prepaid').select('date,kind,amount,label').eq('ref',l.ref).order('date',{ascending:true}).limit(500),
        client.from('ty_reviews').select('wine_key,stars,note').eq('user_id',uid)]);
      if(error){box.innerHTML=`<p class="muted small">불러오지 못했어요: ${esc(error.message)}</p>`;return}
      const R={}; (revs||[]).forEach(r=>R[r.wine_key]=r);
      // 2026-11-30 도하: 와인별 말고 구매 건(장부 판매 한 건)별로
      const O=new Map(); (rows||[]).forEach(r=>{const k=String(r.id).split(':')[0], o=O.get(k)||{date:r.date||'',items:[]}; o.items.push(r); O.set(k,o)});
      const os=[...O.values()].sort((a,b)=>b.date.localeCompare(a.date)), bal=(pp||[]).reduce((a,r)=>a+(r.amount||0),0);
      const kinds=new Set((rows||[]).map(r=>r.wine_key)).size, bottles=(rows||[]).reduce((a,r)=>a+(r.qty||1),0);
      const head=`<p class="small"><b>구매 ${os.length}건</b> · 와인 ${kinds}종 ${bottles}병 · 별점 ${[...new Set((rows||[]).map(r=>r.wine_key))].filter(k=>R[k]&&R[k].stars).length}개${(pp||[]).length?` · 선불권 잔액 ${bal.toLocaleString('ko-KR')}원`:''}</p>`;
      const it=r=>{const w=WI[r.wine_key], v=R[r.wine_key]||{}, nm=w?`<a href="${REL}wines/?w=${esc(r.wine_key)}" target="_blank" rel="noopener">${esc(w.k)}</a>`:esc(r.wine);
        return `<li><span>${nm}${v.stars?` <span class="astar">${'★'.repeat(v.stars)}</span>`:''}${v.note?`<br><span class="muted small">“${esc(v.note)}”</span>`:''}</span><span class="muted small">${r.qty||1}병</span></li>`};
      box.innerHTML=head+(os.length?os.map(o=>`<div class="aorder"><p class="aodate"><b>${fmtD(o.date)}</b> <span class="muted small">${o.items.reduce((a,r)=>a+(r.qty||1),0)}병</span></p><ul>${o.items.map(it).join('')}</ul></div>`).join(''):`<p class="muted small">${l.since?fmtD(l.since)+' 승인 · 아직 기록된 구매가 없어요.':'아직 기록된 구매가 없어요.'}</p>`);
    }
    ap.addEventListener('click',async e=>{
      const vb=e.target.closest('[data-view]');
      if(vb){ showView(vb.closest('[data-uid]')); return; }
      const lb=e.target.closest('[data-link]');
      if(lb){ const row=lb.closest('[data-uid]'), uid=row.dataset.uid, ref=$('[data-ref]',row).value;
        if(!ref){alert('장부 손님을 골라 주세요.');return}
        const p=PROFILES.find(x=>x.id===uid)||{}, c=custOf(ref)||{};
        if(digits(p.phone)!==digits(c.phone)&&!confirm(`회원 번호(${p.phone||'없음'})와 장부 번호(${c.phone||'없음'})가 달라요. 본인이 맞는지 확인하셨나요?`)) return;
        lb.disabled=true;
        try{ const {error}=await client.from('ty_links').insert({user_id:uid,ref}); if(error) throw error;
          const n=await push(ref); st.textContent=`${p.name||''}님 연결, 구매 ${n}줄 반영했어요.`; await load();
        }catch(err){ alert('연결하지 못했어요: '+(err.message||err)); lb.disabled=false; }
        return; }
      const nb=e.target.closest('[data-new]');
      if(nb){ const uid=nb.closest('[data-uid]').dataset.uid, p=PROFILES.find(x=>x.id===uid)||{};
        if(!confirm(`${p.name||''}님을 구매 기록 없이 승인할게요. 바로 특가를 볼 수 있고, 내 와인은 오늘(${today()}) 이후 구매부터 쌓여요.`)) return;
        nb.disabled=true;
        const {error}=await client.from('ty_links').insert({user_id:uid,ref:'new-'+uid.replace(/-/g,'').slice(0,20),since:today()});
        if(error){alert('저장하지 못했어요: '+error.message);nb.disabled=false;return}
        st.textContent=`${p.name||''}님을 승인했어요. 장부에 같은 번호로 구매가 생기면 여기 '검토할 회원'에 다시 떠서 구매 기록을 이어 붙일 수 있어요.`; await load(); return; }
      const ab=e.target.closest('[data-adopt]');
      if(ab){ const row=ab.closest('[data-uid]'), uid=row.dataset.uid, ref=$('[data-ref]',row).value, l=LINKS.find(x=>x.user_id===uid)||{};
        ab.disabled=true;
        try{ const {error}=await client.from('ty_links').update({ref}).eq('user_id',uid); if(error) throw error;
          const n=await push(ref,l.since); st.textContent=`첫 구매 ${n}줄을 보여 주기 시작했어요.`; await load();
        }catch(err){ alert('반영하지 못했어요: '+(err.message||err)); ab.disabled=false; }
        return; }
      const ub=e.target.closest('[data-unlink]');
      if(ub){ const uid=ub.closest('[data-uid]').dataset.uid;
        if(!confirm('연결을 끊으면 이 회원에게 보이던 구매 내역이 서버에서 지워져요(별점·메모는 남아요). 끊을까요?')) return;
        const {error}=await client.from('ty_links').delete().eq('user_id',uid);
        if(error){alert('끊지 못했어요: '+error.message);return} await load(); return; }
      if(e.target.closest('[data-admin-sync]')){
        if(!LEDGER){alert('먼저 장부 파일을 열어 주세요.');return}
        const b=e.target.closest('[data-admin-sync]'); b.disabled=true; let n=0,miss=0;
        try{ for(const l of LINKS){ if(isNew(l.ref)) continue; if(!custOf(l.ref)){miss++;continue} n+=await push(l.ref,l.since); }
          st.textContent=`연결된 ${LINKS.filter(l=>!isNew(l.ref)).length-miss}명 구매 ${n}줄 반영했어요.`+(miss?` (장부 파일에 없는 손님 ${miss}명은 그대로 뒀어요)`:'');
        }catch(err){ st.textContent='반영하다 멈췄어요: '+(err.message||err); }
        b.disabled=false; return; }
      if(e.target.closest('[data-admin-reload]')) load();
    });
    onAuth(u=>{ $$('[data-admin-login] [data-login-provider]',ap).forEach(b=>b.hidden=!!u); $('[data-admin-who]',ap).textContent=u?`${nameOf(u)} · ${u.email||''}`:''; load(); });
  }

  /* ---------- 찜하기 · 평균 별점 · '많이 찜한/문의 많은 와인' (와인 목록·와인 페이지·내 와인) ---------- */
  const LOCAL_SAVES='ty-saves', NOTE_OFF='ty-save-note-off';
  const HEART='<svg viewBox="10 8 130 120" aria-hidden="true"><path d="M75 118 C 30 88 14 62 22 38 C 30 14 62 12 75 36 C 88 12 120 14 128 38 C 136 62 120 88 75 118 Z"/></svg>';
  let SAVED=new Set(store.get(LOCAL_SAVES)||[]), serverSaves=false;
  const hasSocial=()=>$('[data-save]')||$('[data-stats]')||$('[data-me-saved]');
  function paintSaves(){
    $$('[data-save]').forEach(b=>{const on=SAVED.has(b.dataset.save); b.setAttribute('aria-pressed',on); b.setAttribute('aria-label',on?'찜 해제':'찜하기');
      const l=$('[data-save-label]',b); if(l) l.textContent=on?'찜했어요':'찜하기';});
    paintSavedList();
  }
  function saveNote(){
    const n=$('[data-save-note]'); if(!n) return;
    if(user||store.get(NOTE_OFF)||!SAVED.size){n.hidden=true;return}
    n.innerHTML=`찜한 와인은 지금 이 기기에만 남아 있어요. <a class="textlink" href="${REL}login/?next=${encodeURIComponent(location.pathname)}">로그인</a>하면 휴대폰·컴퓨터 어디서든 찜한 와인을 모아 볼 수 있어요. <button type="button" class="noteclose" aria-label="닫기">×</button>`;
    n.hidden=false; $('.noteclose',n).onclick=()=>{store.set(NOTE_OFF,1);n.hidden=true};
  }
  async function loadServerSaves(){
    if(!client||!user){serverSaves=false; SAVED=new Set(store.get(LOCAL_SAVES)||[]); return}
    const {data,error}=await client.from('ty_saves').select('wine_key').eq('user_id',user.id).limit(2000);
    if(error){serverSaves=false; return}
    serverSaves=true;
    const local=store.get(LOCAL_SAVES)||[], have=new Set((data||[]).map(r=>r.wine_key));
    const add=local.filter(k=>!have.has(k));   // 로그인 전에 이 기기에서 찜한 것을 계정으로 옮겨요
    if(add.length){ const {error:e2}=await client.from('ty_saves').upsert(add.map(k=>({user_id:user.id,wine_key:k}))); if(!e2){add.forEach(k=>have.add(k)); store.del(LOCAL_SAVES);} }
    else if(local.length) store.del(LOCAL_SAVES);
    SAVED=have;
  }
  document.addEventListener('click',async e=>{
    const b=e.target.closest('[data-save]'); if(!b) return; e.preventDefault();
    const k=b.dataset.save, on=!SAVED.has(k);
    if(on) SAVED.add(k); else SAVED.delete(k);
    paintSaves();
    if(serverSaves&&user){
      const q=on?client.from('ty_saves').upsert({user_id:user.id,wine_key:k}):client.from('ty_saves').delete().eq('user_id',user.id).eq('wine_key',k);
      const {error}=await q; if(error){ if(on) SAVED.delete(k); else SAVED.add(k); paintSaves(); alert('저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.'); }
    } else { store.set(LOCAL_SAVES,[...SAVED].slice(0,500)); }
    saveNote();
  });
  /* 문의 버튼 누른 횟수(익명, 와인마다 한 브라우저에서 하루 한 번만) */
  document.addEventListener('click',e=>{
    const a=e.target.closest('[data-ask]'); if(!a||!client) return;
    const k=a.dataset.ask, day=new Date().toISOString().slice(0,10), mem=store.get('ty-asked')||{};
    if(mem[k]===day) return; mem[k]=day; store.set('ty-asked',mem);
    client.rpc('ty_ask',{k}).then(()=>{},()=>{});
  },true);
  /* 평균 별점·배지 */
    async function paintStats(){
    const slots=$$('[data-stats]'); if(!slots.length||!client) return;
    const {data,error}=await client.rpc('ty_wine_stats'); if(error||!data) return;
    const top=(f,min)=>new Set(data.filter(r=>r[f]>=min).sort((a,b)=>b[f]-a[f]).slice(0,10).map(r=>r.wine_key));
    const saved=top('saves_n',3), asked=top('asks_n',5), by={}; data.forEach(r=>by[r.wine_key]=r);
    slots.forEach(el=>{const r=by[el.dataset.stats]; if(!r) return;
      let h='';
      if(r.stars_avg) h+=`<span class="wrate" title="산 와인에 회원 ${r.stars_n}명이 남긴 평균"><span class="wrk">회원 평점</span><b>${(+r.stars_avg).toFixed(1)}</b><span class="meter" aria-hidden="true"><i style="width:${Math.round(r.stars_avg/5*100)}%"></i></span><span class="wrn">${r.stars_n}명</span></span>`;
      const bs=[]; if(asked.has(r.wine_key)) bs.push('<span class="hb">문의 많은 와인</span>'); if(saved.has(r.wine_key)) bs.push('<span class="hb">많이 찜한 와인</span>');
      if(bs.length) h+=`<span class="hbs">${bs.join('')}</span>`;
      if(h){el.innerHTML=h;el.hidden=false}});
  }
  /* 내 와인: 찜한 와인 */
  function paintSavedList(){
    const box=$('[data-me-saved]'); if(!box) return;
    const keys=[...SAVED].filter(k=>WI[k]);
    box.innerHTML=keys.length?keys.map(k=>{const w=WI[k];
      const pic=w.i?`<div class="wimg"><img src="${REL}${esc(w.i)}" alt="" loading="lazy" width="300" height="480"></div>`:`<div class="wimg none" aria-hidden="true">${$('.logo .mark')?$('.logo .mark').outerHTML:''}</div>`;
      return `<li class="wine mywine">${pic}<div class="wbody"><div class="wtop"><span class="wstyle">${esc([w.s,w.c].filter(Boolean).join(' · '))}</span></div><h3><a href="${REL}wines/?w=${esc(k)}">${esc(w.k)}</a></h3><div class="wacts"><a class="btn line sm" href="${REL}wines/?w=${esc(k)}">와인 카드 보기</a><button class="wsave" type="button" data-save="${esc(k)}" aria-pressed="true" aria-label="찜 해제">${HEART}<span data-save-label>찜했어요</span></button></div></div></li>`}).join('')
      :`<p class="muted">아직 찜한 와인이 없어요. <a class="textlink" href="${REL}wines/">와인 목록</a>에서 하트를 눌러 보세요.</p>`;
  }
  /* 관리자 '앱 알림 보내기'(assets/push-admin.js)가 같은 로그인을 써요 */
  /* '모이면 할인'(assets/together.js)는 특가 채우기(fillPrices)와 예약 창에 미리 넣을 이름·번호(profile)를 같이 써요 */
  window.TYMembers={get client(){return client}, get user(){return user}, get profile(){return profile}, onAuth, fillPrices};

  if(hasSocial()){
    paintSaves(); saveNote(); paintStats();
    if(client) onAuth(async()=>{ await loadServerSaves(); paintSaves(); saveNote(); });
  }
})();
