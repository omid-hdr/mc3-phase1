"""Loopback-only UI for the phase 1 engine. No external dependencies."""
import argparse
import json
import math
import webbrowser
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from scheduler import Task, simulate, PlacementError
from workload import generate, stress

ROOT = Path(__file__).resolve().parent
FILES = {"/": ("lab.html", "text/html; charset=utf-8"),
         "/lab.css": ("lab.css", "text/css"), "/lab.js": ("lab.js", "text/javascript"),
         "/font.woff2": ("font.woff2", "font/woff2")}


def evaluate(data):
    """Return original engine outputs plus metadata needed by the inspector."""
    if "generate" in data:
        g = data["generate"]
        if not (type(g["n"]) is int and 2 <= g["n"] <= 50 and
                type(g["seed"]) is int and 0 <= g["seed"] < 2**32 and
                0 < g["u"] < g["n"] and g["hc"] >= 0 and g["mc"] >= 0
                and g["hc"] + g["mc"] <= 100):
            raise ValueError("تعداد ۲ تا ۵۰، بار مثبت کمتر از تعداد، بذر صحیح ۳۲ بیتی و مجموع درصدها حداکثر ۱۰۰ باشد.")
        try:
            ts = generate(g["n"], g["u"], g["hc"]/100, g["mc"]/100, g["seed"])
        except ValueError:
            raise ValueError("نمونه ساخته نشد. بار کل را کاهش بده.") from None
        return {"tasks": [asdict(t) for t in (stress(ts) if g["stress"] else ts)]}

    cores, end = data["cores"], data["end"]
    if type(cores) is not int or not 1 <= cores <= 32 or type(end) is not int or not 1 <= end <= 10000:
        raise ValueError("تعداد هسته ۱ تا ۳۲ و افق ۱ تا ۱۰۰۰۰ باشد. هر دو عدد صحیح‌اند.")
    tasks = []
    for i, row in enumerate(data["tasks"], 1):
        try:
            task = Task(row["name"], row["level"], row["period"],
                        tuple(row["budgets"]), tuple(row["demand"]))
        except (ValueError, KeyError, TypeError):
            raise ValueError(f"ردیف {i} را بررسی کن. دوره عدد صحیح مثبت، بودجه‌ها مثبت و صعودی یا مساوی تا سقف دوره و تقاضا حداکثر بودجهٔ مجاز سطح باشد.") from None
        if task.name in {t.name for t in tasks}:
            raise ValueError(f"شناسهٔ ردیف {i} تکراری است.")
        tasks.append(task)
    if not 1 <= len(tasks) <= 100:
        raise ValueError("بین ۱ و ۱۰۰ وظیفه لازم است.")
    # Bound browser rendering independently of the command-line simulator.
    if sum(math.ceil(end/t.period) for t in tasks) > 2500:
        raise ValueError("برای نمایش زنده افق را کاهش بده. حداکثر ۲۵۰۰ نوبت مجاز است.")
    try:
        groups, loads, jobs, events, spans = simulate(tasks, cores, end)
    except PlacementError as error:
        name = str(error).split()[-1]
        raise ValueError(f"نگاشت {name} رد شد. روی هر هسته حداقل یکی از سه بار از ۱ می‌گذرد. هسته اضافه کن یا بودجه را کم کن.") from None
    return dict(groups=[[t.name for t in g] for g in groups], loads=loads,
                hp=str(math.lcm(*(t.period for t in tasks))), events=events, spans=spans,
                jobs=[dict(id=j.name, core=j.core, task=j.task.name, deadline=j.deadline,
                           release=j.deadline-j.task.period, need=j.need, status=j.status,
                           used=j.used, level=j.task.level) for j in jobs])


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, mime):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def valid_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.valid_host() or self.path not in FILES:
            return self.send_error(404)
        name, mime = FILES[self.path]
        self.send(200, (ROOT/name).read_bytes(), mime)

    def do_POST(self):
        if (not self.valid_host() or self.path != "/run" or
                self.headers.get("Origin") != "http://" + self.headers["Host"] or
                self.headers.get_content_type() != "application/json"):
            return self.send_error(403)
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 100000:
                return self.send_error(413)
            result = evaluate(json.loads(self.rfile.read(size)))
            body = json.dumps(result, allow_nan=False)
        except (ValueError, KeyError, TypeError, ArithmeticError, RecursionError) as error:
            msg = str(error) if isinstance(error, ValueError) and not str(error).isascii() else "ورودی نامعتبر است."
            body = json.dumps({"error": msg})
        self.send(200, body.encode(), "application/json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"MC3 Lab | {url} | Ctrl+C to stop", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
