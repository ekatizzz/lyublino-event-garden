'use strict';

const icons = {
  chart:'M3 3v18h18 M7 16v-4 M12 16V8 M17 16V5',
  grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  map:'M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z M9 3v15 M15 6v15',
  clipboard:'M9 4V2h6v2h3v18H6V4z M9 4h6 M9 10h6 M9 15h6',
  checklist:'M9 6h12 M9 12h12 M9 18h12 M2 6l2 2 3-4 M2 12l2 2 3-4 M2 18l2 2 3-4',
  info:'M12 11v6 M12 7v1 M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0',
  plus:'M12 5v14 M5 12h14', flag:'M5 22V3h14l-2 5 2 5H5',
  stage:'M3 5h18v13H3z M3 18l-2 3h22l-2-3 M7 6v7l-4 3 M17 6v7l4 3',
  play:'M3 20l6-15 6 15 M5 16h8 M9 5h10v15 M16 9v7h5',
  path:'M4 20l4-4-1-5 5-4 5 1 3-4 M12 21l5-4-1-5 5-2',
  history:'M3 8l9-5 9 5H3z M3 21h18 M5 18h14 M7 9v9 M12 9v9 M17 9v9',
  node:'M9 9h6v6H9z M12 2v7 M12 15v7 M2 12h7 M15 12h7',
  greenhouse:'M3 21V9l9-6 9 6v12H3z M3 9h18 M8 10v11 M16 10v11 M3 15h18',
  water:'M12 2c3 5 7 9 7 13a7 7 0 1 1-14 0c0-4 4-8 7-13Z'
};
const icon = (name,size=18) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
document.querySelectorAll('[data-icon]').forEach(n => { n.innerHTML=icon(n.dataset.icon); });

const objects = [
  {id:'event',name:'Событийная площадка',short:'Амфитеатр',group:'Площадки',pin:[17.58,60.74],color:'#a34b46',icon:'stage',photo:'events.jpg',series:[93,91,92,89,87,86],metric:'Состояние площадки'},
  {id:'play',name:'Детская и спортивная зона',short:'Игры и спорт',group:'Площадки',pin:[66.02,63.28],color:'#755299',icon:'play',photo:'playground.webp',extras:[['sport.webp','Проектный вид спортивной площадки']],series:[92,91,90,90,87,88],metric:'Состояние оборудования'},
  {id:'waterfront',name:'Набережная и прогулочные тропы',short:'Набережная',group:'Маршруты',pin:[71.42,43.07],color:'#287877',icon:'path',photo:'waterfront.webp',extras:[['trail.webp','Панорама прогулочной тропы']],series:[92,90,86,88,84,82],metric:'Состояние покрытия'},
  {id:'historic',name:'Исторические павильоны',short:'Павильоны',group:'Наследие',pin:[44.66,53.13],color:'#a06434',icon:'history',photo:'historic.webp',caption:'Дворец Дурасова · панорама музейного ядра',series:[92,93,92,92,91,93],metric:'Состояние внешних элементов'},
  {id:'node',name:'Центральный узел',short:'Центральный узел',group:'Маршруты',pin:[32.49,64.16],color:'#466399',icon:'node',photo:'node.webp',extras:[['entry.webp','Панорама входа в парк']],series:[95,94,92,93,91,90],metric:'Состояние покрытия и навигации'},
  {id:'greenhouse',name:'Оранжерея',short:'Оранжерея',group:'Наследие',pin:[59.44,48.05],color:'#41764a',icon:'greenhouse',photo:'greenhouse.webp',series:[92,89,86,83,86,84],metric:'Состояние фасада и остекления'},
  {id:'drainage',name:'Дождевой сад',short:'Дождевой сад',group:'Водоотведение',color:'#447581',icon:'water',photo:'rain-garden.webp',caption:'Проектная визуализация дождевого сада',extras:[['sponge.webp','Конструктивные разрезы системы'],['drainage.webp','Схема поверхностного стока']],series:[87,84,86,83,80,85],metric:'Состояние водоотвода'}
];
const byId=Object.fromEntries(objects.map(o=>[o.id,o]));
const labels={overview:'Обзор',objects:'Объекты',analysis:'Аналитика',inspections:'Осмотры',tasks:'Задачи'};
const dueStates=['К выполнению','В работе','Выполнено'];
const findings=['Исправно','Требует внимания','Неисправно'];
const demoDates=['2026-10-19','2026-10-26','2026-11-02','2026-11-09','2026-11-16','2026-11-23'];
const demoSnapshots=objects.flatMap(o=>o.series.map((score,i)=>({
  id:o.id+'-'+i,object:o.id,date:demoDates[i],score,finding:score<85?'Требует внимания':'Исправно',
  note:i===5&&o.id==='greenhouse'?'Проверить уплотнение нижней секции остекления.':'Плановая оценка в демонстрационном журнале.'
})));
const initial={
  selected:'greenhouse',
  inspections:demoSnapshots,
  tasks:[
    {id:'D-01',object:'greenhouse',title:'Проверить уплотнение остекления',due:'2026-12-09',priority:'Высокий',status:'К выполнению'},
    {id:'D-02',object:'waterfront',title:'Локально восстановить покрытие',due:'2026-12-11',priority:'Средний',status:'В работе'},
    {id:'D-03',object:'drainage',title:'Очистить входной лоток от листвы',due:'2026-12-10',priority:'Средний',status:'К выполнению'},
    {id:'D-04',object:'play',title:'Проверить крепления игровых элементов',due:'2026-11-24',priority:'Низкий',status:'Выполнено'}
  ]
};

