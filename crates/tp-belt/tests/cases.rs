//! Specific situations, spelled out.
mod common;
use common::payload;
use tp_base::{Dir, EntityId, Hasher64, Reader, Rng, Snapshot, StateHash, SurfaceId, Writer};
use tp_belt::*;

fn chain(net: &mut BeltNet, n: u32, len: u16, speed: u8, ring: bool) -> Vec<LineId> {
    let v: Vec<LineId> = (0..n)
        .map(|i| net.add_line(LineDesc { owner: EntityId(net.stats().lines + 1000 * i), index: 0, speed, len }).unwrap())
        .collect();
    for w in v.windows(2) {
        net.link(w[0], Some((w[1], 0))).unwrap();
    }
    if ring {
        net.link(v[n as usize - 1], Some((v[0], 0))).unwrap();
    }
    net.commit();
    v
}

fn put(net: &mut BeltNet, l: LineId, p: i32, x: u32) -> bool {
    let at = net.locate(l, p);
    net.try_insert(at.seg, at.pos, payload(x))
}

/// Absolute positions along a chain of equal lines, front first.
fn along(net: &BeltNet, lines: &[LineId]) -> Vec<i32> {
    let mut v = vec![];
    let mut base = 0;
    for l in lines {
        let len = net.line_desc(*l).len as i32;
        let at = net.locate(*l, 0);
        let lo = if at.pos == 0 { 0 } else { at.pos + 1 };
        v.extend(net.items(at.seg, lo, at.pos + len).map(|i| base + i.pos - at.pos));
        base += len;
    }
    v.sort_by_key(|p| -p);
    v
}

fn count(net: &BeltNet) -> u32 {
    net.stats().items
}

#[test]
fn compresses_at_a_dead_end_then_sleeps_and_releases() {
    let mut net = BeltNet::with_segment_cap(512);
    let v = chain(&mut net, 6, 256, 8, false);
    let mut x = 0;
    for _ in 0..2000 {
        x += put(&mut net, v[0], 0, x) as u32;
        net.tick();
    }
    let p = along(&net, &v);
    assert_eq!(p[0], 1536);
    assert!(p.windows(2).all(|w| w[0] - w[1] == SPACING));
    assert_eq!(p.len(), 25);
    assert_eq!(net.stats().awake, 0);

    // Taking the front item sets the whole queue moving at once.
    let at = net.locate(v[5], 256);
    let h = net.peek(at.seg, at.pos, at.pos).unwrap();
    net.take(at.seg, h.index);
    net.tick();
    let q = along(&net, &v);
    assert_eq!(q[0], 1536 - 64 + 8);
    assert!(q.windows(2).all(|w| w[0] - w[1] == SPACING));
    for _ in 0..7 {
        net.tick();
    }
    assert_eq!(along(&net, &v), p[..24].to_vec());

    // Extending the belt releases it as well.
    let more = net.add_line(LineDesc { owner: EntityId(9), index: 0, speed: 8, len: 256 }).unwrap();
    net.link(v[5], Some((more, 0))).unwrap();
    assert!(net.commit().is_empty());
    net.tick();
    let r = along(&net, &v);
    assert_eq!(r[0], 1536 - 56);
    assert!(r.windows(2).all(|w| w[0] - w[1] == SPACING));
}

#[test]
fn compressed_lane_crosses_joints_without_gaps() {
    for speed in [8, 16, 24, 32, 7, 63] {
        let mut net = BeltNet::with_segment_cap(300);
        let v = chain(&mut net, 20, 256, speed, false);
        for k in 0..12 {
            assert!(put(&mut net, v[k / 4], (k as i32 % 4) * 64 + 3, k as u32));
        }
        let start = along(&net, &v);
        for t in 1..=(4000 / speed as i32) {
            net.tick();
            let p = along(&net, &v);
            let want: Vec<i32> = start.iter().map(|s| s + t * speed as i32).collect();
            assert_eq!(p, want);
        }
    }
}

