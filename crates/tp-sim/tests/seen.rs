//! What a force has seen of the map.

use tp_base::*;
use tp_sim::action::HOST;
use tp_sim::testing::Driver;
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);
const US: ForceId = ForceId(0);
const THEM: ForceId = ForceId(1);

fn see(d: &mut Driver, player: PlayerId, surface: SurfaceId, force: ForceId, at: (i32, i32), reach: u8, seq: u32) {
    let kind = ActionKind::See { surface, force, cx: at.0, cy: at.1, reach };
    d.world.push_action(Action { tick: d.world.now(), player, seq, kind }).unwrap();
    d.run(1);
}
fn rejects(d: &mut Driver) -> usize {
    d.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count()
}

#[test]
fn players_see_what_is_around_them_and_each_side_only_its_own() {
    let mut d = Driver::new(testing::protos());
    let before = d.world.checksum();
    see(&mut d, HOST, S, US, (-1, 0), 2, 9000);
    let seen = d.world.seen();
    assert_eq!((seen.count(US, S), seen.count(THEM, S)), (25, 0));
    for (at, want) in [((-1, 0), true), ((-3, -2), true), ((1, 2), true), ((-4, 0), false), ((2, 0), false), ((-1, 3), false)] {
        assert_eq!(seen.has(US, S, at.0, at.1), want, "{at:?}");
    }
    // Four regions meet there, and they add up to the same.
    let regions: Vec<_> = seen.of(US, S).map(|(at, rows)| (at, rows.iter().map(|r| r.count_ones()).sum::<u32>())).collect();
    assert_eq!(regions, [((-1, -1), 6), ((0, -1), 4), ((-1, 0), 9), ((0, 0), 6)]);

    // Seen twice is seen.
    see(&mut d, HOST, S, US, (0, 0), 2, 9001);
    assert_eq!(d.world.seen().count(US, S), 30);
    assert_ne!(d.world.checksum(), before);
    assert_eq!(rejects(&mut d), 0);

    let again = World::load(&d.world.save()).unwrap();
    assert_eq!((again.checksum(), again.seen().count(US, S)), (d.world.checksum(), 30));
}

#[test]
fn only_the_host_says_what_is_seen_and_only_where_there_is_something() {
    let mut d = Driver::new(testing::protos());
    see(&mut d, PlayerId(0), S, US, (0, 0), 2, 9000);
    see(&mut d, HOST, SurfaceId(7), US, (0, 0), 2, 9001);
    see(&mut d, HOST, S, US, (i32::MAX, 0), 2, 9002);
    see(&mut d, HOST, S, ForceId::NONE, (0, 0), 2, 9003);
    assert_eq!(rejects(&mut d), 4);
    assert_eq!(d.world.seen().count(US, S), 0);
}
