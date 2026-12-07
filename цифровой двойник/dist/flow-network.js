'use strict';

const flowGraph = (() => {
  const nodes = {
    west:{label:'Западный подход',xy:[181,562],access:true},
    south:{label:'Южный подход',xy:[559,787],access:true},
    node:{label:'Центральный узел',xy:[499,657]},
    event:{label:'Событийная площадка',xy:[270,622]},
    historic:{label:'Историческое ядро',xy:[672,568]},
    greenhouse:{label:'Оранжерея',xy:[909,493]},
    water:{label:'Набережная',xy:[1097,441]},
    play:{label:'Детская и спортивная зона',xy:[1014,648]}
  };
  const links = [
    ['west','node',[[259,575],[364,592],[440,625]]],
    ['west','event',[[200,592],[224,610]]],
    ['south','node',[[550,745],[531,695]]],
    ['south','historic',[[606,732],[646,672]]],
    ['node','event',[[426,655],[344,639]]],
    ['node','historic',[[556,656],[611,611]]],
    ['historic','greenhouse',[[744,539],[832,530],[877,511]]],
    ['historic','play',[[766,627],[889,660]]],
    ['greenhouse','water',[[960,478],[1010,457]]],
    ['water','play',[[1093,503],[1070,554]]]
  ].map(([from,to,bends])=>{
    const points=[nodes[from].xy,...bends,nodes[to].xy];
    const distance=points.slice(1).reduce((sum,p,i)=>sum+Math.hypot(p[0]-points[i][0],p[1]-points[i][1]),0);
    return {from,to,points,distance};
  });
  const targets=['event','historic','greenhouse','water','play'];
  const approach={west:.58,south:.42};
  // Target weights are explicit demo assumptions, separate from report scenario weights.
  const demand={
    ordinary:[[.08,.17,.12,.43,.20],[.10,.23,.17,.28,.22],[.11,.12,.10,.41,.26]],
    event:[[.55,.13,.08,.14,.10],[.65,.10,.06,.11,.08],[.76,.05,.04,.09,.06]]
  };
  const periods=[
    {mode:'week',time:'morning',label:'Будни · утро',short:'Будни, утро',demandIndex:0},
    {mode:'week',time:'day',label:'Будни · день',short:'Будни, день',demandIndex:1},
    {mode:'week',time:'evening',label:'Будни · вечер',short:'Будни, вечер',demandIndex:2},
    {mode:'weekend',time:'morning',label:'Выходные · утро',short:'Выходные, утро',demandIndex:0},
    {mode:'weekend',time:'day',label:'Выходные · день',short:'Выходные, день',demandIndex:1},
    {mode:'weekend',time:'evening',label:'Выходные · вечер',short:'Выходные, вечер',demandIndex:2},
    {mode:'event',time:'event',label:'Период мероприятия',short:'Мероприятие',demandIndex:2}
  ].map((p,i)=>({...p,weights:reportAnalysis.weights[i+1].slice(1,3).map(v=>Number(v.replace(',','.')))}));

  function shortest(from,to){
    const queue=new Set(Object.keys(nodes)),dist={ [from]:0 },previous={};
    while(queue.size){
      const current=[...queue].reduce((best,id)=>(dist[id]??Infinity)<(dist[best]??Infinity)?id:best,[...queue][0]);
      queue.delete(current);
      if(current===to)break;
      for(const edge of links){
        const next=edge.from===current?edge.to:edge.to===current?edge.from:null;
        if(!next||!queue.has(next))continue;
        // Approach nodes are origins only and cannot serve as transit shortcuts.
        if(nodes[next].access)continue;
        const cost=dist[current]+edge.distance;
        if(cost<(dist[next]??Infinity)){dist[next]=cost;previous[next]={current,edge};}
      }
    }
    const route=[];
    for(let n=to;n!==from;){const step=previous[n];if(!step)return [];route.unshift([step.current,n,step.edge]);n=step.current;}
    return route;
  }
  const walks=Object.keys(approach).flatMap(from=>targets.map((to,index)=>({from,to,index,steps:shortest(from,to)})));
  const runs=periods.map(p=>{
    const passing=Object.fromEntries(Object.keys(nodes).map(id=>[id,0]));
    const arrival=Object.fromEntries(targets.map(id=>[id,0]));
    const traffic=new Map(links.map(e=>[e,0]));
    for(const {from,to,index,steps} of walks){
      const i=p.demandIndex;
      const weight=approach[from]*(p.weights[0]*demand.ordinary[i][index]+p.weights[1]*demand.event[i][index]);
      if(!steps.length)continue;
      passing[from]+=weight;
      arrival[to]+=weight;
      for(const [,next,edge] of steps){passing[next]+=weight;traffic.set(edge,traffic.get(edge)+weight);}
    }
    return {period:p,passing,arrival,traffic};
  });
  const peak=Math.max(...runs.flatMap(r=>Object.values(r.passing)));
  const peakLink=Math.max(...runs.flatMap(r=>[...r.traffic.values()]));
  return {nodes,links,runs,level:v=>Math.round(v/peak*100),linkLevel:v=>v/peakLink};
})();

const flowSelection={mode:'weekend',time:'day',node:'node'};

