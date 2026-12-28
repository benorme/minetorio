mod common;
use common::*;
use tp_base::{Hasher64, Reader, Rng, Snapshot, StateHash, Writer};
use tp_belt::*;

fn hash(n: &BeltNet) -> u64 {
    let mut h = Hasher64::default();
    n.state_hash(&mut h);
    h.finish()
}

fn compare(m: &Model, nets: &[BeltNet], what: &str) {
    let (want, hands) = (m.dump(), m.hands());
    for (i, net) in nets.iter().enumerate() {
        let got = dump_net(m, net);
        if got != want {
            let d = want.iter().zip(&got).find(|(a, b)| a != b);
            let lines: Vec<String> = m.lines.iter().enumerate()
                .map(|(i, l)| format!("{i}: len {} speed {} {:?} cut {} {:?} seg {:?}", l.len, l.speed, l.to, l.cut, l.items, net.locate(LineId(i as u32), 0)))
                .collect();
            panic!("{what}, net {i}: {} vs {} items, first difference {d:?}\n{}", want.len(), got.len(), lines.join("\n"));
        }
        assert_eq!(hands_net(net), hands, "{what}, net {i}: hands");
    }
}

/// Random inserts and removals on the model and nets of three different
/// segment caps, comparing every item's place and movement every tick.
fn run(seed: u64, st: &Style, ticks: u32) -> usize {
    run_from(seed, st, ticks, false, 0)
}

/// With `crowded`, lanes start out with items at random distances, also below
/// `SPACING` and in places nothing could be inserted. A line is held or let go
/// in `holds` per cent of the ticks.
fn run_from(seed: u64, st: &Style, ticks: u32, crowded: bool, holds: u32) -> usize {
    let mut r = Rng::new(seed);
    let mut m = random_layout(&mut r, st);
    let mut nets = [build(&m, 1), build(&m, 512), build(&m, 8192)];
    let mut serial = 0;
    if crowded {
        for l in 0..m.lines.len() {
            let most = [1, 12, 40, 64, 90][r.below(5) as usize];
            let mut p = m.lines[l].len - r.below(100) as i32;
            while p >= 0 && r.below(12) > 0 {
                serial += 1;
                m.lines[l].items.push((p, payload(serial).0, 0));
                for net in &mut nets {
                    net.seed_item(LineId(l as u32), p as u16, payload(serial)).unwrap();
                }
                p -= r.below(most) as i32;
            }
        }
        for net in &mut nets {
            assert!(net.commit().is_empty(), "seed {seed}");
        }
        compare(&m, &nets, &format!("seed {seed} crowded start"));
    }
    let mut peak = 0;
    for t in 0..ticks {
        // Phases of filling, idling and draining, so lanes jam and run dry.
        let (ins, outs) = [(6, 0), (3, 1), (0, 0), (1, 5)][(t / 97 % 4) as usize];
        for _ in 0..r.below(ins + 1) {
            let l = r.below(st.lines) as usize;
            let p = r.below(m.lines[l].len as u32 + 1) as i32;
            serial += 1;
            let ok = m.insert(l, p, payload(serial).0);
            for net in &mut nets {
                let at = net.locate(LineId(l as u32), p);
                assert_eq!(net.try_insert(at.seg, at.pos, payload(serial)), ok, "seed {seed} tick {t} insert {l}@{p}");
            }
        }
        for _ in 0..r.below(outs + 1) {
            let l = r.below(st.lines) as usize;
            if m.lines[l].items.is_empty() {
                continue;
            }
            let k = r.below(m.lines[l].items.len() as u32) as usize;
            // Of several items in one place, `peek` finds the front one.
            let k = m.lines[l].items.iter().position(|i| i.0 == m.lines[l].items[k].0).unwrap();
            let (p, what, _) = m.lines[l].items[k];
            if p == 0 {
                continue; // may count to either line
            }
            m.take(l, k);
            for net in &mut nets {
                let at = net.locate(LineId(l as u32), p);
                let hit = net.peek(at.seg, at.pos, at.pos).expect("item is there");
                assert_eq!((hit.pos, hit.payload.0), (at.pos, what));
                assert_eq!(net.take(at.seg, hit.index), Some(hit.payload));
            }
        }
        if holds > 0 && r.below(100) < holds {
            let l = r.below(st.lines);
            let hold = r.below(3) == 0;
            m.hold(l as usize, hold);
            for net in &mut nets {
                let v = net.version();
                net.set_hold(LineId(l), hold).unwrap();
                assert_eq!((net.is_held(LineId(l)), net.version()), (hold, v));
            }
        }
        m.tick();
        for net in &mut nets {
            net.tick();
        }
        compare(&m, &nets, &format!("seed {seed} tick {t}"));
        peak = peak.max(m.dump().len());
    }
    peak
}