#[test]
fn full_loop_rotates() {
    for (n, cap) in [(4, 8192), (4, 1), (40, 512), (40, 2048)] {
        let mut net = BeltNet::with_segment_cap(cap);
        let v = chain(&mut net, n, 256, 16, true);
        for l in &v {
            for k in 0..4 {
                assert!(put(&mut net, *l, k * 64 + 1, k as u32));
            }
        }
        // One more would not fit anywhere.
        assert!(v.iter().all(|l| net.find_space(net.locate(*l, 0).seg, 0, 256).is_none()));
        let at = net.locate(v[0], 1);
        assert_eq!(net.peek(at.seg, at.pos, at.pos).unwrap().payload, payload(0));
        for t in 1..1000 {
            net.tick();
            assert_eq!(count(&net), n * 4);
            assert_eq!(net.held_items().count(), 0, "nothing lingers between ticks");
            let want = 1 + t * 16 % 64;
            let p = along(&net, &v);
            assert_eq!(p.len() as u32, n * 4);
            assert!(p.iter().all(|p| (p - want) % 64 == 0), "tick {t}: {p:?}");
        }
    }
}

/// Loops with a slower stretch, a side entry or a splitter must not freeze
/// however full they get. (Filling the very spot a side entry feeds into does
/// jam it: the target lane has priority there.)
#[test]
fn crammed_loops_keep_moving() {
    for variant in 0..3 {
        let mut net = BeltNet::new();
        let v = chain(&mut net, 12, 256, 16, false);
        match variant {
            0 => {
                net.set_line(v[5], 256, 8).unwrap();
                net.link(v[11], Some((v[0], 0))).unwrap();
            }
            1 => net.link(v[11], Some((v[0], 100))).unwrap(),
            _ => {
                let no = LineId::NONE;
                net.add_splitter([[v[11], no], [no, no]], [[v[0], no], [no, no]], SplitterConfig::NONE).unwrap();
            }
        }
        net.commit();
        let mut x = 0;
        for _ in 0..3000 {
            for l in &v[(variant == 1) as usize..] {
                let at = net.locate(*l, 0);
                if let Some(p) = net.find_space(at.seg, at.pos, at.pos + 256) {
                    assert!(net.try_insert(at.seg, p, payload(x)));
                    x += 1;
                }
            }
            net.tick();
        }
        let n = count(&net);
        // Mark one item and see it come round.
        let at = net.locate(v[3], 0);
        let h = net.peek(at.seg, at.pos, at.pos + 256).unwrap();
        net.take(at.seg, h.index);
        let mark = Payload(0xFF00_1234);
        assert!(net.try_insert(at.seg, h.pos, mark));
        let mut laps = 0;
        let mut away = false;
        for _ in 0..6000 {
            net.tick();
            let here = net.items(at.seg, at.pos, at.pos + 256).any(|i| i.payload == mark);
            laps += (here && away) as u32;
            away = !here;
        }
        assert!(laps >= 3, "variant {variant}: {laps} laps with {n} items");
        assert_eq!(count(&net), n);
    }
}

#[test]
fn side_entry_waits_for_a_clear_window() {
    let mut net = BeltNet::new();
    let main = chain(&mut net, 4, 256, 8, false);
    let side = chain(&mut net, 1, 256, 8, false);
    net.link(side[0], Some((main[1], 100))).unwrap();
    net.commit();
    // A compressed train passes on the main lane; the side item gives way.
    // It spans the entry, or the side item would slip in before it.
    assert!(put(&mut net, main[1], 124, 1) && put(&mut net, main[1], 60, 1));
    for k in 2..4 {
        assert!(put(&mut net, main[0], 380 - k * 64, 1));
    }
    assert!(put(&mut net, side[0], 250, 2));
    let mut entered = None;
    for t in 1..100 {
        net.tick();
        let at = net.locate(main[1], 0);
        let hit = net.items(at.seg, 0, i32::MAX).find(|i| i.payload == payload(2));
        if let (Some(h), None) = (hit, entered) {
            entered = Some(t);
            // The last of the train started at -68 on this line. It has just
            // passed the entry, and the side item falls in right behind it.
            let last = 8 * t - 68;
            assert!(last > 100 && last - 8 <= 100);
            assert_eq!(h.pos - at.pos, last - SPACING);
        }
    }
    assert_eq!(entered, Some(22));
}

fn split(cfg: SplitterConfig) -> (BeltNet, [Vec<LineId>; 4]) {
    let mut net = BeltNet::new();
    let v = [0; 4].map(|_| chain(&mut net, 2, 256, 8, false));
    let no = LineId::NONE;
    net.add_splitter([[v[0][1], no], [v[1][1], no]], [[v[2][0], no], [v[3][0], no]], cfg).unwrap();
    net.commit();
    (net, v)
}

