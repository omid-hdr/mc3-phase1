"""Repeatable UUniFast-Discard generator and paired experiments."""
from dataclasses import replace
from collections import Counter
from scheduler import Task, PlacementError, simulate


def generate(n, total, hc, mc, seed):
    if not (1 <= n <= 100 and 0 < total < n and hc >= 0 and mc >= 0 and hc+mc <= 1):
        raise ValueError("Invalid generation parameters")

    def uniform():
        # Same 32-bit recurrence as the original browser demo for paired tests.
        nonlocal seed
        seed = (1664525*seed + 1013904223) % (2**32)
        return (seed + 0.5) / 2**32

    for _ in range(10000):
        left, shares = total, []
        for k in range(n-1, 0, -1):
            remainder = left * uniform() ** (1/k)
            shares.append(left - remainder)
            left = remainder
        shares.append(left)
        if min(shares) >= 1e-7 and max(shares) <= 1:
            break
    else:
        raise ValueError("No valid utilization vector")
    tasks = []
    for i, share in enumerate(shares, 1):
        period = 5*(1+int(uniform()*20))
        p = uniform()
        level = "HC" if p < hc else "MC" if p < hc+mc else "LC"
        lo = share * period
        budgets = (lo, min(period, lo*1.3), min(period, lo*1.6))
        tasks.append(Task(f"T{i}", level, period, budgets, (lo,)))
    return tasks


def stress(tasks):
    # Odd jobs request the largest permitted budget. Even jobs use LO.
    index = {"HC": 2, "MC": 1, "LC": 0}
    return [replace(t, demand=(t.budgets[index[t.level]], t.budgets[0])) for t in tasks]


def experiment():
    keys = "accepted done missHC missMC missLC drop skip pending".split()
    yield "U,scenario," + ",".join(keys)
    for u in (0.8, 1.2, 1.6):
        for case in ("normal", "stress"):
            counts = Counter()
            for seed in range(1, 101):
                tasks = generate(10, u, .3, .3, seed)
                try:
                    jobs = simulate(stress(tasks) if case == "stress" else tasks, 2, 200)[2]
                except PlacementError:
                    continue
                counts["accepted"] += 1
                for j in jobs:
                    counts[j.status + j.task.level if j.status == "miss" else j.status] += 1
            yield f"{u},{case}," + ",".join(str(counts[k]) for k in keys)


if __name__ == "__main__":
    print("\n".join(experiment()))