#[test]
fn chains_and_side_entries() {
    for seed in 0..60 {
        run(seed, &Style { lines: 14, splits: 0, loops: 0, short: seed % 2 == 0, one_speed: seed % 3 > 0 }, 3000);
    }
}

#[test]
fn splitters() {
    for seed in 100..160 {
        run(seed, &Style { lines: 20, splits: 5, loops: 0, short: seed % 2 == 0, one_speed: seed % 3 > 0 }, 3000);
    }
}

#[test]
fn loops() {
    for seed in 200..260 {
        run(seed, &Style { lines: 12, splits: 0, loops: 60, short: seed % 2 == 0, one_speed: seed % 3 > 0 }, 3000);
    }
}

#[test]
fn loops_with_splitters() {
    for seed in 300..380 {
        run(seed, &Style { lines: 20, splits: 5, loops: 50, short: seed % 2 == 0, one_speed: seed % 3 > 0 }, 3000);
    }
}

#[test]
fn crowded_lanes_open_up() {
    for seed in 5000..6500 {
        let mut r = Rng::new(seed ^ 0x77);
        let st = Style {
            lines: 5 + r.below(12), splits: r.below(3), loops: [0, 30, 100][r.below(3) as usize],
            short: r.below(2) == 0, one_speed: r.below(2) == 0,
        };
        run_from(seed, &st, 400, true, 0);
    }
}

#[test]
fn held_lines_stand_still_and_block() {
    for seed in 7000..9000 {
        let mut r = Rng::new(seed ^ 0x99);
        let st = Style {
            lines: 5 + r.below(12), splits: r.below(4), loops: [0, 30, 100][r.below(3) as usize],
            short: r.below(2) == 0, one_speed: r.below(2) == 0,
        };
        run_from(seed, &st, 500, seed % 4 == 0, 8);
    }
}

#[test]
fn many_small_layouts() {
    for seed in 1000..3000 {
        let mut r = Rng::new(seed ^ 0x55);
        let st = Style {
            lines: 5 + r.below(9), splits: r.below(3), loops: [0, 30, 100][r.below(3) as usize],
            short: r.below(2) == 0, one_speed: r.below(2) == 0,
        };
        run(seed, &st, 300);
    }
}

/// Feeds a net random edits, items and waiters. Same seed, same everything.
struct Script {
    r: Rng,
    net: BeltNet,
    lines: u32,
    woken: Vec<u32>,
    items: u32,
}

impl Script {
    fn new(seed: u64) -> Self {
        let mut r = Rng::new(seed);
        let st = Style { lines: 24, splits: 5, loops: 40, short: true, one_speed: false };
        let m = random_layout(&mut r, &st);
        Script { r, net: build(&m, 2048), lines: 24, woken: vec![], items: 0 }
    }
    fn tick(&mut self, t: u32) {
        for _ in 0..3 {
            let l = LineId(self.r.below(self.lines));
            let p = self.r.below(self.net.line_desc(l).len as u32 + 1) as i32;
            let at = self.net.locate(l, p);
            if self.r.below(20) == 0 {
                self.net.set_hold(l, self.r.below(2) == 0).unwrap();
            }
            match self.r.below(5) {
                0 | 1 => {
                    self.items += self.net.try_insert(at.seg, at.pos, payload(t)) as u32;
                }
                2 => {
                    if let Some(h) = self.net.peek(at.seg, at.pos - 40, at.pos + 40) {
                        self.net.take(at.seg, h.index).unwrap();
                        self.items -= 1;
                    }
                }
                3 => {
                    self.net.wait(at.seg, WaitKind::Space { pos: at.pos }, t);
                }
                _ => {
                    self.net.wait(at.seg, WaitKind::Item { lo: at.pos - 30, hi: at.pos + 30 }, t);
                }
            }
        }
        if self.r.below(60) == 0 {
            let l = LineId(self.r.below(self.lines));
            let to = LineId(self.r.below(self.lines));
            if self.r.below(2) == 0 {
                if self.net.line_desc(l).len >= 63 {
                    self.net.watch(&[l], t).unwrap();
                }
                self.net.unwatch(WatchId(self.r.below(6)));
            }
            if self.r.below(2) == 0 {
                let _ = self.net.link(l, Some((to, 0)));
            } else {
                let _ = self.net.link(l, None);
            }
            self.items -= self.net.commit().len() as u32;
        }
        self.woken.extend(self.net.tick());
        self.woken.extend(self.net.changed());
        self.woken.extend(self.net.arrived().iter().map(|a| a.1 .0));
        assert_eq!(self.net.stats().items, self.items, "items lost or made");
    }
}