/// Runs with compressed inputs; empties an output's last tile where `drain` says.
fn flow(net: &mut BeltNet, v: &[Vec<LineId>; 4], feed: [bool; 2], drain: [bool; 2], ticks: u32) -> ([u32; 2], [u32; 2], Vec<(usize, Payload)>) {
    let (mut fed, mut out, mut log) = ([0; 2], [0; 2], vec![]);
    for t in 0..ticks {
        for i in 0..2 {
            fed[i] += (feed[i] && put(net, v[i][0], 0, t % 5)) as u32;
            let at = net.locate(v[2 + i][1], 0);
            if let Some(h) = net.peek(at.seg, at.pos + 200, at.pos + 256).filter(|_| drain[i]) {
                net.take(at.seg, h.index);
                out[i] += 1;
                log.push((i, h.payload));
            }
        }
        net.tick();
    }
    (fed, out, log)
}

#[test]
fn splitter_shares_and_honours_settings() {
    let near = |a: u32, b: u32| a.abs_diff(b) <= 30;
    let full = 8000 / 8; // one item per 64/8 ticks

    let (mut net, v) = split(SplitterConfig::NONE);
    let (_, out, _) = flow(&mut net, &v, [true, false], [true, true], 8000);
    assert!(near(out[0], full / 2) && near(out[1], full / 2), "{out:?}");

    // One output blocked: the other takes everything.
    let (mut net, v) = split(SplitterConfig::NONE);
    let (_, out, _) = flow(&mut net, &v, [true, false], [false, true], 8000);
    assert!(out[0] == 0 && near(out[1], full), "{out:?}");

    // Both blocked: all stops, nothing is lost, nobody stays awake.
    let (mut net, v) = split(SplitterConfig::NONE);
    let (fed, _, _) = flow(&mut net, &v, [true, true], [false, false], 3000);
    assert_eq!(count(&net), fed[0] + fed[1]);
    assert_eq!(net.stats().awake, 0);

    // Two inputs into one output: evenly, or by priority.
    let (mut net, v) = split(SplitterConfig::NONE);
    let (fed, _, _) = flow(&mut net, &v, [true, true], [true, false], 8000);
    assert!(near(fed[0], fed[1]), "{fed:?}");
    let (mut net, v) = split(SplitterConfig { in_prio: Some(1), ..SplitterConfig::NONE });
    let (fed, _, _) = flow(&mut net, &v, [true, true], [true, false], 8000);
    assert!(fed[0] < 30 && fed[1] > full - 30, "{fed:?}");

    // Output priority.
    let (mut net, v) = split(SplitterConfig { out_prio: Some(1), ..SplitterConfig::NONE });
    let (_, out, _) = flow(&mut net, &v, [true, false], [true, true], 8000);
    assert!(out[0] == 0 && near(out[1], full), "{out:?}");

    // Filter: item 3 left, everything else right, even when that side is stuck.
    let cfg = SplitterConfig { filter: Some((3, Payload::ITEM_MASK)), out_prio: Some(0), in_prio: None };
    let (mut net, v) = split(cfg);
    let (_, out, log) = flow(&mut net, &v, [true, true], [true, true], 8000);
    assert!(out[0] > 100 && out[1] > 100);
    assert!(log.iter().all(|(o, p)| (*o == 0) == (p.item().0 == 3)));
    let (mut net, v) = split(cfg);
    let (_, out, _) = flow(&mut net, &v, [true, true], [true, false], 8000);
    assert!(out[0] < 40 && net.stats().awake == 0);
}

#[test]
fn stacks_travel_as_one_item() {
    let mut net = BeltNet::new();
    let v = chain(&mut net, 2, 256, 8, false);
    let p = Payload::new(tp_base::ItemId(700), tp_base::QualityId(4), 4);
    let at = net.locate(v[0], 0);
    assert!(net.try_insert(at.seg, 0, p));
    assert!(!net.try_insert(at.seg, 63, p));
    assert!(net.try_insert(at.seg, 64, p));
    let h = net.peek(at.seg, 60, 70).unwrap();
    assert_eq!((h.payload.item().0, h.payload.quality().0, h.payload.count()), (700, 4, 4));
}

#[test]
fn next_arrival_is_exact_on_a_free_lane() {
    let mut r = Rng::new(5);
    for _ in 0..500 {
        let mut net = BeltNet::with_segment_cap(300);
        let speed = [8, 16, 24, 32][r.below(4) as usize];
        let v = chain(&mut net, 5, 256, speed, false);
        net.set_line(v[1], 256, 8).unwrap();
        net.commit();
        assert!(put(&mut net, v[0], r.below(257) as i32, 1));
        let to = net.locate(v[2], r.below(200) as i32 + 1);
        let t = net.next_arrival(to.seg, to.pos).unwrap();
        for k in 1..=t {
            net.tick();
            let there = net.items(to.seg, to.pos, i32::MAX).next().is_some();
            assert_eq!(there, k == t);
        }
    }
}

