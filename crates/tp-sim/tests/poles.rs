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