#[test]
fn replay_gives_the_same_checksums() {
    for seed in 0..20 {
        let (mut a, mut b) = (Script::new(seed), Script::new(seed));
        for t in 0..2000 {
            a.tick(t);
            b.tick(t);
            assert_eq!(hash(&a.net), hash(&b.net));
        }
        assert_eq!(a.woken, b.woken);
        assert!(!a.woken.is_empty());
    }
}

#[test]
fn round_trip_continues_identically() {
    for seed in 0..200 {
        let mut a = Script::new(seed);
        for t in 0..500 + seed as u32 * 13 {
            a.tick(t);
        }
        let mut w = Writer::default();
        a.net.save(&mut w);
        let mut r = Reader::new(&w.buf);
        let net = BeltNet::load(&mut r).unwrap();
        assert!(r.is_done());
        assert_eq!(hash(&net), hash(&a.net));
        let mut again = Writer::default();
        net.save(&mut again);
        assert!(again.buf == w.buf, "saving a loaded net gives the same bytes");
        let mut b = Script { r: a.r.clone(), net, lines: a.lines, woken: a.woken.clone(), items: a.items };
        for t in 5000..6500 {
            a.tick(t);
            b.tick(t);
            assert_eq!(hash(&a.net), hash(&b.net), "seed {seed} tick {t}");
            assert_eq!(a.woken, b.woken, "seed {seed} tick {t}");
        }
    }
}

#[test]
fn damaged_snapshots_do_not_panic() {
    let mut a = Script::new(3);
    for t in 0..300 {
        a.tick(t);
    }
    let mut w = Writer::default();
    a.net.save(&mut w);
    for cut in (0..w.buf.len()).step_by(7) {
        assert!(BeltNet::load(&mut Reader::new(&w.buf[..cut])).is_err());
    }
}

/// Every waiter fires on the first tick at whose end its condition holds.
#[test]
fn waiters_fire_exactly_on_time() {
    for seed in 0..200 {
        let mut r = Rng::new(seed);
        let st = Style { lines: 14, splits: 2 + seed as u32 % 3, loops: 30, short: true, one_speed: false };
        let m = random_layout(&mut r, &st);
        let mut net = build(&m, 1024);
        let mut open: Vec<(u32, Loc, bool)> = vec![];
        let mut fired = 0;
        for t in 0..2000u32 {
            let l = LineId(r.below(st.lines));
            let at = net.locate(l, r.below(net.line_desc(l).len as u32 + 1) as i32);
            let holds = |net: &BeltNet, at: Loc, space: bool| {
                if space { net.find_space(at.seg, at.pos, at.pos).is_some() } else { net.peek(at.seg, at.pos - 30, at.pos + 30).is_some() }
            };
            match r.below(4) {
                0 | 1 => {
                    net.try_insert(at.seg, at.pos, payload(t));
                }
                2 if t % 300 > 200 => {
                    if let Some(h) = net.peek(at.seg, at.pos - 60, at.pos + 60) {
                        net.take(at.seg, h.index);
                    }
                }
                _ => {
                    let space = r.below(2) == 0;
                    let kind = if space { WaitKind::Space { pos: at.pos } } else { WaitKind::Item { lo: at.pos - 30, hi: at.pos + 30 } };
                    let was = holds(&net, at, space);
                    assert_eq!(net.wait(at.seg, kind, t), !was);
                    if !was {
                        open.push((t, at, space));
                    }
                }
            }
            let mut woken = net.tick().to_vec();
            woken.sort();
            let mut want: Vec<u32> = open.iter().filter(|(_, at, s)| holds(&net, *at, *s)).map(|o| o.0).collect();
            want.sort();
            assert_eq!(woken, want, "seed {seed} tick {t}");
            fired += woken.len();
            open.retain(|o| !woken.contains(&o.0));
        }
        assert!(fired > 20);
    }
}