// ---- tile layer ----

fn piece(e: u32, x: i32, y: i32, dir: Dir, kind: PieceKind) -> Piece {
    Piece { entity: EntityId(e), surface: SurfaceId(0), tile: (x, y), dir, speed: 8, kind }
}

fn target(net: &BeltNet, b: &TileBuilder, e: u32, i: usize) -> Option<(u32, u8, u16)> {
    let (l, at) = net.line_target(b.lines(EntityId(e)).unwrap()[i])?;
    let d = net.line_desc(l);
    Some((d.owner.0, d.index, at))
}

#[test]
fn tiles_curve_only_when_fed_from_one_side() {
    use PieceKind::Belt;
    let (mut net, mut b) = (BeltNet::new(), TileBuilder::new());
    // 1 heads north; 2 comes in from the west.
    assert!(b.add(&mut net, piece(1, 0, 0, Dir::N, Belt)));
    assert!(b.add(&mut net, piece(2, -1, 0, Dir::E, Belt)));
    assert!(!b.add(&mut net, piece(3, 0, 0, Dir::E, Belt)), "tile taken");
    net.commit();
    assert_eq!(b.shape(EntityId(1)), Some(BeltShape::FromLeft));
    let l = *b.lines(EntityId(1)).unwrap();
    assert_eq!((net.line_desc(l[0]).len, net.line_desc(l[1]).len), (geom::CURVE_INNER_LEN, geom::CURVE_OUTER_LEN));
    assert_eq!(target(&net, &b, 2, 0), Some((1, 0, 0)));
    assert_eq!(target(&net, &b, 2, 1), Some((1, 1, 0)));

    // A feeder from behind straightens it; the side one now fills the left lane.
    assert!(b.add(&mut net, piece(4, 0, 1, Dir::N, Belt)));
    net.commit();
    assert_eq!(b.shape(EntityId(1)), Some(BeltShape::Straight));
    assert_eq!(target(&net, &b, 4, 1), Some((1, 1, 0)));
    assert_eq!(target(&net, &b, 2, 0), Some((1, 0, geom::SIDE_ENTRY_FAR)));
    assert_eq!(target(&net, &b, 2, 1), Some((1, 0, geom::SIDE_ENTRY_NEAR)));

    // From the east instead.
    assert!(b.remove(&mut net, EntityId(2)) && b.remove(&mut net, EntityId(4)));
    assert!(b.add(&mut net, piece(5, 1, 0, Dir::W, Belt)));
    net.commit();
    assert_eq!(b.shape(EntityId(1)), Some(BeltShape::FromRight));
    // Head-on does not feed.
    assert!(b.add(&mut net, piece(6, 0, -1, Dir::S, Belt)));
    net.commit();
    assert_eq!(target(&net, &b, 1, 0), None);
    assert_eq!(b.shape(EntityId(1)), Some(BeltShape::FromRight));
}

