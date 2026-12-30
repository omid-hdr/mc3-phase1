"""Reproduce per-mode miss counts and sensitivity to one parameter at a time."""
from collections import Counter
from scheduler import MODES, PlacementError, simulate
from workload import generate, stress


def misses(result):
    # Use the mode at the deadline, before any simultaneous escalation.
    levels = {job.name: job.task.level for job in result[2]}
    return Counter((levels[name], mode)
                   for _, _, name, action, mode, _, _ in result[3]
                   if action == "miss")


def sweep():
    columns = [(level, mode) for level in ("HC", "MC") for mode in MODES]
    yield "U,cores,HCP,MCP,scenario,accepted,zero_miss_sets," + ",".join(
        f"{level}_{mode}" for level, mode in columns)
    configs = [(u, 2, .3, .3) for u in (.8, 1.2, 1.6)]
    configs += [(1.6, 2, h, m) for h, m in ((.1,.3),(.5,.3),(.3,.1),(.3,.5))]
    configs += [(1.6, cores, .3, .3) for cores in (3, 4)]
    for u, cores, h, m in configs:
        for case in ("normal", "stress"):
            accepted = zero = 0
            counts = Counter()
            for seed in range(1, 101):
                ts = generate(10, u, h, m, seed)
                try:
                    result = simulate(stress(ts) if case == "stress" else ts, cores, 200)
                except PlacementError:
                    continue
                accepted += 1
                counts.update(misses(result))
                zero += int(all(j.status != "miss" for j in result[2]))
            values = [u, cores, h, m, case, accepted, zero, *[counts[k] for k in columns]]
            yield ",".join(map(str, values))


if __name__ == "__main__":
    print("\n".join(sweep()))