/// The same for those that wait to leave an item where it fits, on lanes that
/// are crowded, lined up, held and let go: no bound on when room can come may be
/// too late, and nobody is woken for nothing.
#[test]
fn gap_waiters_fire_exactly_on_time() {
    let mut fired = 0;
    for seed in 0..240 {
        let mut r = Rng::new(seed);
        let st = Style { lines: 12, splits: seed as u32 % 3, loops: 20 * (seed as u32 % 2), short: seed % 4 == 0, one_speed: seed % 3 > 0 };
        let m = random_layout(&mut r, &st);
        let mut net = build(&m, [1024, 8192, 1][seed as usize % 3]);
        let mut open: Vec<(u32, Loc, i32)> = vec![];
        let mut held: Option<LineId> = None;
        for t in 0..1500u32 {
            // Some stretches of time are left to the lanes alone.
            let calm = t / 100 % 3 == 2;
            for _ in 0..4 {
                let l = LineId(r.below(st.lines));
                let at = net.locate(l, r.below(net.line_desc(l).len as u32 + 1) as i32);
                match r.below(8) {
                    0..=2 if !calm => {
                        net.drop_near(at.seg, at.pos, 0, payload(t));
                    }
                    3 if !calm || t % 7 == 0 => {
                        if let Some(h) = net.peek(at.seg, at.pos - 100, at.pos + 100) {
                            net.take(at.seg, h.index);
                        }
                    }
                    4 if t % 50 == 0 => match held.take() {
                        Some(h) => net.set_hold(h, false).unwrap(),
                        None => {
                            net.set_hold(l, true).unwrap();
                            held = Some(l);
                        }
                    },
                    _ if open.len() < 40 => {
                        let floor = if r.below(3) == 0 { (at.pos - 20).max(0) } else { 0 };
                        let was = net.has_gap(at.seg, at.pos, floor);
                        assert_eq!(net.wait(at.seg, WaitKind::Gap { pos: at.pos, floor }, t * 4 + open.len() as u32 % 4), !was);
                        if !was {
                            open.push((t * 4 + open.len() as u32 % 4, at, floor));
                        }
                    }
                    _ => {}
                }
            }
            let mut woken = net.tick().to_vec();
            woken.sort();
            let mut want: Vec<u32> = open.iter().filter(|(_, at, f)| net.has_gap(at.seg, at.pos, *f)).map(|o| o.0).collect();
            want.sort();
            assert_eq!(woken, want, "seed {seed} tick {t}");
            fired += woken.len();
            open.retain(|o| !woken.contains(&o.0));
        }
    }
    assert!(fired > 5_000, "{fired}");
}

/// A `Moved` waiter fires on the first tick an item goes past its position,
/// never late, and without takes or side entries never for nothing.
#[test]
fn moved_waiters_fire_when_something_passes() {
    for seed in 0..80 {
        let mut r = Rng::new(seed);
        let st = Style { lines: 14, splits: seed as u32 / 2 % 2 * 2, loops: 30 * (seed % 2) as u32, short: true, one_speed: false };
        let m = random_layout(&mut r, &st);
        let sides = !m.splits.is_empty() || m.lines.iter().any(|l| matches!(l.to, To::Line(_, e) if e > 0)) || seed % 2 == 1;
        let mut net = build(&m, 1024);
        let mut open: Vec<(u32, Loc)> = vec![];
        let (mut serial, mut fired) = (0, 0);
        let at_or_behind = |net: &BeltNet, at: &Loc| net.items(at.seg, 0, at.pos).map(|i| i.payload.0).collect::<Vec<_>>();
        for t in 0..2000u32 {
            let l = LineId(r.below(st.lines));
            let at = net.locate(l, r.below(net.line_desc(l).len as u32 + 1) as i32);
            if r.below(2) == 0 {
                // Every item is told apart.
                serial += net.try_insert(at.seg, at.pos, Payload(serial)) as u32;
            } else {
                assert!(net.wait(at.seg, WaitKind::Moved { pos: at.pos }, t));
                open.push((t, at));
            }
            let before: Vec<Vec<u32>> = open.iter().map(|o| at_or_behind(&net, &o.1)).collect();
            let beyond = |net: &BeltNet, at: &Loc| net.items(at.seg, at.pos + 1, i32::MAX).map(|i| i.payload.0).collect::<Vec<_>>();
            let ahead: Vec<Vec<u32>> = open.iter().map(|o| beyond(&net, &o.1)).collect();
            let woken = net.tick().to_vec();
            for ((o, was), had) in open.iter().zip(before).zip(ahead) {
                let now = at_or_behind(&net, &o.1);
                // Gone from behind it, or come in from upstream and past it at
                // once. What joins beyond it from the side or
                // out of a splitter did not pass.
                let came = !sides && beyond(&net, &o.1).iter().any(|p| !had.contains(p));
                let passed = was.iter().any(|p| !now.contains(p)) || came;
                let woke = woken.contains(&o.0);
                assert!(woke || !passed, "seed {seed} tick {t}: missed at {:?}", o.1);
                assert!(sides || passed || !woke, "seed {seed} tick {t}: woke for nothing at {:?}", o.1);
            }
            fired += woken.len();
            open.retain(|o| !woken.contains(&o.0));
        }
        assert!(fired > 20, "seed {seed}: {fired}");
    }
}