#[test]
fn tiles_pair_undergrounds_with_the_nearest_end() {
    let (into, out) = (PieceKind::UndergroundIn { tier: 1, reach: 5 }, PieceKind::UndergroundOut { tier: 1, reach: 5 });
    let (mut net, mut b) = (BeltNet::new(), TileBuilder::new());
    b.add(&mut net, piece(1, 0, 0, Dir::E, into));
    b.add(&mut net, piece(2, 5, 0, Dir::E, out));
    b.add(&mut net, piece(3, 3, 0, Dir::E, PieceKind::UndergroundOut { tier: 2, reach: 9 }));
    net.commit();
    assert_eq!(target(&net, &b, 1, 0), Some((1, 2, 0)));
    assert_eq!(target(&net, &b, 1, 3), Some((2, 1, 0)));
    let hidden = b.lines(EntityId(1)).unwrap()[2];
    assert_eq!(net.line_desc(hidden).len, 5 * 256);
    assert_eq!(put(&mut net, hidden, 1000, 7), true);
    // A nearer exit takes over; the item keeps its relative place.
    b.add(&mut net, piece(4, 2, 0, Dir::E, out));
    assert!(net.commit().is_empty());
    assert_eq!(target(&net, &b, 1, 2), Some((4, 0, 0)));
    assert_eq!(net.line_desc(b.lines(EntityId(1)).unwrap()[2]).len, 2 * 256);
    assert_eq!(count(&net), 1);
    // Without any exit the hidden part becomes a stub on its own, and the item
    // stays in it.
    b.remove(&mut net, EntityId(4));
    b.remove(&mut net, EntityId(2));
    assert!(net.commit().is_empty());
    assert_eq!(target(&net, &b, 1, 0), None);
    assert!(b.lines(EntityId(1)).unwrap()[2].is_none());
    let stub = b.stub(EntityId(1)).unwrap();
    assert_eq!((net.line_desc(stub[0]).len, net.line_target(stub[0])), (geom::UNDERGROUND_STUB_LEN, None));
    assert_eq!(count(&net), 1);
    // An entrance in between cuts the outer pair off.
    b.add(&mut net, piece(2, 5, 0, Dir::E, out));
    b.add(&mut net, piece(5, 2, 0, Dir::E, into));
    net.commit();
    assert_eq!(target(&net, &b, 1, 0), None);
    assert_eq!(target(&net, &b, 5, 2), Some((2, 0, 0)));
    assert!(b.stub(EntityId(1)).is_some() && b.stub(EntityId(5)).is_none());
    b.remove(&mut net, EntityId(5));
    net.commit();
    assert_eq!(target(&net, &b, 1, 2), Some((2, 0, 0)));
    assert!(b.stub(EntityId(1)).is_none());
    // The item is on its way again, and mining the entrance gives it back.
    assert_eq!(count(&net), 1);
    b.remove(&mut net, EntityId(1));
    assert_eq!(net.commit(), vec![Spill { owner: EntityId(1), index: 2, payload: payload(7) }]);
}

/// Items on a line that gets shorter are pressed together, none is lost, and
/// they spread out again when they can move.
#[test]
fn shrinking_squeezes() {
    let (into, out) = (PieceKind::UndergroundIn { tier: 1, reach: 9 }, PieceKind::UndergroundOut { tier: 1, reach: 9 });
    let (mut net, mut b) = (BeltNet::new(), TileBuilder::new());
    b.add(&mut net, piece(1, 0, 0, Dir::E, into));
    b.add(&mut net, piece(2, 6, 0, Dir::E, out));
    net.commit();
    let l = b.lines(EntityId(1)).unwrap()[2];
    for k in 0..24 {
        assert!(put(&mut net, l, 1536 - 64 * k, k as u32));
    }
    b.remove(&mut net, EntityId(2));
    assert!(net.commit().is_empty());
    let stub = b.stub(EntityId(1)).unwrap()[0];
    let p = along(&net, &[stub]);
    assert_eq!(p.len(), 24);
    // Six tiles into one: 64 / 6 apart.
    assert!(p.windows(2).all(|w| (10..=11).contains(&(w[0] - w[1]))), "{p:?}");
    (0..50).for_each(|_| drop(net.tick().to_vec()));
    assert_eq!(along(&net, &[stub]), p, "nowhere to go");
    b.add(&mut net, piece(3, 6, 0, Dir::E, out));
    b.add(&mut net, piece(4, 7, 0, Dir::E, PieceKind::Belt));
    net.commit();
    assert_eq!(count(&net), 24);
    for _ in 0..600 {
        net.tick();
    }
    let lines: Vec<LineId> = [(1, 2), (3, 0), (4, 0)].map(|(e, i)| b.lines(EntityId(e)).unwrap()[i]).to_vec();
    let mut q = vec![];
    let mut base = 0;
    for l in lines {
        q.extend(along(&net, &[l]).iter().map(|p| base + p));
        base += net.line_desc(l).len as i32;
    }
    q.sort_by_key(|p| -p);
    assert_eq!(q.len(), 24);
    assert!(q.windows(2).all(|w| w[0] - w[1] >= SPACING), "{q:?}");
}

#[test]
fn tiles_splitter_halves_follow_the_direction() {
    for (dir, left, right) in [(Dir::N, (0, 0), (1, 0)), (Dir::E, (0, 0), (0, 1)), (Dir::S, (1, 0), (0, 0)), (Dir::W, (0, 1), (0, 0))] {
        let (mut net, mut b) = (BeltNet::new(), TileBuilder::new());
        let (dx, dy) = dir.step();
        assert!(b.add(&mut net, piece(1, 0, 0, dir, PieceKind::Splitter)));
        for (k, t) in [left, right].into_iter().enumerate() {
            assert!(b.add(&mut net, piece(10 + k as u32, t.0 - dx, t.1 - dy, dir, PieceKind::Belt)));
            assert!(b.add(&mut net, piece(20 + k as u32, t.0 + dx, t.1 + dy, dir, PieceKind::Belt)));
        }
        net.commit();
        for k in 0..2u32 {
            for lane in 0..2 {
                assert_eq!(target(&net, &b, 10 + k, lane), Some((1, k as u8 * 2 + lane as u8, 0)));
                assert_eq!(target(&net, &b, 1, 4 + k as usize * 2 + lane), Some((20 + k, lane as u8, 0)));
            }
        }
        assert!(b.splitter(EntityId(1)).is_some());
    }
}

