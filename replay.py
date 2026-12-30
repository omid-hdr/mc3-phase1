"""Render a replay from Python event data. The slider only selects a time."""
import json
from math import lcm


def replay(result, end):
    groups, _, jobs, events, spans = result
    hp = lcm(*(t.period for g in groups for t in g))
    levels = {j.name: j.task.level for j in jobs}
    changes = [(0,"LO")] + [(t,m) for t,_,_,k,m,_,_ in events if k in ("switch","reset") and t < end]
    resets = [t for t,_,_,k,*_ in events if k == "reset"]
    focus = resets[0] if resets else 0

    def block(a,b,color,text):
        return (f'<span class="{color}" style="left:{100*a/end}%;width:{100*(b-a)/end}%" '
                f'title="{text} [{a:g}, {b:g})">{text}</span>')

    lanes = ['<div class="track">']
    for (a,m), (b,_) in zip(changes, changes[1:]+[(end,None)]):
        lanes.append(block(a,b,m,m))
    lanes.append('</div>')
    for cpu in range(len(groups)):
        lanes.append(f'<div class="track" aria-label="CPU {cpu}">')
        for a,b,c,n,_,_ in spans:
            if c == cpu:
                lanes.append(block(a,b,levels[n],n.split("#")[0]))
        lanes.append('</div>')
    if end//hp <= 100:
        for t in range(hp,end,hp):
            lanes.append(f'<div class="boundary" style="left:{100*t/end}%"></div>')
    ticks = ''.join(f'<b>{i*end/8:g}</b>' for i in range(9))
    buttons = ''.join(f'<button data-t="{t:g}">{t:g} · {m}</button>' for t,m in changes[:10])
    return f"""
<section id="replay">
<style>
#replay .track span{{border:0;line-height:42px;font-size:13px}}
#replay button{{font:15px monospace;padding:10px;margin:3px}}
#replay button:hover{{background:#16455f}}
#replay input{{width:100%;padding:0;accent-color:#086960}}
.boundary,#needle{{position:absolute;top:-6px;bottom:-6px;border-left:2px dashed #102d44;pointer-events:none}}
#needle{{border-left:3px solid #edac35;box-shadow:0 0 0 1px #fff8}}
#needle:before{{content:"";position:absolute;top:-6px;left:-7px;border:6px solid transparent;border-top-color:#edac35}}
#replay aside{{min-height:85px}}
</style>
<h2>بازپخش اجرا · هایپرپریود {hp}</h2>
<div dir="ltr" style="display:flex;justify-content:space-between;font:14px monospace">{ticks}</div>
<div dir="ltr" style="position:relative;margin:13px 0">{''.join(lanes)}<div id="needle"></div></div>
<input aria-label="زمان" id="clock" dir="ltr" type="range" min="0" max="{end}" step="any" value="{focus}">
<div dir="ltr"><button id="play">▶ پخش</button>{buttons}</div>
<aside id="detail" aria-live="polite"></aside>
<small>ردیف اول حالت سیستم است. ردیف‌های بعدی اجرای هسته‌ها از هستهٔ صفرند. خاکستری یعنی بیکاری. خط‌چین مرز هایپرپریود و خط طلایی زمان انتخابی است.</small>
<script>
const events={json.dumps(events)}, spans={json.dumps(spans)}, end={end};
</script>""" + """
<script>
const slider=document.querySelector('#clock'), play=document.querySelector('#play');
let timer;
function show(t){
  slider.value=t;
  document.querySelector('#needle').style.left=(t/end*100)+'%';
  const active=spans.filter(s=>s[0]<=t && t<s[1]).map(s=>s[3]);
  const change=events.filter(e=>e[0]<=t && ['switch','reset'].includes(e[3])).pop();
  let note='اجرا از حالت عادی شروع شده است.';
  if(change){
    const [at,,job,action,mode]=change;
    note=action==='reset' ? 'در زمان '+at+' هایپرپریود جدید شروع شد. قبل از ورود نوبت‌های تازه، همهٔ هسته‌ها به LO برگشتند.' :
      'در زمان '+Number(at.toFixed(4))+'، '+job+' بودجه‌اش را تمام کرد و هنوز کار داشت. سیستم وارد '+mode+' شد.';
  }
  document.querySelector('#detail').textContent='زمان '+Number(t.toFixed(3))+'  ·  '+(change?change[4]:'LO')+'  ·  '+(t>=end?'پایان بازه':active.join(' ، ')||'بیکار')+'  —  '+note;
}
function stop(){clearInterval(timer);timer=null;play.textContent='▶ پخش'}
slider.oninput=()=>{stop();show(+slider.value)};
document.querySelectorAll('[data-t]').forEach(b=>b.onclick=()=>{stop();show(+b.dataset.t)});
play.onclick=()=>{
  if(timer){stop();return}
  if(+slider.value>=end)show(0);
  play.textContent='Ⅱ مکث';
  timer=setInterval(()=>{const t=Math.min(end,+slider.value+end/160);show(t);if(t>=end)stop()},100);
};
show(+slider.value);
</script></section>"""
