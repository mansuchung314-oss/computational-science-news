'use strict';
const $ = id => document.getElementById(id);
const topics = {all:'전체', physics:'복잡계 물리', weather:'기상', climate:'기후', chemistry:'화학', fluids:'유체역학', aero:'기계·항공', space:'천문학'};
const kinds = {research:'논문',news:'뉴스',opinion:'사설·논평'};
const shapes = {
  save:'<path d="M5.5 3.7A1.7 1.7 0 0 1 7.2 2h9.6a1.7 1.7 0 0 1 1.7 1.7V22L12 17.5 5.5 22Z"/>',
  bell:'<path d="M18.5 9a6.5 6.5 0 0 0-13 0c0 7-2.5 6-2.5 8.5h18c0-2.5-2.5-1.5-2.5-8.5M10 21q2 2 4 0M12 1v1.5"/>',
  search:'<circle cx="10.5" cy="10.5" r="7.7"/><path d="m16.2 16.2 5.1 5.1"/>',
  close:'<path d="m5 5 14 14M19 5 5 19"/>', external:'<path d="M5 19 19 5M6 5h13v13"/>',
  left:'<path d="m14 5-7 7 7 7"/>',right:'<path d="m10 5 7 7-7 7"/>',down:'<path d="m5 9 7 7 7-7"/>',
  list:'<path d="M3 5h1m4 0h13M3 12h1m4 0h13M3 19h1m4 0h13" stroke-width="2"/>',
  grid:'<path d="M3 3h7v7H3zm11 0h7v7h-7zM3 14h7v7H3zm11 0h7v7h-7z" stroke-width="1.4"/>',
  rss:'<circle cx="5" cy="19" r="1.8" fill="currentColor"/><path d="M3 11a10 10 0 0 1 10 10M3 4a17 17 0 0 1 17 17"/>'
};
const icon = name => `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${shapes[name]}</svg>`;
document.querySelectorAll('[data-icon]').forEach(el => el.innerHTML = icon(el.dataset.icon));
const esc = s => String(s).replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const stamp = d => `<time datetime="${esc(d)}">${esc(d.replaceAll('-', '. '))}</time>`;
function shortDate(raw) {
  const kst = new Date(Date.parse(raw)+9*3600000).toISOString();
  return kst.slice(5,10).replace('-','.')+' '+kst.slice(11,16);
}
function read(key, def) {try {return JSON.parse(localStorage.getItem('csn:'+key)) ?? def;} catch {return def;}}
function write(key, val) {try {localStorage.setItem('csn:'+key,JSON.stringify(val));return true;} catch{return false;}}
const saved = new Map(read('saved',[]).filter(r=>r && /^https:\/\//.test(r.url) && Object.hasOwn(kinds,r.kind) && Object.hasOwn(topics,r.topic)).map(r=>[r.url,r]));
let archive = [], slides = [], page = 0, topic = 'all', onlySaved = false, limit = 9, grid = read('grid',true);
let seen = null, loading = false, timer;
function toast(text) {
  $('toast').textContent = text; $('toast').hidden=false;
  clearTimeout(timer); timer=setTimeout(()=>$('toast').hidden=true,3500);
}
const credits = {
  supernova:['초신성 폭발 상상도','NASA Goddard Space Flight Center · ESA/Hubble/L. Calçada','https://svs.gsfc.nasa.gov/11447/'],
  atlantic:['멕시코만류와 소용돌이','NASA Goddard SVS · ECCO, Greg Shirah / Aeon','https://aeon.co/videos/a-stunning-visualisation-explores-the-intricate-circulatory-system-of-our-oceans'],
  climate:['대서양 표층 해류','NASA Goddard SVS · Perpetual Ocean','https://svs.gsfc.nasa.gov/3827/'],
  weather:['허리케인 이사벨','NASA · International Space Station','https://commons.wikimedia.org/wiki/File:Hurricane_Isabel_from_ISS.jpg'],
  cloud:['허리케인 플로렌스','NASA · International Space Station','https://commons.wikimedia.org/wiki/File:Dramatic_Views_of_Hurricane_Florence_from_the_International_Space_Station_From_9_12_(42828604100).jpg'],
  fluids:['목성 대기의 난류','NASA / JPL-Caltech / SwRI / MSSS / Gerald Eichstädt / Seán Doran','https://science.nasa.gov/photojournal/high-above-jupiters-clouds/'],
  space:['나선 은하 NGC 628','NASA / ESA / CSA / STScI, Janice Lee & the PHANGS team','https://science.nasa.gov/asset/webb/webb-and-hubbles-views-of-spiral-galaxy-ngc-628/'],
  pulsar:['펄서 자기장 시각화','NASA Goddard SVS','https://svs.gsfc.nasa.gov/20136/'],
  earth:['국제우주정거장에서 본 지구','NASA · ISS067-E-245176','https://eol.jsc.nasa.gov/SearchPhotos/photo.pl?frame=245176&mission=ISS067&roll=E'],
  drone:['드론 성능 실험','NASA Ames Research Center','https://rotorcraft.arc.nasa.gov/'],
  aero:['비행기 모형을 이용한 소용돌이 실험','NASA Langley Research Center','https://commons.wikimedia.org/wiki/File:Model_in_Vortex_Facility_-_GPN-2000-001288.jpg'],
  chemistry:['탄소 분자 C₆₀','NASA / JPL-Caltech','https://science.nasa.gov/photojournal/mini-soccer-balls-in-space/'],
  ice:['알래스카 말라스피나 빙하','NASA Earth Observatory / Jesse Allen, USGS Landsat','https://science.nasa.gov/earth/earth-observatory/malaspina-glacier-alaska-86767/']
};
$('creditList').innerHTML=Object.values(credits).map(([title,by,url])=>`<p><a href="${url}" target="_blank" rel="noopener">${title} ↗</a><br>${by}</p>`).join('')+'<p>복잡계 물리 그림은 Lorenz system을 수치 적분해 그렸습니다.</p>';

// Draw a Lorenz attractor from the equations for the complex systems section.
function drawAttractor(canvas){
  const ctx=canvas.getContext('2d');
  ctx.fillStyle='#081d32';ctx.fillRect(0,0,1000,530);
  const g=ctx.createLinearGradient(20,50,930,410);
  g.addColorStop(0,'#2fc8ee');g.addColorStop(.5,'#b0faec');g.addColorStop(1,'#f6a650');
  ctx.strokeStyle=g;ctx.globalAlpha=.24;ctx.lineWidth=.85;
  let x=1,y=1,z=1;
  for(let i=0;i<88000;i++){
    [x,y,z]=[x+.005*10*(y-x),y+.005*(x*(28-z)-y),z+.005*(x*y-8*z/3)];
    if(i<1200)continue;
    if(i%200===0)ctx.beginPath();
    ctx.lineTo(500+(x+y)*10.6,540-z*10.6);
    if(i%200===199)ctx.stroke();
  }
}
function photo(r, index=0) {
  const t=r.original.toLowerCase();
  if(t.includes('supernova'))return 'supernova';
  if(t.includes('cosmology'))return 'space';
  if(r.url.includes('s41586-026-11446-y'))return 'atlantic';
  if(/glacier|ice sheet|sea ice|snow/.test(t))return 'ice';
  if(/drone|uav|quadcopter/.test(t))return 'drone';
  if(/pulsar|neutron star|gravitational.wave/.test(t))return 'pulsar';
  const choices = {space:['space','earth'],aero:['aero','drone'],physics:['lorenz'],chemistry:['chemistry'],climate:['climate','earth','ice'],weather:['weather','cloud','earth'],fluids:['fluids','atlantic','climate']};
  const pool=choices[r.topic];
  return pool[index%pool.length];
}
function img(r,variant,hero=false) {
  const key=photo(r,variant);
  return key==='lorenz' ? '<canvas width="1000" height="530" role="img" aria-label="Lorenz attractor"></canvas>' :
    `<img ${hero?'fetchpriority="high"':'loading="lazy"'} src="${key}.jpg" alt="${credits[key][0]} (분야 참고 이미지)">`;
}
function link(r){return `href="${esc(r.url)}" rel="noopener noreferrer" target="_blank" title="${esc(r.original)}"`;}
function bookmark(r){
  const yes=saved.has(r.url);
  return `<button class="book" data-url="${esc(r.url)}" aria-pressed="${yes}" aria-label="${yes?'저장 취소':'글 저장'} · ${esc(r.title)}">${icon('save')}</button>`;
}
function showLead(){
  const r=slides[page];
  if(!r){$('feature').hidden=true;return;}
  $('lead').innerHTML=`<a class="visual" ${link(r)} aria-label="${esc(r.title)} 원문 읽기">${img(r,0,true)}</a>
    <div class="leadText">
    <div class="leadLabel">주요 소식<span>${topics[r.topic]}</span></div>${bookmark(r)}
    <h2 lang="${r.curated?'ko':'en'}"><a ${link(r)}>${esc(r.title)}</a></h2>
    <p>${esc(r.summary || r.method+' · '+kinds[r.kind])}</p>
    <div class="meta"><span>${esc(r.source)}</span>${stamp(r.date)}</div>
    <a ${link(r)}>원문 읽기 ${icon('external')}</a></div>`;
  $('page').innerHTML=`0${page+1} <span>/ 0${slides.length}</span>`;
  $('page').parentElement.hidden=slides.length<2;
  $('lead').querySelectorAll('canvas').forEach(drawAttractor);
}
$('prev').onclick=()=>{page=(page+slides.length-1)%slides.length;showLead();};
$('next').onclick=()=>{page=(page+1)%slides.length;showLead();};
function card(r,n) {
  return `<article class="card">${grid?`<a class="visual" ${link(r)} aria-label="${esc(r.title)} 원문 읽기">${img(r,n)}</a>`:''}
    <div class="meta"><strong>${topics[r.topic]}</strong><span class="publisher">${esc(r.source)}</span>${stamp(r.date)}</div>
    <h2 lang="${r.curated?'ko':'en'}"><a ${link(r)}>${esc(r.title)}&nbsp;${icon('external')}</a></h2>
    ${r.summary?`<p>${esc(r.summary)}</p>`:''}
    <small><b>${kinds[r.kind]}</b>${esc(r.method)}</small>${bookmark(r)}</article>`;
}
function setSavedCount(){
  $('savedCount').textContent=saved.size||'';
  $('saved').setAttribute('aria-pressed',String(onlySaved));
}
function refresh(reset=true) {
  if(reset)limit=9;
  const q=$('q').value.trim().toLowerCase(), source=$('source').value, kind=$('kind').value, major=$('major').checked;
  const filtered=q||source||kind||major||topic!=='all'||onlySaved;
  $('feature').hidden=Boolean(filtered)||!slides.length;
  setSavedCount();
  const rows=(onlySaved?[...saved.values()]:archive).filter(r=>
    (topic==='all'||topic===r.topic)&&(!kind||r.kind===kind)&&(!source||r.source===source)&&(!major||r.featured)
    && (!q||q.split(/\s+/).every(token=>[topics[r.topic],r.original,r.title,r.source,r.summary,r.method,kinds[r.kind]].join(' ').toLowerCase().includes(token))));
  rows.sort((a,b)=>b.date.localeCompare(a.date));
  const title=onlySaved?'저장한 글':q?'검색 결과':topic!=='all'?topics[topic]+' 소식':major?'주요 소식':'최신 소식';
  $('sectionTitle').innerHTML=`${title}<b>${rows.length}</b>`;
  $('matches').hidden=!filtered;
  $('matches').innerHTML=`<span>${[onlySaved?'이 브라우저에 저장한 글':'',topic!=='all'?topics[topic]:'',q?'“'+esc(q)+'”':'',major?'주요 소식':'',esc(source),kinds[kind]].filter(Boolean).join(' · ')}</span><button data-clear>전체 보기</button>`;
  $('grid').setAttribute('aria-pressed',String(grid));
  $('list').setAttribute('aria-pressed',String(!grid));
  $('stories').classList.toggle('rows',!grid);
  const counts={};
  $('stories').innerHTML=rows.length?rows.slice(0,limit).map(r=>{
    const n=counts[r.topic]||0;counts[r.topic]=n+1;return card(r,n);
  }).join(''):`<div class="empty">${onlySaved&&!saved.size?'기사의 북마크 아이콘을 눌러 다시 읽을 글을 저장하세요.':'조건에 맞는 글이 없습니다.'}<button data-clear>전체 소식 보기</button></div>`;
  $('stories').querySelectorAll('canvas').forEach(drawAttractor);
  $('stories').setAttribute('aria-busy','false');
  $('more').hidden=rows.length<=limit;
  [...$('nav').children].forEach(el=>el.setAttribute('aria-pressed',String(topic===el.dataset.topic && !onlySaved)));
}
function sourceOptions(){
  const previous=$('source').value;
  const sources=new Set([...archive,...saved.values()].map(r=>r.source));
  $('source').replaceChildren(new Option('모든 매체',''),...[...sources].sort().map(name=>new Option(name,name)));
  if(sources.has(previous))$('source').value=previous;
}
$('nav').innerHTML=Object.entries(topics).map(([k,v])=>`<button data-topic="${k}">${v}</button>`).join('');
function searchBox(on){
  $('searchBox').hidden=!on;$('find').setAttribute('aria-expanded',String(on));
  if(on)$('q').focus();else $('q').value='';
}
function reset(to='all',collection=false){
  topic=to;onlySaved=collection;searchBox(false);$('major').checked=false;
  $('source').value='';$('kind').value='';page=0;showLead();refresh();
}
$('nav').onclick=e=>{
  const b=e.target.closest('[data-topic]');if(!b)return;
  reset(b.dataset.topic); b.scrollIntoView({block:'nearest',inline:'nearest'});
};
$('saved').onclick=()=>reset('all',!onlySaved);
$('find').onclick=()=>{searchBox($('searchBox').hidden);refresh();};
$('closeSearch').onclick=()=>{searchBox(false);refresh();$('find').focus();};
$('q').oninput=()=>refresh();
$('q').onkeydown=e=>{if(e.key==='Escape'){$('closeSearch').click();e.preventDefault();}};
['major','source','kind'].forEach(id=>$(id).onchange=()=>refresh());
['list','grid'].forEach(id=>$(id).onclick=()=>{grid=id==='grid';write('grid',grid);refresh(false);});
$('more').onclick=()=>{limit+=9;refresh(false);};
document.addEventListener('click',e=>{
  const b=e.target.closest('button');
  if(!b)return;
  if(b.dataset.url){
    const url=b.dataset.url,was=saved.has(url);
    const item=archive.find(r=>r.url===url)||saved.get(url);
    if(!item)return;
    if(was)saved.delete(url);else saved.set(url,item);
    const ok=write('saved',[...saved.values()]);
    toast(!ok?'저장 공간을 사용할 수 없어 이 탭에서만 변경됩니다.':was?'저장을 취소했습니다.':'이 브라우저에 글을 저장했습니다.');
    setSavedCount();
    if(onlySaved){refresh(false);}
    document.querySelectorAll('.book').forEach(el=>{
      if(el.dataset.url===url){
        el.setAttribute('aria-pressed',String(!was));
        el.setAttribute('aria-label',(was?'글 저장':'저장 취소')+' · '+item.title);
      }
    });
  }
  if(b.hasAttribute('data-clear')){reset();window.scrollTo({top:0});}
  if(b.dataset.open)$(b.dataset.open).showModal();
  if(b.classList.contains('close'))b.closest('dialog').close();
  if(b.dataset.copy)copyFeed(b);
});
document.querySelectorAll('dialog').forEach(d=>d.addEventListener('click',e=>{
  if(e.target===d && (e.clientX<d.getBoundingClientRect().left || e.clientX>d.getBoundingClientRect().right || e.clientY<d.getBoundingClientRect().top || e.clientY>d.getBoundingClientRect().bottom))d.close();
}));
async function copyFeed(b){
  const address=new URL(b.dataset.copy,location.href).href;
  try{await navigator.clipboard.writeText(address);b.textContent='복사 완료';setTimeout(()=>b.textContent='주소 복사',1800);}
  catch{window.prompt('이 주소를 복사하세요.',address);}
}
function notificationState(){
  const supported='Notification' in window && window.isSecureContext;
  $('notify').disabled=!supported;
  const enabled=supported && Notification.permission==='granted' && read('notify',false);
  $('notify').textContent=enabled?'주요 소식 알림 끄기':'주요 소식 알림 켜기';
  $('permission').textContent=!supported?'이 브라우저에서는 RSS를 이용해 주세요.':Notification.permission==='denied'?'브라우저의 사이트 설정에서 알림을 허용해야 합니다.':enabled?'알림이 켜져 있습니다.':'';
  return enabled;
}
$('notify').onclick=async()=>{
  try{
    const turnOn=!notificationState();
    if(!turnOn || await Notification.requestPermission()==='granted')write('notify',turnOn);
    notificationState();
  }catch{$('permission').textContent='이 브라우저에서는 RSS 구독을 이용해 주세요.';}
};
notificationState();
function announce(items){
  const added=seen?items.filter(x=>x.featured&&!seen.has(x.url)):[];
  seen=new Set(items.map(x=>x.url));
  if(!added.length)return;
  const msg=`새 주요 소식 ${added.length}건`;
  toast(msg);
  if(notificationState()){
    try{
      const n=new Notification(msg,{body:added[0].title,icon:'mark.svg',tag:'science-news'});
      n.onclick=()=>{window.focus();reset();$('major').checked=true;refresh();window.scrollTo(0,0);n.close();};
    }catch{$('permission').textContent='이 기기에서는 RSS로 구독해 주세요.';}
  }
}
function health(data){
  const last=data.checked, sources=data.sources||[], count=sources.filter(s=>s.ok).length;
  const stale=!last||Date.now()-Date.parse(last)>7200000||!count;
  $('status').classList.toggle('stale',stale);
  $('status').textContent=last?shortDate(last)+' KST 확인':'선별 기사 · 수집 현황';
  $('lastCheck').textContent=(last?shortDate(last)+' KST 기준, '+sources.length+'개 출처 중 '+count+'개에 연결했습니다. ':'선별 기사를 표시하고 있습니다. ')+
    '15분 간격으로 확인을 시도합니다. 숫자는 이번 수집에서 조건에 맞은 글 수입니다. 연결에 실패하면 이전에 확인한 글을 유지합니다.';
  $('health').innerHTML=sources.map(s=>`<div class="healthrow">${esc(s.name)}<small class="${s.ok?'':'fail'}">${s.ok?s.count+'건':'연결 실패'}</small></div>`).join('');
  $('criteria').textContent='주요 소식은 직접 고른 글과 Nature, Science, APS Physics, Physical Review Letters 편집진 추천 목록에서 조건에 맞는 글을 포함합니다. 그 외 뉴스·논평은 제목에 분야와 계산 방법이 모두 드러나는 글을 우선합니다. 학계의 실제 반응을 측정한 순위는 아닙니다.';
}
async function update() {
  if(loading)return;loading=true;
  try {
    const res=await fetch('board.json',{cache:'no-store'});
    if(!res.ok)throw Error('board unavailable');
    const data=await res.json(); health(data);
    if(!data.items?.length)throw Error('No data');
    const items=data.items.filter(r=>/^https:\/\//.test(r.url)&&Object.hasOwn(topics,r.topic)&&Object.hasOwn(kinds,r.kind));
    if(JSON.stringify(archive)===JSON.stringify(items))return;
    const selected=slides[page]?.url;
    archive=items;
    const manual=archive.filter(r=>r.featured&&r.curated);
    const recent=archive.filter(r=>r.featured&&!r.curated).sort((a,b)=>b.date.localeCompare(a.date));
    const lastEditorial=manual.reduce((d,r)=>r.date>d?r.date:d,'');
    const breaking=recent.filter(r=>r.date>lastEditorial);
    const leadPool=breaking.length?[...breaking.slice(0,3),...manual,...recent]:[...manual,...recent];
    slides=[...new Set(leadPool)].slice(0,4);
    page=Math.max(0,slides.findIndex(x=>x.url===selected));
    showLead();sourceOptions();refresh(false);announce(items);
  }catch{
    if(!archive.length){
      $('stories').innerHTML='<div class="empty">기사를 불러오지 못했습니다.<button id="retry">다시 불러오기</button></div>';
      $('retry').onclick=update;
    }else{$('status').classList.add('stale');}
  }finally{loading=false;}
}
update();
setInterval(update,180000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)update();});