/// Random building and mining on a small grid: the incremental result has the
/// same links as building the final layout from scratch, segment caps do not
/// show, and no item is lost or made.
#[test]
fn tiles_incremental_equals_from_scratch() {
    for seed in 0..150 {
        let mut r = Rng::new(seed);
        let caps = [512, 8192];
        let mut sims = caps.map(|c| (BeltNet::with_segment_cap(c), TileBuilder::new()));
        let mut placed: Vec<Piece> = vec![];
        let (mut serial, mut inside) = (0, 0u32);
        for t in 0..1500u32 {
            if r.below(4) == 0 {
                if placed.len() > 40 || (r.below(4) == 0 && !placed.is_empty()) {
                    let p = placed.swap_remove(r.below(placed.len() as u32) as usize);
                    sims.iter_mut().for_each(|(n, b)| assert!(b.remove(n, p.entity)));
                } else {
                    serial += 1;
                    let dir = Dir(r.below(4) as u8 * 4);
                    let kind = match r.below(8) {
                        0 => PieceKind::UndergroundIn { tier: 0, reach: 4 },
                        1 => PieceKind::UndergroundOut { tier: 0, reach: 4 },
                        2 => PieceKind::Splitter,
                        _ => PieceKind::Belt,
                    };
                    let mut p = piece(serial, r.below(8) as i32, r.below(8) as i32, dir, kind);
                    p.speed = [8, 8, 16][r.below(3) as usize];
                    let ok = sims.each_mut().map(|(n, b)| b.add(n, p));
                    assert_eq!(ok[0], ok[1]);
                    if ok[0] {
                        placed.push(p);
                    }
                }
                let spills = sims.each_mut().map(|(n, _)| {
                    let mut s: Vec<_> = n.commit().iter().map(|s| (s.owner, s.index, s.payload)).collect();
                    s.sort();
                    s
                });
                assert_eq!(spills[0], spills[1], "seed {seed} tick {t}");
                inside -= spills[0].len() as u32;
            }
            if !placed.is_empty() {
                let e = placed[r.below(placed.len() as u32) as usize].entity;
                let pos = r.below(100) as i32;
                let ok = sims.each_mut().map(|(n, b)| {
                    let l = b.lines(e).unwrap()[t as usize % 2];
                    put(n, l, pos, t)
                });
                assert_eq!(ok[0], ok[1], "seed {seed} tick {t}");
                inside += ok[0] as u32;
            }
            let dumps = sims.each_mut().map(|(n, _)| {
                n.tick();
                let mut v = vec![];
                for seg in n.segments() {
                    for i in n.items(seg, 0, i32::MAX) {
                        let (l, p) = n.line_at(Loc { seg, pos: i.pos });
                        // Joints and line ids differ in name only.
                        let (l, p) = if p == 0 { joint(n, l) } else { (l, p) };
                        let d = n.line_desc(l);
                        v.push((d.owner.0, d.index, p, i.payload.0, i.velocity));
                    }
                }
                v.sort();
                assert_eq!(count(n), inside, "count, seed {seed} tick {t}");
                v
            });
            let d = dumps[0].iter().zip(&dumps[1]).find(|(a, b)| a != b);
            assert!(d.is_none(), "seed {seed} tick {t}: {d:?}");
        }
        let (mut net, mut b) = (BeltNet::new(), TileBuilder::new());
        placed.iter().for_each(|p| assert!(b.add(&mut net, *p)));
        net.commit();
        for p in &placed {
            for (n2, b2) in &sims {
                assert_eq!(b.shape(p.entity), b2.shape(p.entity));
                assert_eq!(b.stub(p.entity).is_some(), b2.stub(p.entity).is_some());
                for i in 0..8 {
                    let (l, l2) = (b.lines(p.entity).unwrap()[i], b2.lines(p.entity).unwrap()[i]);
                    assert_eq!(l.is_some(), l2.is_some());
                    if l.is_some() {
                        assert_eq!(net.line_desc(l), n2.line_desc(l2));
                        assert_eq!(target(&net, &b, p.entity.0, i), target(n2, b2, p.entity.0, i));
                    }
                }
            }
        }
        // The builder's own round trip.
        let hash = |b: &TileBuilder| {
            let mut h = Hasher64::default();
            b.state_hash(&mut h);
            h.finish()
        };
        let mut w = Writer::default();
        b.save(&mut w);
        let mut rd = Reader::new(&w.buf);
        let mut b2 = TileBuilder::load(&mut rd).unwrap();
        assert!(rd.is_done() && hash(&b2) == hash(&b));
        let mut net2 = net.clone();
        for p in placed.iter().take(5) {
            assert!(b.remove(&mut net, p.entity) && b2.remove(&mut net2, p.entity));
        }
        assert_eq!(hash(&b2), hash(&b));
    }
}

