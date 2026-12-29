//! What a wire in hand can do, held against what the actions then do.

use tp_base::*;
use tp_circuit::Wire;
use tp_sim::control::WireEnd;
use tp_sim::testing::Driver;
use tp_sim::testing_circuits as c;
use tp_sim::wire_view::{Between, WirePlace, WireSpan};
use tp_sim::*;

const KINDS: [Option<Wire>; 3] = [None, Some(Wire::Red), Some(Wire::Green)];

fn action(a: WireEnd, b: WireEnd, kind: Option<Wire>, on: bool) -> ActionKind {
    match kind {
        None => ActionKind::WireCopper { a, b, on },
        Some(w) => ActionKind::WireSignal { a, b, green: w == Wire::Green, on },
    }
}
fn refused(d: &mut Driver) -> usize {
    d.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count()
}
fn place(side: u8, x: i32, y: i32, w: i32, h: i32) -> WirePlace {
    WirePlace { side, at: Pos::new(x, y), size: Pos::new(w, h) }
}

#[test]
fn an_entity_has_its_places_where_its_ends_are() {
    let mut d = Driver::powered(c::protos());
    for (i, dir) in [Dir::N, Dir::E, Dir::S, Dir::W].into_iter().enumerate() {
        d.build_dir("judge", i as i32 * 4, 0, dir);
    }
    for (n, x) in [("teller", 20), ("breaker", 24), ("mast", 28), ("study", 32), ("bin", 40), ("slat-dive", 48)] {
        d.build(n, x, 0);
    }
    d.run(1);
    assert_eq!(refused(&mut d), 0);
    let red = |d: &Driver, x| d.world.wire_places(d.at(x, 0), Some(Wire::Red));
    // In at the back, out at the front, whichever way it faces.
    let half = FX;
    assert_eq!(red(&d, 0), [place(0, 0, half, FX, half), place(1, 0, 0, FX, half)]);
    assert_eq!(red(&d, 4), [place(0, 4 * FX, 0, half, FX), place(1, 5 * FX, 0, half, FX)]);
    assert_eq!(red(&d, 8), [place(0, 8 * FX, 0, FX, half), place(1, 8 * FX, half, FX, half)]);
    assert_eq!(red(&d, 12), [place(0, 13 * FX, 0, half, FX), place(1, 12 * FX, 0, half, FX)]);
    assert_eq!(red(&d, 20), [place(0, 20 * FX, 0, FX, FX)]);
    // A switch has one end for signals, and one on each side for copper.
    let r = d.world.wire_places(d.at(24, 0), Some(Wire::Green));
    assert_eq!((r.len(), r[0].side), (1, 0));
    let c = d.world.wire_places(d.at(24, 0), None);
    assert_eq!((c.len(), c[0].side, c[1].side), (2, 0, 1));
    assert!(c[0].at.x < c[1].at.x && c[0].at.y == c[1].at.y && c[0].size == c[1].size);
    let copper = |d: &Driver, x| d.world.wire_places(d.at(x, 0), None).len();
    assert_eq!([28, 32, 40, 0].map(|x| copper(&d, x)), [1, 0, 0, 0]);
    assert_eq!([28, 32, 40, 48].map(|x| red(&d, x).len()), [1, 1, 1, 0]);
    assert_eq!(d.world.wire_span(d.at(48, 0), Some(Wire::Red)), WireSpan::default());
    assert_eq!(d.world.wire_span(d.at(40, 0), Some(Wire::Red)), WireSpan { to_poles: 9 * FX, to_rest: 9 * FX });
}

/// Every end with every other, all three kinds: what is said before a click is
/// what comes of it, and a second click takes it away again.
#[test]
fn what_is_said_is_what_happens() {
    let mut d = Driver::powered(c::protos());
    let row = ["mast", "judge", "breaker", "bin", "reckoner", "glim", "study", "claw", "mast", "breaker"];
    for (i, n) in row.iter().enumerate() {
        d.build(n, (i as i32 % 5) * 5, i as i32 / 5 * 5);
    }
    d.build("bin", 60, 0);
    d.run(1);
    assert_eq!(refused(&mut d), 0);
    let mut ids: Vec<EntityId> = (0..row.len() as i32).map(|i| d.at(i % 5 * 5, i / 5 * 5)).collect();
    ids.push(d.at(60, 0));
    let ends: Vec<WireEnd> = ids.iter().flat_map(|&e| [(e, 0), (e, 1), (e, 2)]).collect();
    let mut seen = [0; 4];
    for kind in KINDS {
        for &a in &ends {
            for &b in &ends {
                let was = d.world.wire_between(a, b, kind);
                assert_eq!(was, d.world.wire_between(b, a, kind), "{a:?} {b:?} {kind:?}");
                seen[was as usize] += 1;
                let (on, then) = match was {
                    Between::Wired => (false, Between::Free),
                    Between::Free => (true, Between::Wired),
                    other => (true, other),
                };
                d.act(action(a, b, kind, on));
                d.run(1);
                let no = matches!(was, Between::No | Between::TooFar) as usize;
                assert_eq!(refused(&mut d), no, "{a:?} {b:?} {kind:?} {was:?}");
                assert_eq!(d.world.wire_between(a, b, kind), then, "{a:?} {b:?} {kind:?}");
            }
        }
    }
    assert!(seen.iter().all(|n| *n > 5), "{seen:?}");
}

/// Two players at the same wire in one tick: nobody is told off for being the
/// second, and it ends as the later of the two wanted it.
#[test]
fn two_at_one_wire_end_the_same() {
    let mut d = Driver::powered(c::protos());
    for (n, x) in [("mast", 4), ("breaker", 8), ("bin", 12)] {
        d.build(n, x, 0);
    }
    d.run(1);
    let [n, s, b] = [4, 8, 12].map(|x| d.at(x, 0));
    refused(&mut d);
    let mut seq = 0;
    for kind in KINDS {
        let (a, z) = if kind.is_none() { ((n, 0), (s, 1)) } else { ((s, 0), (b, 0)) };
        for (first, second) in [(true, true), (false, false), (true, false), (false, true)] {
            seq += 1;
            let tick = d.world.now();
            // Heard in the other order: that of the players is what counts.
            for (player, kind) in [(2, action(z, a, kind, second)), (1, action(a, z, kind, first))] {
                d.world.push_action(Action { tick, player: PlayerId(player), seq, kind }).unwrap();
            }
            d.run(1);
            assert_eq!(refused(&mut d), 0, "{kind:?} {first} {second}");
            assert_eq!(d.world.wire_between(a, z, kind) == Between::Wired, second);
        }
    }
}
