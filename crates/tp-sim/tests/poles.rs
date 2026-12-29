//! Poles: which wires a new one gets, what goes with one that is taken away,
//! and whether whoever draws them hears of it.

use std::collections::BTreeMap;
use tp_base::*;
use tp_sim::testing::{self as t, Driver};
use tp_sim::surface::TileRect;
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);

type Seen = BTreeMap<(i32, i32), Vec<(u32, u32, u8)>>;

/// The wires of a chunk, as a host reads them with the chunk.
fn wires_in(w: &World, c: (i32, i32)) -> Vec<(u32, u32, u8)> {
    let mut v = vec![];
    w.visit_wires(S, TileRect { x0: c.0 * 32, y0: c.1 * 32, w: 32, h: 32 }, |l| {
        let (a, b) = (l.a.0 .0.min(l.b.0 .0), l.a.0 .0.max(l.b.0 .0));
        v.push((a, b, l.colour.map_or(0, |c| 1 + c as u8)));
    });
    v.sort_unstable();
    v
}

/// What a host keeps: a chunk is read again only when an event names something in it.
fn follow(d: &mut Driver, seen: &mut Seen) {
    for e in d.events() {
        let at = match e {
            Event::EntityBuilt { proto, pos, dir, .. } | Event::EntityRemoved { proto, pos, dir, .. } => {
                let p = &d.world.protos().entities[proto.idx()];
                Some(TileRect::footprint(pos, p.size(dir)))
            }
            Event::EntityChanged { entity, .. } => d.world.entities().info(entity).map(|i| {
                let p = &d.world.protos().entities[i.proto.idx()];
                TileRect::footprint(i.pos, p.size(i.dir))
            }),
            _ => None,
        };
        for c in at.iter().flat_map(|r| r.chunks()) {
            seen.insert(c, wires_in(&d.world, c));
        }
    }
    for (c, had) in seen.iter() {
        assert_eq!(*had, wires_in(&d.world, *c), "chunk {c:?} at tick {}", d.world.now());
    }
}

/// Wish 34: a pole taken away left its cables standing in the picture, wherever
/// the other end was in another chunk; and a new one's were not seen there.
#[test]
fn whoever_draws_the_wires_hears_of_every_one_that_comes_or_goes() {
    let mut d = Driver::new(t::protos());
    let mut rng = Rng::new(34);
    let mut seen = Seen::new();
    let mut up: Vec<(i32, i32)> = vec![];
    for step in 0..600 {
        match rng.below(8) {
            0..=3 => {
                let at = (rng.below(90) as i32 - 45, rng.below(90) as i32 - 45);
                if !up.contains(&at) {
                    d.build(if rng.below(3) == 0 { "mast-long" } else { "mast" }, at.0, at.1);
                    up.push(at);
                }
            }
            4..=5 if up.len() > 12 => {
                let at = up.swap_remove(rng.below(up.len() as u32) as usize);
                d.act(ActionKind::Mine { entity: d.at(at.0, at.1) });
            }
            k if up.len() > 1 => {
                let mut one = || up[rng.below(up.len() as u32) as usize];
                let (a, b) = (one(), one());
                let (a, b, on) = (d.at(a.0, a.1), d.at(b.0, b.1), step % 3 > 0);
                d.act(if k == 6 { ActionKind::Wire { a, b, on } } else { ActionKind::WireSignal { a: (a, 0), b: (b, 0), green: step % 2 == 0, on } });
            }
            _ => {}
        }
        d.run(1);
        follow(&mut d, &mut seen);
    }
    assert!(seen.len() > 6 && seen.values().map(Vec::len).sum::<usize>() > 60, "{seen:?}");
}

fn wired(d: &Driver, e: EntityId) -> Vec<EntityId> {
    let mut v: Vec<_> = d.world.wires(e).collect();
    v.sort_unstable();
    v
}

/// The original gives a pole of a better quality two tiles of wire and one tile
/// of area to each side for every level.
#[test]
fn a_better_pole_reaches_further_with_both() {
    let mut d = Driver::powered(t::protos());
    d.run(1);
    let fine = QualityId(0); // one level up
    // A mast has wire for 9 tiles and supplies 3.5 to each side.
    d.build_with("mast", 0, 0, Dir::N, fine);
    d.build_with("mast", 11, 0, Dir::N, fine);
    d.build_with("mast", 22, 0, Dir::N, t::PLAIN); // the shorter wire of the two counts
    d.build_with("mast", 0, 12, Dir::N, fine);
    d.build("bench-mid", 4, 0); // 3 x 3: from 4 to 7, and the area ends at 5
    d.build("bench-mid", -7, 0); // from -7 to -4, and it ends at -4
    d.build("bench-mid", 25, 0); // from 25 to 28, and the plain one's ends at 26
    d.build("bench-mid", 22, 4); // from 4 to 7, and it ends at 4
    d.run(1);
    let at = |x, y| d.at(x, y);
    assert_eq!(wired(&d, at(0, 0)), [at(11, 0)]);
    assert_eq!(wired(&d, at(22, 0)), []);
    assert_eq!(wired(&d, at(0, 12)), []);
    let on = |x, y| d.world.networks_of(at(x, y)).len();
    assert_eq!([on(4, 0), on(-7, 0), on(25, 0), on(22, 4)], [1, 0, 1, 0]);
}

/// Put masts down in turn and say whom the last one is wired to, by its number
/// from zero.
fn last_of(at: &[(i32, i32)], then: impl Fn(&mut Driver)) -> Vec<usize> {
    let mut d = Driver::new(t::protos());
    let (last, first) = at.split_last().unwrap();
    first.iter().for_each(|p| {
        d.build("mast", p.0, p.1);
        d.run(1);
    });
    then(&mut d);
    d.build("mast", last.0, last.1);
    d.run(1);
    let new = d.at(last.0, last.1);
    let to = wired(&d, new);
    (0..first.len()).filter(|i| to.contains(&d.at(first[*i].0, first[*i].1))).collect()
}

