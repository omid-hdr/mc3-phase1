'use strict';
// UI only. Placement, dispatch, transitions and metrics come from Python.
const $=id=>document.getElementById(id);
const labels={release:'آزادسازی',done:'اتمام',drop:'حذف فعال',skip:'ورود ممنوع',miss:'نقض مهلت',switch:'تغییر حالت',reset:'بازیابی',pending:'ناتمام'};
const names=['LO','MID','HI'];
const examples=[
 'H HC 10 2 3 5 5,5,2,2\nM MC 5 1 2 2 2,1,1,1,1,1,1,1\nL LC 20 3 3 3 3',
 '',
 'H HC 10 2 3 5 2\nM MC 5 1 2 2 1\nL LC 20 3 3 3 3',
 'H HC 10 2 3 5 5\nM MC 5 2 3 3 3\nL LC 20 3 3 3 3',
 'H HC 10 1 1 9 9\nM MC 5 2 2 2 2',
 'A HC 10 1 2 6 2\nB HC 10 1 2 6 2'
];
examples[1]=examples[0];
let data,input,step=0,steps=[],byJob,byTask,timer,delay,version=0;
const fmt=x=>Number(x.toFixed(5));
const num=s=>Number(String(s).replace(/[۰-۹]/g,c=>c.charCodeAt(0)-1776).replace('٫','.'));
const val=id=>num($(id).value);
const tag=s=>'<bdi>'+s+'</bdi>';
function parse(line){
 const [name,level,T,a,b,c,d,...extra]=line.trim().split(/\s+/);
 if(!d||extra.length||!['HC','MC','LC'].includes(level))throw Error('هر ردیف هفت ستون می‌خواهد. سطح باید HC، MC یا LC باشد.');
 return {name,level,period:num(T),budgets:[num(a),num(b),num(c)],demand:d.split(/[,،]/).map(num)};
}
function row(t){
 const tr=$('rows').insertRow();
 for(const [i,v] of [t.name,t.level,t.period,...t.budgets,t.demand.join(',')].entries()){
   const el=document.createElement(i===1?'select':'input');
   if(i===1)for(const level of ['HC','MC','LC'])el.add(new Option(level,level));
   el.value=v; el.setAttribute('aria-label',['ID','Class','T','LO','MID','HI','Demand'][i]);
   tr.insertCell().append(el);
 }
 const del=document.createElement('button');del.textContent='×';del.title='حذف وظیفه';
 del.onclick=()=>{tr.remove();custom()};tr.insertCell().append(del);
}
function lines(){
 return Array.from($('rows').rows,tr=>Array.from(tr.querySelectorAll('input,select'),el=>el.value.trim()).join(' '));
}
function populate(ts){$('rows').replaceChildren();ts.forEach(row)}
function preset(){
 const i=$('preset').selectedIndex;
 $('cores').value=[2,1,1,2,1,1][i];$('end').value=i<2?40:20;
 populate(examples[i].split('\n').map(parse));$('source').textContent='';run();
}
function custom(){
 $('preset').selectedIndex=6;$('source').textContent='';
 stop();version++;clearTimeout(delay);delay=setTimeout(run,260);
}
async function post(body){
 const res=await fetch('/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 if(!res.ok)throw Error('درخواست قابل پردازش نیست.');
 const obj=await res.json(); if(obj.error)throw Error(obj.error);return obj;
}
function fail(e){
 $('error').hidden=false;$('error').textContent=e instanceof TypeError?'ارتباط با پایتون قطع شد. Start-Demo.cmd را باز کن.':e.message;
 $('result').hidden=$('logpanel').hidden=true;$('mapping').textContent='نتیجه‌ای برای این ورودی نداریم.';
 document.body.classList.remove('stage');$('focus').textContent='حالت ارائه';
}
async function run(){
 clearTimeout(delay);stop();const key=++version;
 try{
   const body={cores:val('cores'),end:val('end'),tasks:lines().map(parse)};
   const result=await post(body);if(key!==version)return;
   input=body;data=result;
   $('error').hidden=true;$('result').hidden=$('logpanel').hidden=false;
   byTask=new Map(input.tasks.map(t=>[t.name,t]));byJob=new Map(data.jobs.map(j=>[j.id,j]));
   // One step per instant, retaining the engine order for simultaneous events.
   steps=[...new Set([0,...data.events.map(e=>e[0]),...data.spans.map(s=>s[0]),input.end])].sort((a,b)=>a-b);
   render();seek(0);
 }catch(e){if(key===version)fail(e)}
}
async function generate(fresh){
 clearTimeout(delay);stop();const key=++version;
 if(fresh)$('seed').value=Math.floor(Math.random()*1000000);
 try{
  const result=await post({generate:{n:val('n'),u:val('u'),seed:val('seed'),hc:val('hc'),mc:val('mc'),stress:$('stress').checked}});
  if(key!==version)return;
  populate(result.tasks);$('source').textContent='بذر '+val('seed');$('preset').selectedIndex=6;run();
 }catch(e){if(key===version)fail(e)}
}
function segment(a,b,cls,title){
 const width=100*(b-a)/input.end;
 return '<div class="segment '+cls+'" style="left:'+100*a/input.end+'%;width:'+width+'%" title="'+title+' ['+fmt(a)+', '+fmt(b)+')">'+(width>=4?title:width>=2?title.split('#')[0]:'')+'</div>';
}
function lane(label,blocks){
 const markers=data.events.filter(e=>e[3]==='reset').map(e=>'<i class="mark" style="left:'+100*e[0]/input.end+'%"></i>').join('');
 return '<div class="lane '+(label==='Mode'?'modeLane':'')+'">'+label+'<div class="rail">'+blocks+markers+'<i class="cursor"></i></div></div>';
}
function render(){
 const {events,spans,groups,loads,jobs,hp}=data;
 $('hp').textContent='هایپرپریود '+hp;
 let axis='<div class="axis"><span></span><div>';
 const count=innerWidth<600?4:8;
 for(let i=0;i<=count;i++)axis+='<i style="left:'+100*i/count+'%;transform:translateX(-'+100*i/count+'%)">'+fmt(i*input.end/count)+'</i>';
 const changes=[[0,0,'','start','LO'],...events.filter(e=>['switch','reset'].includes(e[3]))];
 const modes=changes.map((e,i)=>segment(e[0],changes[i+1]?.[0]??input.end,e[4],e[4])).join('');
 $('chart').innerHTML=axis+'</div></div>'+lane('Mode',modes)+groups.map((g,i)=>lane('CPU '+i,
   spans.filter(s=>s[2]===i).map(s=>segment(s[0],s[1],byJob.get(s[3]).level,s[3])).join(''))).join('')+
   '<input type="range" id="slider" aria-label="موقعیت زمانی" min="0" max="'+input.end+'" step="any">';
 $('slider').oninput=e=>jump(+e.target.value);
 for(const rail of document.querySelectorAll('.rail'))rail.onclick=e=>{
   const rect=rail.getBoundingClientRect();jump((e.clientX-rect.left)/rect.width*input.end);
 };
 $('jumps').innerHTML=changes.map(e=>'<button dir="ltr" data-time="'+e[0]+'" class="'+e[4]+'">'+fmt(e[0])+' · '+e[4]+(e[3]==='reset'?' ↺':'')+'</button>').join('');
 $('mapping').innerHTML=groups.map((g,i)=>'<div class="map" dir="ltr"><b>CPU '+i+'</b>　'+g.join(' · ')+loads[i].map((x,m)=>'<div>'+names[m]+'<meter min="0" max="1" value="'+x+'"></meter>'+(100*x).toFixed(1)+'%</div>').join('')+'</div>').join('');
 $('summary').innerHTML='<span>کل بازه <b>'+jobs.length+'</b> نوبت</span>'+['done','miss','drop','skip','pending'].map(k=>{
   const n=jobs.filter(j=>j.status===k).length;return '<span>'+labels[k]+'<b class="'+(k==='miss'&&n?'red':'')+'">'+n+'</b></span>'
 }).join('');
 log();
}
function log(){
 const f=$('filter').value;
 $('events').innerHTML=data.events.filter(e=>!f||f.split(' ').includes(e[3])).map(([t,c,n,k,m,u,d])=>
 '<tr data-time="'+t+'"><td>'+fmt(t)+'</td><td>'+c+'</td><td dir="ltr">'+n+'</td><td>'+labels[k]+'</td><td>'+m+'</td><td dir="ltr">'+(k==='reset'?'—':fmt(u)+' / '+fmt(d))+'</td></tr>').join('');
}
function seek(i){
 step=Math.max(0,Math.min(steps.length-1,i));
 const t=steps[step], here=data.events.filter(e=>e[0]===t);
 const current=data.events.filter(e=>e[0]<=t&&['reset','switch'].includes(e[3])).at(-1)?.[4]||'LO';
 $('clock').textContent='t = '+fmt(t)+' / '+input.end;
 $('mode').textContent=current;$('mode').className=current;
 $('prev').disabled=step===0;$('next').disabled=step===steps.length-1;
 $('slider').value=t;
 document.querySelectorAll('.cursor').forEach(el=>el.style.left=100*t/input.end+'%');
 document.querySelectorAll('[data-time].selected,[data-time].active').forEach(el=>el.classList.remove('active','selected'));
 document.querySelectorAll('[data-time="'+t+'"]').forEach(el=>el.classList.add(el.tagName==='TR'?'active':'selected'));
 const notes=[];
 if(t===0)notes.push('همهٔ وظایف آزاد شدند. هر هسته از صف خودش نزدیک‌ترین مهلت را انتخاب می‌کند.');
 for(const [,c,n,k,m,u,d] of here){
   const id=tag(n);
   if(k==='switch')notes.push(id+' روی هستهٔ '+c+' پس از '+fmt(u)+' واحد اجرا هنوز '+fmt(d-u)+' واحد نیاز داشت. همهٔ هسته‌ها وارد '+m+' شدند.');
   if(k==='reset')notes.push('مرز هایپرپریود رسید. پیش از ورود نوبت‌های تازه، همهٔ هسته‌ها به LO برگشتند.');
   if(k==='miss')notes.push(id+' در مهلتش هنوز '+fmt(d-u)+' واحد کار داشت و از صف خارج شد.');
   if(k==='done')notes.push(id+' با '+fmt(u)+' واحد اجرا تمام شد. مهلت آن '+byJob.get(n).deadline+' بود.');
   if(k==='drop')notes.push(id+' از صف فعال حذف شد.');
   if(k==='skip')notes.push(id+' در '+m+' اجازهٔ ورود ندارد.');
   if(k==='release'&&t>0)notes.push(id+' با مهلت '+byJob.get(n).deadline+' وارد صف شد.');
 }
 if(t===input.end)notes.push('پایان بازه؛ نوبت‌های تازه در این لحظه وارد نمی‌شوند.');
 $('why').innerHTML=notes.map(n=>'<p>'+n+'</p>').join('');$('why').scrollTop=0;
 const running=data.spans.filter(s=>s[0]===t);
 const finished=new Set(data.events.filter(e=>e[0]<=t&&['miss','done','drop','skip'].includes(e[3])).map(e=>e[2]));
 $('running').innerHTML=t===input.end?'':data.groups.map((g,c)=>{
  const s=running.find(v=>v[2]===c);
  if(!s)return '<p>هستهٔ '+c+' بیکار است.'+(current==='LO'?'':' بیکاری باعث ریست نمی‌شود.')+'</p>';
  const job=byJob.get(s[3]), budget=byTask.get(job.task).budgets[names.indexOf(current)];
  const waiting=data.jobs.filter(j=>j.core===c&&j.release<=t&&!finished.has(j.id)&&j.id!==job.id);
  return '<p>هستهٔ '+c+' ← '+tag(job.id)+' تا زمان '+fmt(s[1])+' · مهلت '+job.deadline+
  '<br><small>اجرای قبلی '+fmt(s[5])+' · بودجه '+fmt(budget)+' · نیاز کل '+fmt(job.need)+'</small>'+
  (waiting.length?'<br>در صف '+waiting.map(j=>tag(j.id)+' (مهلت '+j.deadline+')').join('، '):'')+'</p>';
 }).join('');$('running').scrollTop=0;
}
function stop(){clearInterval(timer);timer=null;$('play').textContent='▶ پخش'}
function jump(t){stop();seek(steps.findLastIndex(x=>x<=t+1e-9))}
function play(){
 if(timer){stop();return}
 if(step===steps.length-1)seek(0);
 $('play').textContent='Ⅱ مکث';
 timer=setInterval(()=>{seek(step+1);if(step===steps.length-1)stop()},val('speed'));
}
$('preset').onchange=preset;
for(const id of ['rows','cores','end'])$(id).oninput=custom;
$('play').onclick=play;$('speed').onchange=()=>{if(timer){stop();play()}};
$('next').onclick=()=>{stop();seek(step+1)};$('prev').onclick=()=>{stop();seek(step-1)};
$('restart').onclick=run;$('gen').onclick=()=>generate(false);$('new').onclick=()=>generate(true);
$('options').onclick=()=>{$('generation').hidden=!$('generation').hidden};
$('focus').onclick=()=>{$('focus').textContent=document.body.classList.toggle('stage')?'خروج از ارائه':'حالت ارائه'};
$('rules').onclick=()=>{stop();$('help').showModal()};
$('paste').onclick=()=>{stop();$('raw').value=lines().join('\n');$('bad').textContent='';$('text').showModal()};
$('apply').onclick=()=>{
 try{populate($('raw').value.trim().split(/\n+/).map(parse));$('text').close();custom()}
 catch(e){$('bad').textContent=e.message}
};
document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>b.closest('dialog').close());
$('add').onclick=()=>{
 let n=1;while(lines().some(l=>l.startsWith('T'+n+' ')))n++;
 row(parse('T'+n+' LC 20 1 1 1 1'));custom();$('rows').lastElementChild.querySelector('input').focus()
};
$('filter').onchange=()=>{log();seek(step)};
for(const id of ['jumps','events'])$(id).onclick=e=>{const el=e.target.closest('[data-time]');if(el)jump(+el.dataset.time)};
$('save').onclick=()=>{
 const link=document.createElement('a');link.download='MC3-run.json';
 link.href=URL.createObjectURL(new Blob([JSON.stringify({input,data},null,2)],{type:'application/json'}));
 link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
document.addEventListener('keydown',e=>{
 if($('result').hidden||document.querySelector('dialog[open]')||e.target.matches('input,textarea,select'))return;
 if(['ArrowRight','ArrowLeft'].includes(e.code)){e.preventDefault();stop();seek(step+(e.code==='ArrowRight'?1:-1))}
});
preset();