/// The upstream name of a line start, if a line joins it seamlessly.
fn joint(n: &BeltNet, l: LineId) -> (LineId, i32) {
    let feeder = (0..n.stats().lines * 2 + 64).map(LineId).find(|f| {
        let live = n.is_line(*f);
        live && n.line_target(*f) == Some((l, 0))
    });
    feeder.map_or((l, 0), |f| (f, n.line_desc(f).len as i32))
}

/// The world builder places pieces, which bends belts, and seeds their items in
/// one commit. Positions are on the final lengths and survive exactly, also
/// where items stand closer than `SPACING`.
#[test]
fn seeds_survive_a_resize_in_the_same_commit() {
    let (mut net, mut b) = (BeltNet::new(), TileBuilder::new());
    assert!(b.add(&mut net, piece(1, 0, 0, Dir::N, PieceKind::Belt)));
    net.commit();
    let l = *b.lines(EntityId(1)).unwrap();
    assert!(put(&mut net, l[1], 200, 9));
    // Now it curves: 256 becomes 106 and 295.
    assert!(b.add(&mut net, piece(2, -1, 0, Dir::E, PieceKind::Belt)));
    let seeds = [(l[0], vec![106, 95, 84, 83, 20, 1]), (l[1], vec![120, 100, 57])];
    for (line, at) in &seeds {
        for (k, p) in at.iter().enumerate() {
            net.seed_item(*line, *p, payload(k as u32)).unwrap();
        }
    }
    assert!(net.commit().is_empty());
    let places = |net: &BeltNet, l: LineId| -> Vec<u16> {
        let at = net.locate(l, 0);
        net.items(at.seg, at.pos + 1, at.pos + net.line_desc(l).len as i32).map(|i| (i.pos - at.pos) as u16).collect()
    };
    assert_eq!(places(&net, l[0]), seeds[0].1);
    // The item that was there moved along with the change of length.
    assert_eq!(places(&net, l[1]), [vec![200 * 295 / 256], seeds[1].1.clone()].concat());
    // A seed given before the change is scaled with the line.
    let mut net = BeltNet::new();
    let l = net.add_line(LineDesc { owner: EntityId(1), index: 0, speed: 8, len: 256 }).unwrap();
    net.seed_item(l, 128, payload(1)).unwrap();
    net.set_line(l, 128, 8).unwrap();
    net.seed_item(l, 32, payload(2)).unwrap();
    net.commit();
    assert_eq!(places(&net, l), vec![64, 32]);
}

/// A stopped belt in the middle of a merged run: nothing is rebuilt, what is on
/// it stays put, the queue behind it sleeps, and all moves on when it is let go.
#[test]
fn hold_and_release() {
    let mut net = BeltNet::new();
    let v = chain(&mut net, 6, 256, 8, false);
    let mut x = 0;
    for _ in 0..80 {
        x += put(&mut net, v[0], 1, x) as u32;
        net.tick();
    }
    let version = net.version();
    let on = |net: &BeltNet, l: LineId| along(net, &[l]);
    let there = on(&net, v[2]);
    assert!(!there.is_empty());
    net.set_hold(v[2], true).unwrap();
    for _ in 0..400 {
        x += put(&mut net, v[0], 1, x) as u32;
        net.tick();
    }
    assert_eq!(on(&net, v[2]), there);
    assert_eq!(net.stats().awake, 0);
    assert_eq!(on(&net, v[1])[0], 256.min(256 + there.last().unwrap() - SPACING));
    // Machines still reach it.
    let at = net.locate(v[2], there[0]);
    let hit = net.peek(at.seg, at.pos, at.pos).unwrap();
    net.take(at.seg, hit.index);
    net.set_hold(v[2], false).unwrap();
    net.tick();
    assert!(net.stats().awake > 0 && net.version() == version);
    for _ in 0..400 {
        net.tick();
    }
    assert!(along(&net, &v).windows(2).all(|w| w[0] - w[1] == SPACING));
    assert_eq!(count(&net), x - 1);
}