/// The rule of the original, clause by clause; `tp-import/tests/poles.rs` holds
/// it against thousands of recorded poles where the recordings are at hand.
#[test]
fn a_new_pole_is_wired_to_those_round_it() {
    let as_they_are = |_: &mut Driver| {};
    // Two that know nothing of each other, ten tiles apart, and one in between.
    assert_eq!(last_of(&[(0, 0), (10, 0), (5, 0)], as_they_are), [0, 1]);
    // Two that are wired already: only the nearer one.
    assert_eq!(last_of(&[(0, 0), (6, 0), (4, 0)], as_they_are), [1]);
    // Both, though of one network, if they are not wired to each other.
    assert_eq!(last_of(&[(0, 0), (6, 0), (12, 0), (6, 3)], as_they_are), [1]);
    assert_eq!(last_of(&[(0, 0), (6, 6), (12, 0), (6, -2)], as_they_are), [0, 2]);
    // Equally far: the upper one, and in one row the left one, whichever is older.
    assert_eq!(last_of(&[(4, 8), (4, 0), (4, 4)], as_they_are), [1]);
    assert_eq!(last_of(&[(8, 4), (0, 4), (4, 4)], as_they_are), [1]);
    // But of two in the same cell of 2 x 2 tiles the newer one.
    assert_eq!(last_of(&[(0, 0), (1, 1), (1, 0)], as_they_are), [1]);
    assert_eq!(last_of(&[(1, 1), (0, 0), (1, 0)], as_they_are), [1]);
    // Never more than five: of the four that are eight away the lowest goes without.
    let ring = [(8, 0), (-8, 0), (0, 8), (0, -8), (5, 6), (-5, 6), (0, 0)];
    let cut = |d: &mut Driver| {
        let all: Vec<_> = ring[..6].iter().map(|p| d.at(p.0, p.1)).collect();
        all.iter().for_each(|&a| all.iter().filter(|b| **b != a).for_each(|&b| d.act(ActionKind::Wire { a, b, on: false })));
        d.run(1);
    };
    assert_eq!(last_of(&ring, cut), [0, 1, 3, 4, 5]);
    // And none to one that has five.
    let star = [(0, 0), (0, 7), (0, -7), (7, 0), (-7, 0), (6, 6), (-1, -1)];
    let full = |d: &mut Driver| {
        let all: Vec<_> = star[..6].iter().map(|p| d.at(p.0, p.1)).collect();
        all.iter().for_each(|&a| all.iter().filter(|b| **b != a && a != all[0] && **b != all[0]).for_each(|&b| d.act(ActionKind::Wire { a, b, on: false })));
        all[1..].iter().for_each(|&b| d.act(ActionKind::Wire { a: all[0], b, on: true }));
        d.run(1);
    };
    assert_eq!(last_of(&star, full), [1, 2, 3, 4]);
}

/// The poles in the middle of a line and of a cross go: those round them are
/// wired to each other, as in the original, and whoever hung on them stays on.
#[test]
fn what_ran_through_a_pole_that_goes_runs_on() {
    let mut d = Driver::powered(t::protos());
    d.run(1);
    for x in [0, 4, 8] {
        d.build("mast", x, 0);
        d.run(1);
    }
    let [a, b, c] = [0, 4, 8].map(|x| d.at(x, 0));
    // The third took the nearest only; the first and the third are not wired.
    assert_eq!(wired(&d, b), [a, c]);
    for green in [false, true] {
        d.act(ActionKind::WireSignal { a: (a, 0), b: (b, 0), green, on: true });
    }
    d.act(ActionKind::WireSignal { a: (b, 0), b: (c, 0), green: true, on: true });
    d.run(1);
    let net = d.world.networks_of(a);
    d.act(ActionKind::Mine { entity: b });
    d.run(1);
    assert_eq!(wired(&d, a), [c]);
    assert_eq!(d.world.networks_of(c), net, "the network is still the same one");
    let signals: Vec<_> = d.world.wire_ends(a).map(|w| (w.b.0, w.colour)).collect();
    assert_eq!(signals, [(c, Some(tp_circuit::Wire::Green))]);
    // Too far apart for a wire: the line falls apart.
    d.build("mast", 16, 0);
    d.run(1);
    d.act(ActionKind::Mine { entity: c });
    d.run(1);
    assert_eq!(wired(&d, a), []);
    assert_ne!(d.world.networks_of(a), d.world.networks_of(d.at(16, 0)));
}

/// Those of a pole that goes who have a pole in common already get no wire.
#[test]
fn neighbours_with_a_pole_in_common_get_no_wire() {
    let mut d = Driver::new(t::protos());
    for (x, y) in [(0, 0), (6, 0), (3, 4), (3, -4)] {
        d.build("mast", x, y);
        d.run(1);
    }
    let [a, b, top, low] = [(0, 0), (6, 0), (3, 4), (3, -4)].map(|(x, y)| d.at(x, y));
    let all = [a, b, top, low];
    for (i, &p) in all.iter().enumerate() {
        for &q in &all[..i] {
            d.act(ActionKind::Wire { a: p, b: q, on: (p == top || p == low) && (q == a || q == b) });
        }
    }
    d.run(1);
    d.act(ActionKind::Mine { entity: low });
    d.run(1);
    assert_eq!(wired(&d, a), [top]);
    d.act(ActionKind::Mine { entity: top });
    d.run(1);
    assert_eq!(wired(&d, a), [b]);
}
