import unittest
from dataclasses import replace
from analysis_runs import misses, sweep
from demo import read_tasks, ROOT, render
from scheduler import partition, simulate, PlacementError
from workload import generate, experiment

H,M,L = read_tasks(ROOT/"input.txt")


def changes(tasks, cores=1):
    return [(e[0],e[4]) for e in simulate(tasks,cores)[3] if e[3]=="switch"]


class Tests(unittest.TestCase):
    def test_global_reset_before_release(self):
        result = simulate([H,M,L], 2, 41)
        events = result[3]
        self.assertEqual([e[0] for e in events if e[3]=="reset"], [20,40])
        at20 = [e for e in events if e[0]==20]
        self.assertEqual([e[3] for e in at20], ["reset","release","release","release"])
        self.assertTrue(all(e[4]=="LO" for e in at20))

    def test_mid_recovery(self):
        events = simulate([M,L],1,21)[3]
        self.assertEqual([(e[0],e[4]) for e in events if e[3] in ("reset","switch")],
                         [(1,"MID"),(20,"LO"),(21,"MID")])

    def test_lcm_not_longest_period(self):
        events = simulate([H,replace(L,period=15)],1,31)[3]
        self.assertEqual([e[0] for e in events if e[3]=="reset"],[30])
        self.assertTrue(any(e[0]==15 and e[3]=="skip" for e in events))

    def test_new_jobs_after_reset(self):
        ts = [replace(H,demand=(5,5,2,2)),replace(M,demand=(2,1,1,1,1,1,1,1)),L]
        _,_,jobs,events,_ = simulate(ts,1,40)
        self.assertEqual([e[0] for e in events if e[3]=="switch"],[1,5])
        self.assertEqual([j.status for j in jobs if j.task==L],["drop","done"])

    def test_end_is_exclusive(self):
        self.assertFalse(any(e[3]=="reset" for e in simulate([H,M,L],1,20)[3]))

    def test_miss_mode_at_deadline(self):
        tasks = [replace(H,budgets=(1,1,9),demand=(9,)),replace(M,budgets=(2,2,2))]
        self.assertEqual(misses(simulate(tasks, 1, 10)), {("HC","HI"): 1})

    def test_sensitivity(self):
        self.assertEqual(list(sweep()), (ROOT/"by_mode.csv").read_text().splitlines())

    def test_cpu_accounting(self):
        for seed in range(1, 51):
            tasks = generate(8, 1, .3, .3, seed)
            _, _, jobs, _, spans = simulate(tasks, 3, 200)
            last = [0, 0, 0]
            for start, stop, cpu, *_ in spans:
                self.assertGreaterEqual(start, last[cpu])
                self.assertGreater(stop, start)
                last[cpu] = stop
            for job in jobs:
                spent = sum(b-a for a,b,_,name,_,_ in spans if name == job.name)
                self.assertAlmostEqual(spent, job.used)
                if job.deadline <= 200:
                    self.assertEqual(job.status, "done")

    def test_clock(self):
        self.assertEqual(changes([H,M,L]), [(1,"MID"),(5,"HI")])

    def test_waiting(self):
        spans = simulate([H,M,L])[4]
        self.assertEqual(spans[2], (2,5,0,"H#1","MID",0))
        self.assertEqual(spans[3], (5,7,0,"H#1","HI",3))

    def test_exact_finish(self):
        self.assertEqual(changes([replace(M,demand=(1,)),H,L]), [(3,"HI")])

    def test_drop_skip(self):
        jobs = simulate([H,M,L])[2]
        self.assertEqual([j.status for j in jobs], ["done","done","drop","skip","done","skip","skip"])

    def test_simultaneous(self):
        self.assertEqual(changes([H,replace(M,budgets=(2,3,3),demand=(3,))],2),[(2,"HI"),(12,"HI")])

    def test_shared_mode(self):
        jobs = simulate([H,replace(M,budgets=(3,4,4),demand=(4,))],2)[2]
        self.assertEqual((jobs[1].status,jobs[1].used),("drop",2))

    def test_preemption(self):
        tasks = [replace(L,budgets=(10,10,10),demand=(10,)),replace(M,demand=(1,))]
        self.assertEqual([s[3] for s in simulate(tasks,1,10)[4]],["M#1","L#1","M#2","L#1"])

    def test_boundary(self):
        job = simulate([replace(H,budgets=(10,10,10),demand=(10,))],1,10)[2][0]
        self.assertEqual(job.status,"done")

    def test_miss(self):
        jobs = simulate([replace(H,budgets=(1,1,9),demand=(9,)),replace(M,budgets=(2,2,2))])[2]
        self.assertEqual((jobs[0].status,jobs[0].used),("miss",8))

    def test_placement(self):
        self.assertEqual(partition([M,H],2)[0],[[H],[M]])
        self.assertEqual(partition([L,H,M],1)[0],[[H,M,L]])

    def test_reject(self):
        for t in [replace(L,budgets=(18,18,18)),replace(M,budgets=(1,4,4)),replace(H,name="B",budgets=(2,3,6))]:
            with self.assertRaises(PlacementError):
                partition([H,t],1)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            partition([H,H],1)
        with self.assertRaises(ValueError):
            replace(L,demand=(4,))

    def test_generation(self):
        for seed in range(100):
            ts = generate(10,1.2,.3,.3,seed)
            self.assertAlmostEqual(sum(t.budgets[0]/t.period for t in ts),1.2)
            self.assertTrue(all(t.period%5==0 and t.period<=100 for t in ts))

    def test_trace(self):
        html = render(simulate([H,M,L]),20)
        self.assertIn("در زمان 5",html)
        self.assertIn("در زمان 1",html)

    def test_results(self):
        self.assertEqual(list(experiment()),(ROOT/"results.csv").read_text().splitlines())
