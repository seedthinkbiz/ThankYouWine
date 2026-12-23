/* 와인 지도 (/wines/map/, 2026-12-17). 멀리서는 나라 핀, 확대하면 산지 핀. 핀 누르면 오른쪽(폰은 아래)에 그 지역 와인. */
(function(){
  const el=document.getElementById('wmmap'); if(!el||!window.L) return;
  const D=JSON.parse(document.getElementById('wmdata').textContent);
  const REL=document.documentElement.getAttribute('data-rel')||'';
  const side=document.getElementById('wmside');
  const ZOOM_SPLIT=5;
  let style='', nowOnly=false, sel=null;   // sel = {t:'pin',i} | {t:'c',c}
  const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const shown=()=>D.wines.filter(w=>(!style||w.s===style)&&(!nowOnly||w.t==='n'));

  const map=L.map(el,{scrollWheelZoom:false,worldCopyJump:true,minZoom:1.5,maxZoom:11,zoomSnap:.5});
  map.attributionControl.setPrefix(false);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:18,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> 기여자'}).addTo(map);
  el.addEventListener('click',()=>map.scrollWheelZoom.enable(),{once:true});   // 페이지 스크롤 중 지도가 확대되지 않게, 한 번 누른 뒤부터 휠 확대

  const layer=L.layerGroup().addTo(map);
  function icon(n,cls){
    const d=Math.round(26+Math.min(30,Math.sqrt(n)*3.2));
    return L.divIcon({className:'wmpin'+(cls?' '+cls:''),html:'<span style="width:'+d+'px;height:'+d+'px">'+n+'</span>',iconSize:[d,d],iconAnchor:[d/2,d/2]});
  }
  function counts(){
    const W=shown(), byPin={}, byC={};
    W.forEach(w=>{byPin[w.p]=(byPin[w.p]||0)+1; const c=D.pins[w.p].c; byC[c]=(byC[c]||0)+1;});
    return {W,byPin,byC};
  }
  function draw(){
    layer.clearLayers();
    const {byPin,byC}=counts();
    if(map.getZoom()<ZOOM_SPLIT){
      D.countries.forEach(c=>{const n=byC[c.c]; if(!n) return;
        L.marker([c.y,c.x],{icon:icon(n,'country'),title:c.c+' '+n+'종',keyboard:true}).bindTooltip(c.c,{direction:'top',offset:[0,-14]})
          .on('click',()=>pickCountry(c.c,true)).addTo(layer);});
    }else{
      D.pins.forEach((p,i)=>{const n=byPin[i]; if(!n) return;
        const on=sel&&sel.t==='pin'&&sel.i===i;
        L.marker([p.y,p.x],{icon:icon(n,(p.o?'other':'')+(on?' on':'')),title:p.n+' '+n+'종',keyboard:true,zIndexOffset:on?1000:0})
          .bindTooltip(p.o?p.c:p.n,{direction:'top',offset:[0,-14]})
          .on('click',()=>pickPin(i)).addTo(layer);});
    }
  }
  function boundsOf(c){
    const pts=D.pins.filter(p=>p.c===c&&!p.o).map(p=>[p.y,p.x]);
    if(!pts.length){const k=D.countries.find(x=>x.c===c); return L.latLng(k.y,k.x).toBounds(500000);}
    const b=L.latLngBounds(pts); return b.pad(pts.length>1?.25:0);
  }
  const STAT={n:'<span class="wbadge now">지금 매장에</span>',o:'<span class="wbadge order">주문 가능</span>',s:'<span class="wbadge">품절</span>',d:'<span class="wbadge disc">단종</span>'};
  function wineLi(w){
    const meta=[w.v,w.r,w.g].filter(Boolean).join(' · ');
    const img=w.i?'<img src="'+REL+esc(w.i)+'" alt="" loading="lazy" width="40" height="64">':'<span class="wmnoimg" aria-hidden="true"></span>';
    return '<li><a href="'+REL+esc(w.u)+'">'+img+'<span class="wmw"><b>'+esc(w.k)+'</b><span class="wmmeta">'+esc(w.s)+(meta?' · '+esc(meta):'')+'</span>'+(STAT[w.t]||'')+'</span></a></li>';
  }
  function sortW(a){return a.slice().sort((x,y)=>(x.t==='n'?0:1)-(y.t==='n'?0:1)||(x.i?0:1)-(y.i?0:1)||x.k.localeCompare(y.k,'ko'));}
  function renderHome(){
    const {W,byC}=counts();
    const cs=D.countries.filter(c=>byC[c.c]).sort((a,b)=>byC[b.c]-byC[a.c]);
    side.innerHTML='<h2>나라별</h2><p class="wmsub">'+W.length+'종'+(nowOnly?' (지금 매장에)':'')+'</p><ul class="wmcs">'+
      cs.map(c=>'<li><button type="button" data-c="'+esc(c.c)+'"><span>'+esc(c.c)+'</span><b>'+byC[c.c]+'</b></button></li>').join('')+'</ul>'+
      (cs.length?'':'<p class="wmsub">조건에 맞는 와인이 없어요.</p>');
  }
  function renderCountry(c){
    const {W,byPin}=counts();
    const pins=D.pins.map((p,i)=>({p,i,n:byPin[i]||0})).filter(x=>x.p.c===c&&x.n).sort((a,b)=>(a.p.o?1:0)-(b.p.o?1:0)||b.n-a.n);
    const total=W.filter(w=>D.pins[w.p].c===c).length;
    side.innerHTML='<button class="textlink wmback" type="button" data-home>← 나라 목록</button><h2>'+esc(c)+'</h2><p class="wmsub">'+total+'종 · 산지를 눌러 보세요</p><ul class="wmcs">'+
      pins.map(x=>'<li><button type="button" data-pin="'+x.i+'"><span>'+esc(x.p.n)+'</span><b>'+x.n+'</b></button></li>').join('')+'</ul>';
  }
  function renderPin(i){
    const p=D.pins[i], W=sortW(shown().filter(w=>w.p===i));
    side.innerHTML='<button class="textlink wmback" type="button" data-country="'+esc(p.c)+'">← '+esc(p.c)+'</button><h2>'+esc(p.o?p.c:p.n)+'</h2><p class="wmsub">'+(p.o?'지역 표기 없음 · ':esc(p.c)+' · ')+W.length+'종</p>'+
      (W.length?'<ul class="wmwines">'+W.map(wineLi).join('')+'</ul>':'<p class="wmsub">조건에 맞는 와인이 없어요.</p>');
  }
  function render(){ if(!sel) renderHome(); else if(sel.t==='c') renderCountry(sel.c); else renderPin(sel.i); }
  function pickCountry(c,fly){ sel={t:'c',c}; if(fly) map.flyToBounds(boundsOf(c),{maxZoom:7,duration:.8}); render(); draw(); }
  function pickPin(i){
    sel={t:'pin',i}; const p=D.pins[i];
    if(map.getZoom()<ZOOM_SPLIT) map.flyTo([p.y,p.x],6,{duration:.8}); else map.panTo([p.y,p.x]);
    render(); draw();
    if(window.matchMedia('(max-width:860px)').matches) side.scrollIntoView({behavior:'smooth',block:'start'});
  }
  side.addEventListener('click',e=>{
    const b=e.target.closest('button'); if(!b) return;
    if(b.hasAttribute('data-home')){ sel=null; map.flyToBounds(ALL,{duration:.8}); render(); draw(); }
    else if(b.dataset.c) pickCountry(b.dataset.c,true);
    else if(b.dataset.country) pickCountry(b.dataset.country,true);
    else if(b.dataset.pin) pickPin(+b.dataset.pin);
  });
  document.getElementById('wmchips').addEventListener('click',e=>{
    const b=e.target.closest('[data-style]'); if(!b) return;
    style=b.dataset.style;
    document.querySelectorAll('#wmchips .chip').forEach(x=>x.setAttribute('aria-pressed',x===b?'true':'false'));
    render(); draw();
  });
  document.getElementById('wmnow').addEventListener('change',e=>{nowOnly=e.target.checked; render(); draw();});
  map.on('zoomend',draw);
  const ALL=L.latLngBounds(D.countries.map(c=>[c.y,c.x])).pad(.06);
  map.fitBounds(ALL);
  render(); draw();
})();