/// A run goes on past belts joining from the side, and ends at splitters, side
/// entries and changes of speed, whatever the segments.
#[test]
fn runs_follow_the_lane() {
    for cap in [1, 8192] {
        let mut net = BeltNet::with_segment_cap(cap);
        let main = chain(&mut net, 5, 256, 8, false);
        let side = chain(&mut net, 2, 256, 8, false);
        let fast = chain(&mut net, 2, 256, 16, false);
        let ring = chain(&mut net, 3, 256, 8, true);
        net.link(side[1], Some((main[2], 68))).unwrap();
        net.link(main[4], Some((fast[0], 0))).unwrap();
        net.commit();
        let run = |l: LineId| {
            let mut v = vec![];
            net.run_of(l, &mut v);
            v
        };
        assert!(main.iter().all(|l| run(*l) == main));
        assert!(side.iter().all(|l| run(*l) == side));
        assert!(fast.iter().all(|l| run(*l) == fast));
        assert!(ring.iter().all(|l| run(*l) == ring));
    }
}

/// What an arm or drill lets go of near a point, as recorded ticks show it.
#[test]
fn drops_line_up_behind_what_is_ahead() {
    // Items on the lane, then where one dropped at 128 ends up.
    let cases: [(&[i32], Option<i32>); 9] = [
        (&[], Some(136)),            // with this tick's step
        (&[220], Some(136)),         // nothing near
        (&[190], Some(126)),         // behind it
        (&[131], Some(67)),          // as far back as 61
        (&[129], None),              // 63 is too far
        (&[192, 128], None),         // a packed lane
        (&[190, 123], Some(126)),    // closer than usual to the next: that waits
        (&[190, 126], None),         // the place is taken
        (&[132, 60], Some(68)),
    ];
    for (items, want) in cases {
        let mut net = BeltNet::new();
        let v = chain(&mut net, 1, 256, 8, false);
        items.iter().for_each(|p| net.seed_item(v[0], *p as u16, payload(1)).unwrap());
        net.commit();
        let at = net.locate(v[0], 128);
        assert_eq!(net.wait(at.seg, WaitKind::Gap { pos: at.pos, floor: 0 }, 7), want.is_none(), "{items:?}");
        assert_eq!(net.drop_near(at.seg, at.pos, 0, payload(2)), want.is_some(), "{items:?}");
        let new = net.items(at.seg, 0, 256).find(|i| i.payload == payload(2)).map(|i| i.pos);
        assert_eq!(new, want, "{items:?}");
    }
    // Past the mouth of a tunnel, here at 100: right at the mouth, however near the next is, or not at all.
    for (items, want) in [(&[][..], true), (&[101], true), (&[140, 99], true), (&[100], false), (&[164, 100], false)] {
        let mut net = BeltNet::new();
        let v = chain(&mut net, 1, 256, 8, false);
        items.iter().for_each(|p| net.seed_item(v[0], *p, payload(1)).unwrap());
        net.commit();
        let at = net.locate(v[0], 128);
        assert_eq!(net.wait(at.seg, WaitKind::Gap { pos: at.pos, floor: 100 }, 7), !want, "{items:?}");
        assert_eq!(net.drop_near(at.seg, at.pos, 100, payload(2)), want, "{items:?}");
        let new = net.items(at.seg, 0, 256).find(|i| i.payload == payload(2)).map(|i| i.pos);
        assert_eq!(new, want.then_some(100), "{items:?}");
        if !want {
            assert_eq!(net.tick(), [7], "the mouth is free again: {items:?}");
        }
    }
    // The waiter is told when the lane has moved on.
    let mut net = BeltNet::new();
    let v = chain(&mut net, 1, 256, 8, false);
    put(&mut net, v[0], 128, 1);
    let at = net.locate(v[0], 128);
    assert!(net.wait(at.seg, WaitKind::Gap { pos: at.pos, floor: 0 }, 7));
    assert_eq!(net.tick(), [7]);
    assert!(net.drop_near(at.seg, at.pos, 0, payload(2)));
}
