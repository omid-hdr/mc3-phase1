"""Read a task set, simulate it and write a self-contained Persian trace."""
from pathlib import Path
from argparse import ArgumentParser
from base64 import b64encode
from scheduler import Task, simulate, MODES
from replay import replay
from workload import generate, stress

ROOT = Path(__file__).resolve().parent


def read_tasks(path):
    tasks = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        name, level, period, lo, mid, hi, demand = line.split()
        tasks.append(Task(name, level, int(period), tuple(map(float, (lo, mid, hi))),
                          tuple(map(float, demand.split(",")))))
    return tasks


def table(head, rows):
    # IDs and levels are restricted by Task validation.
    fields = "".join(f"<th>{x}</th>" for x in head)
    body = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
    return f'<div class="scroll"><table><tr>{fields}</tr>{body}</table></div>'


def render(result, end):
    groups, loads, jobs, events, spans = result
    font = b64encode((ROOT/"font.woff2").read_bytes()).decode()
    css = (ROOT/"style.css").read_text("utf8").replace("font.woff2", "data:font/woff2;base64,"+font)
    page = [f'<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ردیابی اجرا</title><style>{css}</style>',
            '<header><b>پروژهٔ ۶　 /　 شبیه‌ساز پایتون</b><h1>چرا حالت سیستم عوض شد؟</h1>',
            '<p>بیکاری هسته باعث بازگشت نمی‌شود. در شروع هر هایپرپریود، همهٔ هسته‌ها به LO برمی‌گردند.</p></header>', replay(result,end),
            '<section><h2>ورودی و نگاشت</h2><p>سطح هر وظیفه ثابت است. ستون‌های LO، MID و HI بودجهٔ کل همان نوبت را در حالت‌های مختلف نشان می‌دهند. خط تیره یعنی در آن حالت اجازهٔ اجرا ندارد.</p>']
    page.append(table(["هسته","نام","سطح","دوره",*MODES,"تقاضا"],
                      [[i,t.name,t.level,t.period,*[f"{v:g}" if t.allowed(m) else "—"
                        for m,v in enumerate(t.budgets)],", ".join(f"{v:g}" for v in t.demand)]
                       for i,g in enumerate(groups) for t in g]))
    page.append(table(["هسته","بار LO","بار MID","بار HI"],
                      [[i,*[f"{x:.1%}" for x in row]] for i,row in enumerate(loads)]))
    page.append('</section><section><h2>خط زمان از چپ به راست</h2><p>هر قطعه نام نوبت و حالت سیستم را نشان می‌دهد. فضای خاکستری یعنی هسته بیکار است.</p><div class="scroll" dir="ltr">')
    by_name = {j.name:j for j in jobs}
    for cpu in range(len(groups)):
        page.append(f'<b>CPU {cpu}</b><div class="track" style="min-width:{min(9000,max(780,end*78))}px">')
        for a,b,c,name,mode,_ in spans:
            if c == cpu:
                level = by_name[name].task.level
                page.append(f'<span class="{level}" title="{a:g} – {b:g}" style="left:{100*a/end}%;width:{100*(b-a)/end}%">{name} {mode}</span>')
        page.append('</div>')
    page.append('</div><h3>در لحظهٔ تغییر چه اتفاقی افتاد؟</h3>')
    previous = "LO"
    for time, cpu, name, action, mode, used, need in events:
        if action == "reset":
            page.append(f"<aside>در زمان {time:g} هایپرپریود جدید شروع شد و سیستم از {previous} به LO برگشت.</aside>")
            previous = mode
        if action == "switch":
            page.append(f'<aside>در زمان {time:g}، <bdi>{name}</bdi> تمام بودجهٔ {used:g} واحدی {previous} را مصرف کرده بود و هنوز {need-used:g} واحد کار داشت. سیستم به {mode} رفت. شمارندهٔ این کار همچنان {used:g} است.</aside>')
            previous = mode
    if not any(e[3]=="switch" for e in events):
        page.append("<p>هیچ کار ناتمامی به مرز بودجه نرسید. سیستم در LO ماند.</p>")
    page.append('<h3>ساعت سیستم در برابر اجرای هر نوبت</h3>')
    rows = []
    for a,b,c,name,mode,used in spans:
        j = by_name[name]
        budget = j.task.budgets[MODES.index(mode)]
        rows.append([f"{a:g} تا {b:g}",c,f"<bdi>{name}</bdi>",mode,f"{used:g}",f"{used+b-a:g}",f"{budget:g}",f"{j.need:g}"])
    page.append(table(["بازه","هسته","نوبت","حالت","اجرای قبلی","اجرای تجمعی","بودجه","نیاز کل"],rows))
    titles = dict(reset="بازگشت به LO",done="اتمام",miss="نقض مهلت",release="ورود به صف",switch="تغییر حالت",drop="حذف",skip="ورود ممنوع")
    page.append('</section><section><h2>رویدادها</h2>')
    page.append(table(["زمان","هسته","نوبت","رویداد","حالت"],[[f"{t:g}",c,f"<bdi>{n}</bdi>",titles[k],m] for t,c,n,k,m,_,_ in events]))
    page.append('</section></html><!--'+(ROOT/"OFL.txt").read_text("utf8")+'-->')
    return "\n".join(page)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--input", type=Path, default=ROOT/"input.txt")
    parser.add_argument("--cores", type=int, default=1)
    parser.add_argument("--end", type=int, default=20)
    parser.add_argument("--seed", type=int, help="Generate 10 tasks instead of reading input")
    parser.add_argument("--load", type=float, default=1.2)
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("trace.html"))
    args = parser.parse_args()
    try:
        ts = read_tasks(args.input) if args.seed is None else generate(10,args.load,.3,.3,args.seed)
        result = simulate(stress(ts) if args.stress else ts,args.cores,args.end)
        args.output.write_text(render(result,args.end),encoding="utf8")
        print("Time | CPU | Job | Event | Mode | Used | Need")
        for event in result[3]:
            print(*event, sep=" | ")
    except (ValueError, OSError) as error:
        parser.error(str(error))
