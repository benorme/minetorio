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
    run_from(seed, st, ticks, false)
}

/// With `crowded`, lanes start out with items at random distances, also below
/// `SPACING` and in places nothing could be inserted.
fn run_from(seed: u64, st: &Style, ticks: u32, crowded: bool) -> usize {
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
            m.lines[l].items.remove(k);
            for net in &mut nets {
                let at = net.locate(LineId(l as u32), p);
                let hit = net.peek(at.seg, at.pos, at.pos).expect("item is there");
                assert_eq!((hit.pos, hit.payload.0), (at.pos, what));
                assert_eq!(net.take(at.seg, hit.index), Some(hit.payload));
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
        run_from(seed, &st, 400, true);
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
                let _ = self.net.link(l, Some((to, 0)));
            } else {
                let _ = self.net.link(l, None);
            }
            self.items -= self.net.commit().len() as u32;
        }
        self.woken.extend(self.net.tick());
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
