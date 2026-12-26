/* html-report helpers — progressive enhancement; page is fully readable without this. */
(function(){
  var d=document, root=d.documentElement; root.classList.add('js');
  var $=function(s,c){return (c||d).querySelector(s)}, $$=function(s,c){return Array.prototype.slice.call((c||d).querySelectorAll(s))};
  var store={get:function(k){try{return localStorage.getItem(k)}catch(e){return null}},set:function(k,v){try{localStorage.setItem(k,v)}catch(e){}}};

  /* Theme: Light / Auto / Dark  ([data-theme-switch] > button[data-mode]).
     auto (default) = no data-theme attribute -> CSS follows prefers-color-scheme live.
     light/dark     = data-theme on <html> overrides the OS. Choice persists in localStorage('report-theme'),
     shared by every report opened from the same origin (e.g. all local files). Head script applies it before first paint. */
  function getMode(){var m=store.get('report-theme');return m==='light'||m==='dark'?m:'auto'}
  function setMode(m,silent){
    if(m!=='light'&&m!=='dark')m='auto';
    if(m==='auto')root.removeAttribute('data-theme'); else root.setAttribute('data-theme',m);
    store.set('report-theme',m);
    $$('[data-theme-switch] [data-mode]').forEach(function(b){var on=b.dataset.mode===m;b.setAttribute('aria-checked',on);b.setAttribute('aria-pressed',on);b.tabIndex=on?0:-1});
    if(!silent)d.dispatchEvent(new Event('report:theme'));
  }
  $$('[data-theme-switch]').forEach(function(g){var bs=$$('[data-mode]',g);
    bs.forEach(function(b,i){b.addEventListener('click',function(){setMode(b.dataset.mode)});
      b.addEventListener('keydown',function(e){var k=e.key==='ArrowRight'||e.key==='ArrowDown'?1:e.key==='ArrowLeft'||e.key==='ArrowUp'?-1:0;
        if(k){e.preventDefault();var n=bs[(i+k+bs.length)%bs.length];n.focus();setMode(n.dataset.mode)}})})});
  setMode(getMode(),true);

  /* Tabs: .tabs > .tablist > button[data-tab=panelId] ; .tab-panel#panelId */
  $$('.tabs').forEach(function(t){
    var btns=$$('.tablist button',t);
    function sel(id){btns.forEach(function(b){var on=b.dataset.tab===id;b.setAttribute('aria-selected',on);b.tabIndex=on?0:-1;var p=d.getElementById(b.dataset.tab);if(p)p.hidden=!on;})}
    btns.forEach(function(b,i){b.setAttribute('role','tab');b.addEventListener('click',function(){sel(b.dataset.tab)});
      b.addEventListener('keydown',function(e){var k=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;if(k){var n=btns[(i+k+btns.length)%btns.length];n.focus();sel(n.dataset.tab)}})});
    $('.tablist',t).setAttribute('role','tablist'); if(btns[0]) sel((btns.filter(function(b){return b.hasAttribute('data-default')})[0]||btns[0]).dataset.tab);
  });

  /* Segmented view switch: .seg[data-target=sel] > button[data-view=x] → sets target[data-view]; children with [data-show~=x] visible */
  $$('.seg[data-target]').forEach(function(s){
    var tgt=$(s.dataset.target), btns=$$('button',s);
    function set(v){btns.forEach(function(b){b.setAttribute('aria-pressed',b.dataset.view===v)}); tgt.dataset.view=v;
      $$('[data-show]',tgt).forEach(function(el){el.hidden=el.dataset.show.split(' ').indexOf(v)<0})}
    btns.forEach(function(b){b.addEventListener('click',function(){set(b.dataset.view)})}); if(btns[0]) set(btns[0].dataset.view);
  });

  /* Filtering: input[data-filter=sel] text + .chips[data-filter-chips=sel] > .chip[data-value]; items = [data-item] or tbody tr; items carry data-tags="a b" */
  function applyFilter(scopeSel){
    var scope=$(scopeSel); if(!scope) return;
    var inp=$('input[data-filter="'+scopeSel+'"]'), q=inp?inp.value.trim().toLowerCase():'';
    var active={}; $$('.chips[data-filter-chips="'+scopeSel+'"]').forEach(function(g){var vals=$$('.chip[aria-pressed="true"]',g).map(function(c){return c.dataset.value});if(vals.length&&vals.indexOf('*')<0)active[g.dataset.group||'g']=vals});
    var items=$$('[data-item]',scope); if(!items.length) items=$$('tbody tr',scope); var shown=0;
    items.forEach(function(it){var txt=it.textContent.toLowerCase(), tags=(it.dataset.tags||'').split(' '), ok=!q||txt.indexOf(q)>=0;
      for(var g in active){ if(!active[g].some(function(v){return tags.indexOf(v)>=0})) ok=false; }
      it.hidden=!ok; if(ok) shown++;});
    var empty=$('.empty-note',scope.parentNode); if(empty) empty.style.display=shown?'none':'block';
    var cnt=$('[data-count="'+scopeSel+'"]'); if(cnt) cnt.textContent=shown+' / '+items.length;
  }
  $$('input[data-filter]').forEach(function(i){i.addEventListener('input',function(){applyFilter(i.dataset.filter)})});
  $$('.chips[data-filter-chips]').forEach(function(g){
    var multi=g.hasAttribute('data-multi');
    $$('.chip',g).forEach(function(c){ if(!c.hasAttribute('aria-pressed')) c.setAttribute('aria-pressed','false');
      c.addEventListener('click',function(){
        if(multi&&c.dataset.value!=='*'){c.setAttribute('aria-pressed',c.getAttribute('aria-pressed')!=='true'); var all=$('.chip[data-value="*"]',g); if(all) all.setAttribute('aria-pressed','false');}
        else $$('.chip',g).forEach(function(o){o.setAttribute('aria-pressed',o===c)});
        applyFilter(g.dataset.filterChips);});});
    applyFilter(g.dataset.filterChips);
  });

  /* Sortable tables: table.sortable ; th[data-type=num] for numeric ; td[data-sort] overrides value */
  $$('table.sortable').forEach(function(tb){
    $$('thead th',tb).forEach(function(th,ci){ th.tabIndex=0;
      function go(){var asc=th.getAttribute('aria-sort')!=='ascending', num=th.dataset.type==='num', body=tb.tBodies[0];
        $$('thead th',tb).forEach(function(o){o.removeAttribute('aria-sort')}); th.setAttribute('aria-sort',asc?'ascending':'descending');
        $$('tr',body).sort(function(a,b){var x=a.cells[ci],y=b.cells[ci];x=x.dataset.sort||x.textContent.trim();y=y.dataset.sort||y.textContent.trim();
          if(num){x=parseFloat(x.replace(/[^\d.-]/g,''))||0;y=parseFloat(y.replace(/[^\d.-]/g,''))||0;return asc?x-y:y-x}
          return asc?x.localeCompare(y,undefined,{numeric:true}):y.localeCompare(x,undefined,{numeric:true})}).forEach(function(r){body.appendChild(r)});}
      th.addEventListener('click',go); th.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();go()}});
    });
  });

  /* Expand/collapse all details: [data-expand-all=scopeSel] */
  $$('[data-expand-all]').forEach(function(b){b.addEventListener('click',function(){
    var ds=$$('details',$(b.dataset.expandAll)||d), open=ds.some(function(x){return !x.open}); ds.forEach(function(x){x.open=open});})});

  /* Copy: button[data-copy=sel] copies target's text */
  $$('[data-copy]').forEach(function(b){b.addEventListener('click',function(){
    var t=$(b.dataset.copy); if(!t) return; var txt=t.innerText, old=b.textContent;
    function done(){b.textContent='Copied ✓';setTimeout(function(){b.textContent=old},1200)}
    if(navigator.clipboard) navigator.clipboard.writeText(txt).then(done,function(){}); else {var r=d.createRange();r.selectNodeContents(t);var s=getSelection();s.removeAllRanges();s.addRange(r);try{d.execCommand('copy');done()}catch(e){}}
  })});

  /* Diagram nodes: [data-node=id] click → copies <template id="node-id"> into [data-node-panel] */
  $$('[data-node]').forEach(function(n){ n.setAttribute('tabindex','0'); n.setAttribute('role','button');
    function show(){var tpl=d.getElementById('node-'+n.dataset.node), panel=$('[data-node-panel]'); if(!tpl||!panel) return;
      $$('[data-node]').forEach(function(o){o.classList.toggle('selected',o===n)}); panel.innerHTML=''; panel.appendChild(tpl.content.cloneNode(true));}
    n.addEventListener('click',show); n.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();show()}});
  });

  /* Checklist progress: input[type=checkbox][data-progress=barSel] ; state saved per page */
  var pageKey='report-checks:'+location.pathname+d.title;
  var checks={}; try{checks=JSON.parse(store.get(pageKey)||'{}')}catch(e){}
  function prog(sel){var boxes=$$('input[data-progress="'+sel+'"]'), done=boxes.filter(function(b){return b.checked}).length, bar=$(sel);
    if(bar){var sp=$('span',bar); if(sp) sp.style.width=(boxes.length?done/boxes.length*100:0)+'%'} var lab=$('[data-progress-label="'+sel+'"]'); if(lab) lab.textContent=done+' / '+boxes.length;}
  $$('input[data-progress]').forEach(function(b,i){var k=b.id||('c'+i); if(k in checks) b.checked=checks[k];
    b.addEventListener('change',function(){checks[k]=b.checked;store.set(pageKey,JSON.stringify(checks));prog(b.dataset.progress)}); prog(b.dataset.progress);});

  /* ── Viz runtime: window.R ─────────────────────────────────────────────
     R.css('--accent')      → current token value (re-read after theme change)
     R.onTheme(fn)          → fn() on toggle or OS theme change (re-color charts/3D)
     R.tip.show(evt, html) / R.tip.hide()  → shared tooltip
     R.webgl()              → true if WebGL is available (gate three.js; show fallback otherwise)
     R.reduced              → prefers-reduced-motion (skip autoplay/rotation)
     R.visible(el, fn)      → fn(true/false) when el enters/leaves viewport (pause render loops off-screen)
     R.theme.get() / R.theme.set('light'|'dark'|'auto') / R.theme.isDark()
     R.esc(str)             → HTML-escape */
  var tipEl=d.createElement('div'); tipEl.className='tip'; tipEl.setAttribute('role','tooltip'); d.body.appendChild(tipEl);
  var themeFns=[]; function fireTheme(){themeFns.forEach(function(f){try{f()}catch(e){console.error(e)}})}
  d.addEventListener('report:theme',fireTheme); try{matchMedia('(prefers-color-scheme: dark)').addEventListener('change',fireTheme)}catch(e){}
  window.R={
    css:function(n){return getComputedStyle(root).getPropertyValue(n).trim()},
    onTheme:function(f){themeFns.push(f)},
    tip:{show:function(e,h){tipEl.innerHTML=h;tipEl.classList.add('on');var x=e.clientX+14,y=e.clientY+14,w=tipEl.offsetWidth,hh=tipEl.offsetHeight;
          if(x+w>innerWidth-8)x=e.clientX-w-14; if(y+hh>innerHeight-8)y=e.clientY-hh-14; tipEl.style.left=x+'px';tipEl.style.top=y+'px'},
         hide:function(){tipEl.classList.remove('on')}},
    webgl:function(){try{var c=d.createElement('canvas');return !!(window.WebGLRenderingContext&&(c.getContext('webgl2')||c.getContext('webgl')))}catch(e){return false}},
    reduced:matchMedia('(prefers-reduced-motion: reduce)').matches,
    visible:function(el,fn){if(!('IntersectionObserver' in window)){fn(true);return}new IntersectionObserver(function(es){fn(es[0].isIntersecting)}).observe(el)},
    theme:{get:getMode,set:setMode,isDark:function(){var t=root.getAttribute('data-theme');return t?t==='dark':matchMedia('(prefers-color-scheme: dark)').matches}},
    esc:function(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  };

  /* Active nav link on scroll */
  var links=$$('.topbar nav a[href^="#"]'); if('IntersectionObserver' in window && links.length){
    var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){links.forEach(function(a){a.classList.toggle('active',a.getAttribute('href')==='#'+e.target.id)})}})},{rootMargin:'-45% 0px -50% 0px'});
    links.forEach(function(a){var s=d.getElementById(a.getAttribute('href').slice(1)); if(s) io.observe(s)});
  }
})();