const key='lyublino-operations-v1';
let state=structuredClone(initial);
try {
  const saved=JSON.parse(localStorage.getItem(key) || 'null');
  if (saved && byId[saved.selected] && Array.isArray(saved.inspections) && Array.isArray(saved.tasks)) state=saved;
} catch {}
let filter={inspections:'all',tasks:'all',taskObject:'all',objects:'all',analysis:'gis'};
const main=document.querySelector('#main');
const dialog=document.querySelector('#dialog');
const form=document.querySelector('#form');
let modal=null,toastTimer;

function save(){
  try {localStorage.setItem(key,JSON.stringify(state));return true;} catch {return false;}
}
const esc = value => String(value??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const dateLabel = d => d ? new Intl.DateTimeFormat('ru-RU',{day:'2-digit',month:'2-digit',year:'numeric',timeZone:'UTC'}).format(new Date(d+'T00:00:00Z')) : 'Без срока';
const today = () => new Date().toLocaleDateString('sv-SE',{timeZone:'Europe/Moscow'});
const route = () => location.hash==='#flows' ? 'analysis' : Object.hasOwn(labels,location.hash.slice(1)) ? location.hash.slice(1) : 'overview';
const earlier=(a,b)=>a.date.localeCompare(b.date);
const inspectionsFor=id=>state.inspections.filter(d=>d.object===id).sort(earlier);
const latest = id => inspectionsFor(id).at(-1);
const status = id => latest(id)?.finding || 'Нет осмотра';
const badge = value => `<span class="badge ${value==='Требует внимания'||value==='В работе'?'warn':value==='Неисправно'?'bad':value==='Нет осмотра'||value==='К выполнению'?'neutral':''}">${esc(value)}</span>`;
const option = (v,display,chosen) => `<option value="${esc(v)}"${v===chosen?' selected':''}>${esc(display)}</option>`;
const objOpts=(selected,all=false)=> (all?option('all','Все объекты',selected):'')+objects.map(o=>option(o.id,o.name,selected)).join('');
const button=(txt,act,variant='secondary',id='')=>`<button type="button" class="button ${variant}" data-action="${act}"${id?' data-id="'+esc(id)+'"':''}>${act==='inspect'||act==='task'?icon('plus',15):''}${txt}</button>`;
const empty=text=>`<div class="empty">${text}</div>`;
const table=(heads,rows)=>`<div class="tablewrap"><table class="table"><thead><tr>${heads.map(x=>`<th scope="col">${x}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`;

function lineChart(data) {
  if(!data.length) return empty('График появится после осмотра.');
  const d=data.slice(-8), x0=34, w=323, y=val=>102-(val/100)*88;
  const x=i=>d.length===1?x0+w/2:x0+i*w/(d.length-1);
  const grid=[0,25,50,75,100].map(v=>`<line class="grid" x1="33" y1="${y(v)}" x2="358" y2="${y(v)}"/><text x="1" y="${y(v)+4}">${v}</text>`).join('');
  const points=d.map((r,i)=>`<circle class="point" cx="${x(i)}" cy="${y(r.score)}" r="3.6"><title>${dateLabel(r.date)} — ${r.score} из 100</title></circle>`).join('');
  const dates=d.map((r,i)=>((i===0||i===d.length-1||i%2===0)&&`<text x="${x(i)}" y="120" text-anchor="middle">${esc(r.date.slice(8)+'.'+r.date.slice(5,7))}</text>`||'')).join('');
  return `<svg class="chart" viewBox="0 0 376 126" role="img" aria-label="Последние оценки: ${d.map(r=>r.score).join(', ')}">${grid}<polyline class="data" points="${d.map((r,i)=>x(i)+','+y(r.score)).join(' ')}"/>${points}${dates}</svg>`;
}
function barChart(items,label) {
  const max=Math.max(1,...items.map(x=>x[1]));
  return `<svg class="chart" viewBox="0 0 440 ${items.length*32+4}" role="img" aria-label="${esc(label)}: ${esc(items.map(([x,v])=>x+' '+v).join(', '))}">${items.map(([t,v],i)=>`<text x="0" y="${i*32+17}">${esc(t)}</text><rect x="134" y="${i*32+5}" width="257" height="15" rx="4" fill="#eef2ed"/><rect class="bar ${i%2?'alt':''}" x="134" y="${i*32+5}" width="${v/max*257}" height="15" rx="4"/><text x="402" y="${i*32+17}">${v}</text>`).join('')}</svg>`;
}
function overview(){
  const o=byId[state.selected], list=inspectionsFor(o.id), last=list.at(-1);
  const opened=state.tasks.filter(x=>x.status!=='Выполнено').length;
  const needy=objects.filter(x=>['Требует внимания','Неисправно'].includes(status(x.id))).length;
  const stats=[['map','Объекты',objects.length,'В реестре парка'],['flag','Требуют внимания',needy,'По последнему осмотру'],['checklist','Открытые задачи',opened,'К выполнению и в работе'],['clipboard','Записи осмотров',state.inspections.length,'В журнале эксплуатации']];
  return `<div class="page-head"><div><h1>Парк после открытия</h1><p>Карта объектов, состояние и задачи управляющего</p></div>${button('Новый осмотр','inspect','primary',o.id)}</div>
  <div class="stats">${stats.map(([ico,label,n,desc])=>`<div class="stat"><div class="label">${icon(ico,17)}${label}</div><strong>${n}</strong><small>${desc}</small></div>`).join('')}</div>
  <div class="main-grid"><section class="card"><div class="card-head"><div><h2>Карта парка</h2><p>Генплан проекта · нажмите на объект</p></div><select class="select" aria-label="Выбрать объект" data-select="map">${objOpts(o.id)}</select></div>
  <div class="map"><img src="assets/plan.png" width="1536" height="1024" alt="Генплан Люблинского событийного сада с расположением объектов">${objects.filter(x=>x.pin).map(x=>`<button type="button" class="pin" data-action="pick" data-id="${x.id}" aria-label="${x.name}" title="${x.name}" aria-pressed="${o.id===x.id}" style="left:${x.pin[0]}%;top:${x.pin[1]}%;--pin:${x.color}">${icon(x.icon)}</button>`).join('')}</div><div class="map-footer">${objects.map(x=>`<button type="button" class="chip" data-action="pick" data-id="${x.id}" aria-pressed="${o.id===x.id}" style="--pin:${x.color}"><span class="dot"></span>${x.short}</button>`).join('')}</div></section>
  <section class="card detail" aria-label="Карточка выбранного объекта">${o.photo?`<a class="detail-image-link" href="assets/${o.photo}" target="_blank" rel="noopener" aria-label="Открыть изображение: ${o.name}"><img class="detail-media" src="assets/${o.photo}" alt="${o.caption||'Концептуальная визуализация зоны'}"></a>`:''}<div class="detail-title">${o.photo?`<p>${o.caption||'Концептуальный вид'}</p>`:''}${badge(status(o.id))}<h2>${o.name}</h2><div class="detail-metric"><strong>${last?last.score+' / 100':'—'}</strong><span>${o.metric}</span></div></div>${o.extras?miniatures(o.extras):''}<div class="chartbox">${lineChart(list)}<p class="chart-caption">Последние оценки по журналу${last?' · '+dateLabel(last.date):''}</p></div><div class="detail-actions">${button('Записать осмотр','inspect','primary',o.id)}${button('Создать задачу','task','secondary',o.id)}</div></section></div>
  <div class="chartgrid"><figure class="card"><h3>Состояние объектов</h3>${barChart(findings.map(key=>[key,objects.filter(x=>status(x.id)===key).length]),'Число объектов по состоянию')}<figcaption class="caption">Число объектов по последнему осмотру</figcaption></figure><figure class="card"><h3>Статусы задач</h3>${barChart(dueStates.map(key=>[key,state.tasks.filter(x=>x.status===key).length]),'Число задач по статусу')}<figcaption class="caption">Пересчитываются при изменении журнала задач</figcaption></figure></div>`;
}
function objectPage() {
  const list=filter.objects==='all'?objects:objects.filter(o=>o.group===filter.objects);
  const groups=[...new Set(objects.map(o=>o.group))];
  return `<div class="page-head"><div><h1>Объекты парка</h1><p>Оборудование, маршруты и объекты для регулярных осмотров</p></div></div><section class="card"><div class="toolbar"><label for="group">Группа</label><select class="select" id="group" data-select="objects">${option('all','Все группы',filter.objects)}${groups.map(g=>option(g,g,filter.objects)).join('')}</select></div>${table(['Объект','Последний осмотр','Оценка','Состояние',''],list.map(o=>{const r=latest(o.id);return `<tr><td class="object-cell"><div class="object-with-photo"><img loading="lazy" src="assets/${o.photo}" alt=""><span>${o.name}<small>${o.group}</small></span></div></td><td>${r?dateLabel(r.date):'—'}</td><td>${r?r.score+' / 100':'—'}</td><td>${badge(status(o.id))}</td><td>${button('На карте','show','secondary',o.id)}</td></tr>`;}))}</section>`;
}
function inspectionPage(){
  const list=state.inspections.filter(x=>filter.inspections==='all'||x.object===filter.inspections).sort(earlier).reverse();
  return `<div class="page-head"><div><h1>Журнал осмотров</h1><p>Оценки состояния и замечания по объектам</p></div>${button('Новый осмотр','inspect','primary',filter.inspections==='all'?state.selected:filter.inspections)}</div><section class="card"><div class="toolbar"><label for="inspect-filter">Объект</label><select class="select" id="inspect-filter" data-select="inspections">${objOpts(filter.inspections,true)}</select></div>${list.length?table(['Дата','Объект','Оценка','Состояние','Замечание',''],list.map(x=>`<tr><td>${dateLabel(x.date)}</td><td>${esc(byId[x.object]?.name)}</td><td>${esc(x.score)} / 100</td><td>${badge(x.finding)}</td><td class="inspect-note">${esc(x.note)}</td><td>${button('Создать задачу','from-inspection','secondary',x.id)}</td></tr>`)):empty('Для выбранного объекта осмотров пока нет.')}</section>`;
}
function tasksPage(){
  const list=state.tasks.filter(x=>(filter.tasks==='all'||x.status===filter.tasks)&&(filter.taskObject==='all'||x.object===filter.taskObject)).slice().sort((a,b)=>Number(a.status==='Выполнено')-Number(b.status==='Выполнено')||(a.due||'9999').localeCompare(b.due||'9999'));
  return `<div class="page-head"><div><h1>Трекер задач</h1><p>Выдача работ, сроки и статусы устранения замечаний</p></div>${button('Новая задача','task','primary',filter.taskObject==='all'?state.selected:filter.taskObject)}</div><section class="card"><div class="toolbar"><label for="task-object">Объект</label><select class="select" id="task-object" data-select="taskObject">${objOpts(filter.taskObject,true)}</select><label for="task-status">Статус</label><select class="select" id="task-status" data-select="tasks">${option('all','Все статусы',filter.tasks)}${dueStates.map(x=>option(x,x,filter.tasks)).join('')}</select></div>${list.length?table(['Задача','Срок','Приоритет','Статус'],list.map(x=>`<tr><td class="object-cell inspect-note">${esc(x.title)}<small>${esc(byId[x.object]?.name)}</small></td><td>${dateLabel(x.due)}</td><td class="${x.priority==='Высокий'?'rank':''}">${esc(x.priority)}</td><td><select class="select" data-status="${esc(x.id)}" aria-label="Статус задачи: ${esc(x.title)}">${dueStates.map(v=>option(v,v,x.status)).join('')}</select></td></tr>`)):empty('Задач с такими фильтрами нет.')}</section>`;
}
function render(){
  const page=route();
  if(location.hash==='#flows')filter.analysis='flow';
  document.querySelector('#crumb').textContent=labels[page];
  document.querySelectorAll('[data-nav]').forEach(a=>a.dataset.nav===page?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
  main.innerHTML=({overview,objects:objectPage,analysis:analysisPage,inspections:inspectionPage,tasks:tasksPage})[page]();
}
function choose(id){
  if (!byId[id]) return;
  state.selected=id;
  save();
  if (route()==='overview') render(); else location.hash='overview';
}
function tell(text){
  const n=document.querySelector('#toast');n.textContent=text;n.hidden=false;
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>{n.hidden=true;},2800);
}
function openModal(type,id,note=''){
  const ob=byId[id]??byId[state.selected];
  modal={type};
  document.querySelector('#modal-title').textContent=type==='inspect'?'Новый осмотр':'Новая задача';
  document.querySelector('#modal-context').textContent=type==='inspect'?'Оценка от 0 до 100 обновит график объекта.':'Задача появится в трекере сразу после сохранения.';
  document.querySelector('#submit').textContent=type==='inspect'?'Сохранить осмотр':'Создать задачу';
  const base=`<label>Объект<select name="object" required>${objOpts(ob.id)}</select></label>`;
  document.querySelector('#fields').innerHTML=base+(type==='inspect'?
  `<label>Дата осмотра<input name="date" type="date" value="${today()}" max="${today()}" required></label><label>Оценка состояния, 0–100<input name="score" type="number" min="0" max="100" step="1" value="${latest(ob.id)?.score??80}" required></label><label>Состояние<select name="finding">${findings.map(v=>option(v,v,status(ob.id))).join('')}</select></label><label>Замечание<textarea name="note" maxlength="400" required placeholder="Что выявлено при осмотре?"></textarea></label>`:
  `<label>Название задачи<input name="title" maxlength="120" value="${esc(note.slice(0,120))}" required></label><label>Срок<input name="due" type="date"></label><label>Приоритет<select name="priority">${['Низкий','Средний','Высокий'].map(v=>option(v,v,'Средний')).join('')}</select></label>`);
  dialog.showModal();
}
main.addEventListener('click',e=>{
  const picked=e.target.closest('[data-flow-node]');
  if(picked){e.preventDefault();flowSelection.node=picked.dataset.flowNode;render();main.querySelector(`.flow-node-button[data-flow-node="${flowSelection.node}"]`)?.focus({preventScroll:true});return;}
  const node=e.target.closest('button[data-action]');
  if(!node) return;
  const {action,id}=node.dataset;
  if(action==='pick'||action==='show'){
    choose(id);
    if(action==='pick') main.querySelector(`.pin[data-id="${id}"]`)?.focus({preventScroll:true});
  }
  if(action==='analysis'){if(location.hash==='#flows')history.replaceState(null,'','#analysis');filter.analysis=id;render();main.querySelector(`[data-action="analysis"][data-id="${id}"]`)?.focus();return;}
  if(action==='inspect'||action==='task') openModal(action,id);
  if(action==='from-inspection'){
    const record=state.inspections.find(r=>r.id===id);
    if(record) openModal('task',record.object,record.note);
  }
});
main.addEventListener('change',e=>{
  const t=e.target, field=t.dataset.select;
  if(t.dataset.flowSelect){
    const field=t.dataset.flowSelect;
    flowSelection[field]=t.value;
    if(field==='mode')flowSelection.time=t.value==='event'?'event':'day';
    render();main.querySelector(`[data-flow-select="${field}"]`)?.focus({preventScroll:true});
    return;
  }
  if (field==='map') {choose(t.value);main.querySelector('[data-select="map"]')?.focus();return;}
  if (field && Object.hasOwn(filter,field)) {filter[field]=t.value;render();main.querySelector(`[data-select="${field}"]`)?.focus();return;}
  if (t.dataset.status && dueStates.includes(t.value)){
    const task=state.tasks.find(x=>x.id===t.dataset.status);
    if(task){task.status=t.value;const saved=save();render();[...main.querySelectorAll('[data-status]')].find(el=>el.dataset.status===task.id)?.focus();tell(saved?'Статус обновлён':'Статус обновлён на время сеанса');}
  }
});
form.addEventListener('submit',e=>{
  e.preventDefault();
  if(!modal||!form.reportValidity()) return;
  const f=Object.fromEntries(new FormData(form));
  if(!byId[f.object]) return;
  const input=form.elements.namedItem(modal.type==='inspect'?'note':'title');
  if(!input.value.trim()){input.setCustomValidity('Введите текст');input.reportValidity();return;}
  const id=typeof crypto.randomUUID==='function'?crypto.randomUUID():Date.now()+'-'+Math.random().toString(36).slice(2);
  if(modal.type==='inspect'){
    state.inspections.push({id,object:f.object,date:f.date,score:Number(f.score),finding:f.finding,note:f.note.trim()});
    state.selected=f.object;
    if(route()==='inspections') filter.inspections=f.object;
  } else {
    state.tasks.push({id,object:f.object,title:f.title.trim(),due:f.due,priority:f.priority,status:'К выполнению'});
    if(route()==='tasks'){filter.taskObject=f.object;filter.tasks='all';}
  }
  const msg=modal.type==='inspect'?'Осмотр сохранён':'Задача создана';
  const saved=save();
  dialog.close();
  render();
  main.focus({preventScroll:true});
  tell(saved?msg:msg+' на время сеанса');
});
form.addEventListener('input',e=>e.target.setCustomValidity?.(''));
document.querySelector('#close').onclick=()=>dialog.close();
document.querySelector('#cancel').onclick=()=>dialog.close();
function miniatures(items){
  return `<div class="detail-minis">${items.map(([src,alt])=>`<a href="assets/${src}" target="_blank" rel="noopener"><img src="assets/${src}" loading="lazy" alt=""><span>${alt}</span></a>`).join('')}</div>`;
}
function figure(title,content,source){
  return `<figure class="card analysis-figure"><h3>${title}</h3>${content}<figcaption class="caption">${source}</figcaption></figure>`;
}
function reportTable(data){
  return table(data[0].map(esc),data.slice(1).map(r=>'<tr>'+r.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>'));
}
function mapTile(src,title,description){
  return `<a class="analysis-map card" href="assets/${src}.webp" target="_blank" rel="noopener" aria-label="Открыть карту: ${title}"><img src="assets/${src}.webp" alt="${title}" loading="lazy"><div><h3>${title}</h3><p>${description}</p></div></a>`;
}
function decimal(s){return Number(String(s).replace(/[\s%]/g,'').replace(',','.'))}
function groupChart(labels,sets,max,unit=''){
  const first='#306a53',second='#a9732d',left=169,right=231,row=38,top=10;
  const format=n=>new Intl.NumberFormat('ru-RU',{maximumFractionDigits:2}).format(n);
  const grid=labels.map((l,i)=>{
    const y=top+i*row;
    const rects=sets.map(([series,values],j)=>{
      const v=values[i], yy=y+j*13,w=Math.max(0,v/max*right);
      return `<rect x="${left}" y="${yy}" width="${w}" height="9" rx="3" fill="${j?second:first}"><title>${esc(series)}: ${format(v)}${unit}</title></rect><text x="${left+w+5}" y="${yy+8}">${format(v)}${unit}</text>`;
    }).join('');
    return `<text x="0" y="${y+12}">${esc(l)}</text>${rects}`;
  }).join('');
  return `<div class="series-legend">${sets.map(([title],i)=>`<span><i style="background:${i?second:first}"></i>${esc(title)}</span>`).join('')}</div><svg class="chart report-chart" viewBox="0 0 461 ${top+row*labels.length}" role="img" aria-label="${esc(sets.map(([t,v])=>t+': '+v.join(', ')).join('. '))}">${grid}</svg>`;
}
function gisPanel(){
  const data=reportAnalysis;
  const z=data.zones.slice(1,-1);
  const p=data.potentials;
  return `<div class="chartgrid">
  ${figure('Функциональные категории',groupChart(z.map(x=>x[0].replace('Потенциальная событийная зона','Событийная зона').replace('Застройка / жёсткое ограничение','Застройка и ограничения')),[['Доля территории',z.map(x=>decimal(x[2]))]],30,'%'),'Отчёт, § 4.9. Расчётные категории зонирования территории.')}
  ${figure('Событийный потенциал и тихий отдых',groupChart(p[0].slice(1).map(x=>x[0]),[['Событийный потенциал',p[0].slice(1).map(x=>decimal(x[1]))],['Тихий отдых',p[1].slice(1).map(x=>decimal(x[1]))]],70,'%'),'Отчёт, § 4.9. Доли классов приведены как в исходной таблице.')}</div>
  <div class="analysis-heading"><h2>Карты ГИС</h2><p>Откройте карту, чтобы рассмотреть легенду и подписи.</p></div>
  <div class="map-gallery">${[
   ['site-overview','Обзор территории','Граница участка, вода, застройка и дорожная сеть'],
   ['terrain','Рельеф и уклоны','Цифровая модель высот и уклоны'],
   ['ndvi','Растительность и NDVI','Спутниковый анализ растительного покрова'],
   ['access','Пространственная доступность','Близость к дорожкам и точкам интереса'],
   ['constraints','Ограничения и чувствительность','Застройка, водные объекты и чувствительные участки'],
   ['potential','Итоговый проектный потенциал','Сводная карта классов территории']
  ].map(p=>mapTile(...p)).join('')}</div>
  <details class="card report-details"><summary>Все количественные показатели ГИС</summary>${reportTable(data.metrics)}</details>`;
}
function flowPanel(){
  const d=reportAnalysis,weights=d.weights.slice(1),nodes=d.nodes.slice(1),routes=d.routes.slice(1),overlap=d.overlap.slice(1,-1);
  return `${flowNetworkPanel()}<div class="analysis-heading"><h2>Исходные графики отчёта</h2></div><div class="chartgrid">
  ${figure('Веса двух сценариев нагрузки',groupChart(weights.map(r=>r[0]),[['Обычная активность',weights.map(r=>decimal(r[1]))],['Событийная активность',weights.map(r=>decimal(r[2]))]],1),'Отчёт, § 5.6. Это коэффициенты модели. Для буднего утра сохранены исходные 0,75 и 0,15.')}
  ${figure('Пересечение потоков',groupChart(overlap.map(r=>r[0]),[['Доля расчётной сетки',overlap.map(r=>decimal(r[2]))]],75,'%'),'Отчёт, § 5.5. Классы модельной конфликтности по 4 096 ячейкам.')}
  ${figure('Типы маршрутных сегментов',groupChart(routes.map(r=>r[0]),[['Число сегментов',routes.map(r=>decimal(r[1]))]],75),'Отчёт, § 5.3. Всего 87 сегментов модели.')}
  ${figure('Связность узлов',groupChart(nodes.map(r=>'Степень '+r[0]),[['Число узлов',nodes.map(r=>decimal(r[1]))]],80),'Отчёт, § 5.2. Степень показывает число связей узла.')}</div>
  <div class="analysis-heading"><h2>Карты потоков</h2><p>Интенсивность в тепловых картах относительная. Подсчёты посетителей отсутствуют.</p></div>
  <div class="map-gallery">${[
    ['normal-flow','Повседневный сценарий','Расчётная относительная активность'],
    ['event-flow','Событийный сценарий','Расчётная относительная активность'],
    ['network','Пространственная сеть','Связи и узлы маршрутов'],
    ['routes','Основные маршруты','Категории сегментов по сценариям'],
    ['concentration','Концентрация активности','Модельные точки притяжения']
  ].map(p=>mapTile(...p)).join('')}</div>
  <details class="card report-details"><summary>Матрица будних и выходных режимов</summary>${reportTable(d.modes)}</details>
  <details class="card report-details"><summary>Сезонные сценарии</summary>${reportTable(d.seasons)}</details>`;
}
function monitoringPanel(){
  const trail=inspectionsFor('waterfront');
  const rain=inspectionsFor('drainage');
  const months=['Май','Июнь','Июль','Август','Сентябрь','Октябрь'];
  const tracking=dueStates.map(s=>[s,state.tasks.filter(x=>x.status===s).length]);
  return `<div class="monitoring-note"><strong>Демонстрационные панели эксплуатации</strong><p>Раздел показывает сценарии из § 8.7 отчёта. Ряды NDVI, микроклимата и влажности ниже модельные. Панели состояния и задач обновляются по локальному журналу. Живые датчики не подключены.</p></div>
  <div class="chartgrid">
  ${figure('Зелёная среда · сезонный NDVI',groupChart(months,[['Демонстрационный индекс',[.33,.42,.49,.45,.38,.30]]],.65),'Условная динамика. Средний NDVI 0,374 из отчёта относится к исходному ГИС-анализу и доступен в разделе «ГИС-анализ».')}
  ${figure('Инфраструктура · состояние троп',lineChart(trail),'Шкала 0–100. Значения из модельного журнала и новых локальных осмотров.')}
  ${figure('Водоотвод · состояние дождевого сада',lineChart(rain),'Шкала 0–100. После сильного дождя можно записать новый осмотр и создать задачу.')}
  ${figure('Микроклимат · температура',groupChart(['08:00','12:00','16:00','20:00'],[['Открытый участок',[19,27,29,22]],['В тени',[17,22,24,20]]],32,' °C'),'Демонстрационный ряд для сравнения зон отдыха.')}
  ${figure('Влажность почвы после осадков',groupChart(['В день дождя','Через 1 день','Через 2 дня','Через 3 дня'],[['Дождевой сад',[36,32,28,25]],['Посадки на сухом участке',[26,22,19,17]]],45,'%'),'Демонстрационный ряд для обсуждения полива.')}
  ${figure('Эксплуатационные задачи',barChart(tracking,'Задачи по статусам'),'Подсчёт меняется при добавлении задачи или изменении её статуса.')}
  </div>
  <details class="card report-details"><summary>Показатели мониторинга и управленческие действия из отчёта</summary>${reportTable(reportAnalysis.monitoring)}</details>`;
}
function analysisPage(){
  const views={gis:['ГИС-анализ',gisPanel],flow:['Потоки и нагрузка',flowPanel],monitor:['Панели эксплуатации',monitoringPanel]};
  const active=filter.analysis;
  return `<div class="page-head"><div><h1>Аналитика проекта</h1><p>Данные отчёта, сценарии потоков и мониторинг парка</p></div></div>
  <div class="analysis-nav" aria-label="Виды анализа">${Object.entries(views).map(([id,[label]])=>`<button type="button" class="button secondary" aria-pressed="${id===active}" data-action="analysis" data-id="${id}">${label}</button>`).join('')}</div>
  ${views[active][1]()}`;
}

window.addEventListener('hashchange',()=>{render();window.scrollTo(0,0);});
render();