/// Subscriptions report exactly the changes in what is on their lines, name the
/// arrivals, and do not disturb anything.
#[test]
fn watches_report_every_change_and_nothing_else() {
    for seed in 0..300u64 {
        let mut r = Rng::new(seed);
        let st = Style { lines: 16, splits: r.below(4), loops: [0, 40][seed as usize % 2], short: false, one_speed: seed % 3 > 0 };
        let m = random_layout(&mut r, &st);
        let (mut net, mut plain) = (build(&m, 2048), build(&m, 2048));
        // Single lines, runs, and any old set, overlapping.
        let mut sets: Vec<(WatchId, Vec<LineId>)> = vec![];
        for k in 0..6 {
            let mut lines = vec![];
            let l = LineId(r.below(st.lines));
            match k % 3 {
                0 => lines.push(l),
                1 => net.run_of(l, &mut lines),
                _ => lines.extend((0..4).map(|_| LineId(r.below(st.lines)))),
            }
            sets.push((net.watch(&lines, 100 + k).unwrap(), lines));
        }
        // The one without subscriptions commits edits of the same lines at the
        // same times: any edit may move the cut of a loop it is connected to.
        let edit = |n: &mut BeltNet, lines: &[LineId]| {
            let w = n.watch(lines, 0).unwrap();
            n.unwatch(w);
            n.commit();
        };
        net.commit();
        edit(&mut plain, &sets.iter().flat_map(|s| s.1.clone()).collect::<Vec<_>>());
        let on = |net: &BeltNet, lines: &[LineId]| -> Vec<u32> {
            let mut v: Vec<u32> = net.held_items().filter(|h| lines.contains(&h.0)).map(|h| h.1 .0).collect();
            for seg in net.segments() {
                v.extend(net.items(seg, 0, i32::MAX).filter(|i| lines.contains(&net.line_at(Loc { seg, pos: i.pos }).0)).map(|i| i.payload.0));
            }
            v.sort();
            v
        };
        let mut before: Vec<Vec<u32>> = sets.iter().map(|_| vec![]).collect();
        let (mut serial, mut fired) = (0, 0);
        for t in 0..800u32 {
            if t == 400 {
                net.unwatch(sets[0].0);
                net.commit();
                edit(&mut plain, &sets[0].1);
                sets.remove(0);
                before.remove(0);
            }
            // One change by machine a tick at most, so none cancels another.
            let l = LineId(r.below(st.lines));
            let p = r.below(net.line_desc(l).len as u32 + 1) as i32;
            let put = serial;
            if r.below(3) > 0 || t % 300 > 250 {
                let ok = [&mut net, &mut plain].map(|n| {
                    let at = n.locate(l, p);
                    if t % 300 > 250 {
                        // Within the line: how far its segment goes on differs.
                        let (lo, hi) = ((p - 20).max(1), (p + 20).min(n.line_desc(l).len as i32));
                        n.peek(at.seg, at.pos - p + lo, at.pos - p + hi).and_then(|h| n.take(at.seg, h.index))
                    } else {
                        n.try_insert(at.seg, at.pos, Payload(serial)).then_some(Payload(serial))
                    }
                });
                assert_eq!(ok[0], ok[1], "seed {seed} tick {t}");
                serial += 1;
            }
            net.tick();
            plain.tick();
            let mut arrived = net.arrived().to_vec();
            for ((id, lines), was) in sets.iter().zip(&mut before) {
                let now = on(&net, lines);
                let token = net.watch_token(*id).unwrap();
                // Put down at the end of a line it may be gone again already.
                let gone = arrived.contains(&(token, Payload(put))) && !now.contains(&put);
                assert_eq!(net.changed().iter().filter(|c| **c == token).count(), (now != *was || gone) as usize, "seed {seed} tick {t} {lines:?}: {was:?} {now:?}");
                let mut new: Vec<u32> = arrived.iter().filter(|a| a.0 == token && !(gone && a.1 .0 == put)).map(|a| a.1 .0).collect();
                new.sort();
                assert_eq!(new, now.iter().copied().filter(|p| !was.contains(p)).collect::<Vec<_>>(), "seed {seed} tick {t}");
                arrived.retain(|a| a.0 != token);
                fired += (now != *was) as u32;
                *was = now;
            }
            assert!(arrived.is_empty());
            assert_eq!(dump_net(&m, &net), dump_net(&m, &plain), "seed {seed} tick {t}: watching changed the motion");
        }
        assert!(fired > 5, "seed {seed}");
    }
}