function flowNetworkPanel(){
  const {nodes,links,runs,level,linkLevel}=flowGraph;
  const modeRuns=runs.filter(r=>r.period.mode===flowSelection.mode);
  const current=modeRuns.find(r=>r.period.time===flowSelection.time)??modeRuns[0];
  const active=flowSelection.node;
  const point=nodes[active];
  const times={morning:'Утро',day:'День',evening:'Вечер',event:'Во время мероприятия'};
  const largest=Object.entries(current.passing).filter(([id])=>!nodes[id].access).sort((a,b)=>b[1]-a[1])[0][0];
  const routeDraw=links.map(e=>{
    const v=linkLevel(current.traffic.get(e));
    const highlight=e.from===active||e.to===active;
    const points=e.points.map(p=>p.join(',')).join(' ');
    return `<polyline class="flow-under" points="${points}" stroke-width="${8+v*21}"/><polyline class="flow-route ${highlight?'flow-highlight':''}" points="${points}" stroke-width="${3+v*20}" opacity="${.22+v*.78}"><title>${nodes[e.from].label} / ${nodes[e.to].label}: ${Math.round(v*100)} из 100 по связям</title></polyline>`;
  }).join('');
  const circles=Object.entries(nodes).map(([id,n])=>{
    const v=level(current.passing[id]);
    const [x,y]=n.xy,r=13+v*.28;
    return `<a href="#flows" data-flow-node="${id}" aria-label="${n.label}: индекс ${v} из 100" class="flow-dot ${id===active?'flow-dot-active':''}"><title>${n.label} — ${v}/100</title><circle cx="${x}" cy="${y}" r="${r+5}" class="flow-halo"/><circle cx="${x}" cy="${y}" r="${r}" class="flow-node ${n.access?'flow-entry':''}"/><text x="${x}" y="${y+2}" text-anchor="middle" dominant-baseline="middle" font-size="${v>45?26:20}">${v}</text></a>`;
  }).join('');
  const nodeButtons=Object.entries(nodes).map(([id,n])=>`<button type="button" class="flow-node-button" data-flow-node="${id}" aria-pressed="${id===active}"><span>${n.label}</span><strong>${level(current.passing[id])}</strong></button>`).join('');
  const targets=Object.entries(current.arrival).sort((a,b)=>b[1]-a[1]);
  const total=targets.reduce((sum,[,v])=>sum+v,0);
  return `<section class="card flow-card" aria-label="Интерактивный граф потоков"><div class="card-head"><div><h2>Граф потоков по узлам</h2><p>Нагрузка на точки и связи в выбранном сценарии</p></div><div class="demo"><i></i>Модель</div></div>
  <div class="toolbar flow-tools"><label for="flow-mode">Режим</label><select class="select" id="flow-mode" data-flow-select="mode">${option('week','Будний день',flowSelection.mode)}${option('weekend','Выходной',flowSelection.mode)}${option('event','Мероприятие',flowSelection.mode)}</select><label for="flow-time">Период</label><select class="select" id="flow-time" data-flow-select="time"${modeRuns.length===1?' disabled':''}>${modeRuns.map(r=>option(r.period.time,times[r.period.time],current.period.time)).join('')}</select><span class="flow-context">${esc(current.period.label)}</span></div>
  <div class="flow-layout"><div><div class="flow-map"><img src="assets/plan.png" width="1536" height="1024" alt="Генплан парка"><svg viewBox="0 0 1536 1024" aria-label="Сеть модельных маршрутов на генплане">${routeDraw}${circles}</svg></div><p class="flow-map-note">Крупнее круг — выше нагрузка на узел. Толще линия — выше нагрузка на связь. Выберите круг на карте или узел в списке.</p></div><div class="flow-side"><div class="flow-current"><small>Нагрузка на выбранный узел</small><h3>${point.label}</h3><strong>${level(current.passing[active])}<span> / 100</span></strong><p>Наиболее загруженный узел внутри парка — ${nodes[largest].label.toLowerCase()}.</p></div><div class="flow-nodes">${nodeButtons}</div></div></div></section>
  <div class="chartgrid">${figure('Выбранный узел во всех режимах',groupChart(runs.map(r=>r.period.short),[['Индекс нагрузки',runs.map(r=>level(r.passing[active]))]],100),'Шкала едина для сравнения всех режимов и узлов. Значение 100 соответствует модельному пику среди всех узлов, включая подходы.')}
  ${figure('Куда направляются посетители',groupChart(targets.map(([id])=>({event:'Событийная площадка',historic:'Историческое ядро',greenhouse:'Оранжерея',water:'Набережная',play:'Детская и спортзона'}[id])),[['Доля модельных прибытий',targets.map(([,v])=>Math.round(v/total*1000)/10)]],100,'%'),'Доли относятся к конечным точкам выбранного сценария. Проход через промежуточный узел учитывается на карте нагрузки.')}</div>
  <details class="card report-details"><summary>Как устроена модель потоков</summary><div class="flow-method"><p>Коэффициенты повседневной и событийной активности взяты из § 5.6 отчёта. Доли входов (58% и 42%) и привлекательность конечных точек приняты для демонстрации. Модель распределяет нагрузку по кратчайшим цепочкам на схеме. Положение подходов и связи схематичны. Обратные перемещения и вместимость площадок не моделируются.</p><p>Индекс позволяет сравнить участки и сценарии. Натурные подсчёты людей нужны для проверки прогноза и оценки пропускной способности.</p></div></details>`;
}
