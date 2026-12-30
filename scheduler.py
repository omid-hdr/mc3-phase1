"""Three-level mixed criticality, phase 1. Python 3.10+, standard library."""
from dataclasses import dataclass
from math import isfinite, lcm
from re import fullmatch

MODES = ("LO", "MID", "HI")
LEVELS = ("HC", "MC", "LC")
EPS = 1e-9


@dataclass(frozen=True)
class Task:
    name: str
    level: str
    period: int
    budgets: tuple[float, float, float]
    demand: tuple[float, ...]

    def allowed(self, mode):
        # LC survives only in LO. MC survives through MID. HC always survives.
        return mode <= {"LC": 0, "MC": 1, "HC": 2}[self.level]

    def __post_init__(self):
        if not fullmatch(r"[A-Za-z0-9_-]{1,16}", self.name) or self.level not in LEVELS:
            raise ValueError("Invalid identifier or level")
        if type(self.period) is not int or not 1 <= self.period <= 100000:
            raise ValueError("Invalid period")
        lo, mid, hi = self.budgets
        if not 1e-7 <= lo <= mid <= hi <= self.period:
            raise ValueError("Expected 0 < LO <= MID <= HI <= period")
        cap = {"LC": lo, "MC": mid, "HC": hi}[self.level]
        if not self.demand or not all(isfinite(x) and 1e-7 <= x <= cap for x in self.demand):
            raise ValueError("Demand exceeds the last available budget or is invalid")


@dataclass
class Job:
    task: Task
    core: int
    number: int
    used: float = 0
    status: str = "pending"

    @property
    def name(self):
        return f"{self.task.name}#{self.number}"

    @property
    def deadline(self):
        return self.number * self.task.period

    @property
    def need(self):
        pattern = self.task.demand
        return pattern[(self.number - 1) % len(pattern)]


class PlacementError(ValueError):
    """No feasible destination in this greedy ordering."""


def partition(tasks, cores):
    if type(cores) is not int or not 1 <= cores <= 32 or not 1 <= len(tasks) <= 100:
        raise ValueError("Invalid core or task count")
    if len({t.name for t in tasks}) != len(tasks):
        raise ValueError("Duplicate identifier")
    loads = [[0.0] * 3 for _ in range(cores)]
    groups = [[] for _ in range(cores)]
    order = sorted(tasks, key=lambda t: (LEVELS.index(t.level), -t.budgets[0]/t.period, t.name))
    for task in order:
        best, score = None, float("inf")
        for cpu, current in enumerate(loads):
            # Evaluate the hypothetical placement before committing it.
            load = [u + (task.budgets[m]/task.period if task.allowed(m) else 0)
                    for m, u in enumerate(current)]
            if max(load) <= 1 + EPS and max(load) < score - EPS:
                best, score = (cpu, load), max(load)
        if best is None:
            raise PlacementError(f"Cannot place {task.name}")
        cpu, loads_for_cpu = best
        loads[cpu] = loads_for_cpu
        groups[cpu].append(task)
    return groups, loads


def simulate(tasks, cores=1, end=20):
    groups, loads = partition(tasks, cores)
    if type(end) is not int or not 1 <= end <= 10000:
        raise ValueError("Invalid horizon")
    if sum((end+t.period-1)//t.period for t in tasks) > 20000:
        raise ValueError("Too many releases")
    # Include dropped tasks: the system cycle is independent of the current mode.
    hyperperiod = lcm(*(task.period for task in tasks))
    next_reset = hyperperiod
    now, mode = 0, 0
    ready, jobs, events, spans = [], [], [], []

    def record(job, action):
        events.append((now, job.core, job.name, action, MODES[mode], job.used, job.need))
        if action in ("done", "miss", "drop", "skip"):
            job.status = action

    while True:
        # 1. Completion exactly at the deadline is on time.
        for job in ready:
            if job.need - job.used <= EPS:
                record(job, "done")
            elif job.deadline <= now + EPS:
                record(job, "miss")
        ready = [j for j in ready if j.status == "pending"]

        # 2. Only unfinished jobs can overrun. Simultaneous HC wins globally.
        causes = [j for j in ready if j.used + EPS >= j.task.budgets[mode]]
        if causes:
            cause = min(causes, key=lambda j: LEVELS.index(j.task.level))
            mode = 2 if cause.task.level == "HC" else 1
            record(cause, "switch")
            for job in ready:
                if not job.task.allowed(mode):
                    record(job, "drop")
            ready = [j for j in ready if j.status == "pending"]
        if now >= end - EPS:
            break

        # D=T, so jobs from the previous cycle have all finished or expired.
        # Reset globally before the new synchronous releases, never on idle.
        if now >= next_reset - EPS:
            if mode:
                mode = 0
                events.append((next_reset, "—", "system", "reset", "LO", 0, 0))
            next_reset += hyperperiod

        # 3. Periodic releases occur after mode changes at the same instant.
        boundary = min(end, next_reset)
        for cpu, group in enumerate(groups):
            for task in group:
                k = int((now + EPS) // task.period)
                boundary = min(boundary, (k+1)*task.period)
                if abs(now - k*task.period) <= EPS:
                    job = Job(task, cpu, k+1)
                    jobs.append(job)
                    if task.allowed(mode):
                        ready.append(job)
                        record(job, "release")
                    else:
                        record(job, "skip")

        # 4. EDF sees deadlines, never future processing requirements.
        running = []
        for cpu in range(cores):
            local = [j for j in ready if j.core == cpu]
            if local:
                running.append(min(local, key=lambda j: (j.deadline, j.name)))

        # 5. Advance all cores together. Waiting does not increase job.used.
        for job in running:
            limit = min(job.need, job.task.budgets[mode])
            boundary = min(boundary, now + limit - job.used)
        if boundary <= now:
            raise ArithmeticError("Event time did not advance")
        for job in running:
            spans.append((now, boundary, job.core, job.name, MODES[mode], job.used))
            job.used += boundary - now
        now = boundary
    return groups, loads, jobs, events, spans
