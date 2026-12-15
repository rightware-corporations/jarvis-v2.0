export function createMissionPlanner(){
 let missions=[],next=1;
 const clean=(v,max)=>typeof v==='string'&&v.trim().length<=max?v.trim():'';
 return {
 list:()=>missions.map(m=>({...m})),
 add(title,objective,steps){title=clean(title,120);objective=clean(objective,1200);steps=clean(steps,1800);if(!title||!objective||missions.length>=20)return null;const m={id:next++,title,objective,steps};missions.push(m);return {...m}},
 remove(id){const n=missions.length;missions=missions.filter(m=>m.id!==id);return missions.length!==n},
 draft(id){const m=missions.find(m=>m.id===id);return m?['Missão: '+m.title,'Objectivo: '+m.objective,m.steps?'Etapas propostas:\n'+m.steps:'','Solicito análise e planeamento. Não executar sem autorização explícita.'].filter(Boolean).join('\n\n'):null}
 };
}
