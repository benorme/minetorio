//! Recomputes everything derived or reserved from first principles, for tests.

use crate::*;
use std::collections::BTreeMap;

impl Logi {
    /// Panics if any count, reservation, index or queue is wrong. Call it with
    /// an idle outbox, after a tick.
    #[doc(hidden)]
    pub fn audit(&self) {
        let mut out: BTreeMap<u32, u32> = BTreeMap::new();
        let mut inc = out.clone();
        let mut job_inc = out.clone();
        let mut claims = out.clone();
        let mut inbound = out.clone();
        let mut counts = vec![[[0u32; 11]; 2]; self.nets.len()];
        let mut free: BTreeMap<(u32, usize), Vec<u32>> = BTreeMap::new();
        for r in 0..self.robots.len() as u32 {
            let rob = &self.robots[r as usize];
            let state = self.state(r);
            if state == State::Dead {
                assert_eq!(self.tasks[r as usize], [Task::NONE; 2]);
                continue;
            }
            let kind = self.kind(r);
            for (i, t) in self.tasks[r as usize].iter().enumerate().filter(|(_, t)| t.is_some()) {
                assert!(i == 0 || !matches!(state, State::Hover | State::Stuck | State::Docked | State::ToDock));
                if t.src != NIL {
                    *out.entry(t.src).or_default() += t.n;
                }
                if t.dst != NIL {
                    *inc.entry(t.dst).or_default() += t.n;
                }
                if t.job != NIL {
                    *job_inc.entry(t.job).or_default() += t.n;
                    assert!(self.jobs[t.job as usize].alive);
                }
                for s in [t.src, t.dst].into_iter().filter(|&s| s != NIL) {
                    assert_eq!(self.points[self.slots[s as usize].point as usize].net, rob.net, "robot {r} works elsewhere");
                }
            }
            assert_eq!(rob.n > 0, rob.phase == Phase::Carry as u8 && self.jobs_key(r) != Some(Key::NONE), "robot {r}");
            match state {
                State::ToDock => *inbound.entry(rob.port).or_default() += 1,
                State::ToCharge | State::Waiting | State::ToPad | State::Charging => *claims.entry(rob.port).or_default() += 1,
                State::Docked => {}
                _ => assert_eq!(rob.port, NIL),
            }
            if rob.port != NIL {
                assert_eq!(self.ports[rob.port as usize].net, rob.net);
            }
            if rob.net != NIL {
                counts[rob.net as usize][kind][state as usize] += 1;
                if rob.free_node != NIL {
                    free.entry((rob.net, kind)).or_default().push(r);
                }
            }
            if self.in_motion(r) || state == State::Working {
                assert!(rob.wake > self.now && rob.end >= rob.wake, "robot {r} {state:?} missed its wake-up");
            }
            if matches!(state, State::Hover | State::Stuck) {
                assert!(rob.in_stuck && self.stuck.contains(&r));
            }
        }

        for (n, net) in self.nets.iter().enumerate() {
            assert_eq!(net.count, counts[n]);
            assert_eq!(net.ports as usize, self.ports.iter().filter(|p| p.alive && p.net == n as u32).count());
            assert_eq!(net.alive, net.ports > 0);
            for kind in 0..2 {
                let mut listed: Vec<u32> = self.near.owners(net.lists + FREE + kind as u32).collect();
                listed.sort_unstable();
                assert_eq!(listed, free.remove(&(n as u32, kind)).unwrap_or_default());
            }
        }

        let mut reserved = vec![0u32; self.points.len()];
        let mut totals: BTreeMap<u32, [u64; 2]> = BTreeMap::new();
        for (s, v) in self.slots.iter().enumerate().filter(|(_, v)| v.point != NIL) {
            assert_eq!(v.out, out.remove(&(s as u32)).unwrap_or(0), "reserved at slot {s}");
            assert_eq!(v.inc, inc.remove(&(s as u32)).unwrap_or(0), "incoming at slot {s}");
            let stack = self.stack(v.key);
            reserved[v.point as usize] += (v.have + v.inc).div_ceil(stack) - v.have.div_ceil(stack);
            let p = &self.points[v.point as usize];
            assert_eq!(v.row != NIL, p.net != NIL);
            assert_eq!(v.supply_node != NIL, p.net != NIL && p.mode != Mode::Requester as u8 && v.have > v.out);
            if v.row != NIL {
                let t = totals.entry(v.row).or_default();
                t[0] += v.counted[0] as u64;
                t[1] += v.counted[1] as u64;
            }
            if v.heap != NIL {
                assert_eq!(self.heaps[v.heap as usize][v.at as usize], (v.seq, s as u32));
            }
        }
        assert!(out.is_empty() && inc.is_empty(), "reservations at dead slots");
        for (r, row) in self.rows.iter().enumerate() {
            assert_eq!([row.supply, row.demand], totals.remove(&(r as u32)).unwrap_or_default());
        }
        for (p, pt) in self.points.iter().enumerate().filter(|(_, p)| p.alive) {
            assert_eq!(pt.reserved, reserved[p]);
            assert_eq!(pt.net, self.net_at(pt.surface, pt.force, pt.pos));
        }
        for (j, job) in self.jobs.iter().enumerate().filter(|(_, j)| j.alive) {
            assert_eq!(job.inc, job_inc.remove(&(j as u32)).unwrap_or(0));
            assert!(job.done + job.inc <= job.need);
        }
        for (p, port) in self.ports.iter().enumerate().filter(|(_, p)| p.alive) {
            assert_eq!(port.claims, claims.remove(&(p as u32)).unwrap_or(0));
            assert_eq!(port.inbound, inbound.remove(&(p as u32)).unwrap_or(0));
            let len = |q: usize| {
                let some = |r: u32| (r != NIL).then_some(r);
                std::iter::successors(some(port.first[q]), |&r| some(self.robots[r as usize].next)).count()
            };
            assert_eq!([len(0) as u32, len(1) as u32], port.docked);
            let on_pads = port.pads.iter().filter(|&&r| r != NIL).count();
            assert!(len(2) == 0 || on_pads == port.pads.len(), "a pad is idle while robots wait");
        }

        // The rule of dispatch.rs: nothing waits for what exists.
        for row in self.rows.iter().filter(|r| self.find_row(r.net, r.key).is_some_and(|i| self.rows[i as usize].heaps == r.heaps)) {
            let ready = self.nets[row.net as usize].ready;
            let supply = |b: bool| {
                rules::PICK_ORDER.iter().any(|&m| self.near.len(row.lists + m as u32) > 0 && (b || m != Mode::Buffer))
            };
            for (wait, met, kind) in [(WAIT_NO_BUFFER, supply(false), 0), (WAIT_BUFFER, supply(true), 0), (WAIT_JOB, supply(true), 1)] {
                if let (Some(oldest), true) = (self.heaps[(row.heaps + wait) as usize].first(), met) {
                    let older = self.heaps[(ready + kind) as usize].iter().any(|e| e.0 < oldest.0);
                    assert!(older, "an order waits for an item in stock");
                }
            }
        }
    }

    /// The item of the job a robot is visiting, if it is.
    fn jobs_key(&self, r: u32) -> Option<Key> {
        let t = self.tasks[r as usize][0];
        (t.kind == 2).then(|| if self.state(r) == State::Working { Key::NONE } else { self.jobs[t.job as usize].key })
    }
}
