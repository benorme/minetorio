//! What a player gathers up from belts: all of it within an arm's length, each piece once.

use tp_base::*;
use tp_sim::action::role;
use tp_sim::surface::TileRect;
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);
const ARM: u32 = FX as u32;

/// A crate from which an arm lays ratchets on a line of belts that ends blind, with a bend, a
/// tunnel and a splitter in it, and another at the start of it that takes nothing.
fn line(ratchets: u32) -> Driver {
    let mut d = Driver::new(t::protos());
    (0..6).for_each(|x| d.build_dir("slatway", x, 1, Dir::E));
    d.build_dir("slatway", 6, 1, Dir::S);
    d.build_dir("slat-dive", 6, 2, Dir::S);
    d.build_dir("slat-dive", 6, 6, Dir::S);
    d.build_dir("slatway", 6, 7, Dir::S);
    d.build_dir("slat-fork", 6, 8, Dir::S);
    d.build_dir("slatway", 6, 9, Dir::S);
    d.build_dir("slatway", 7, 9, Dir::S);
    d.build("crate", 1, -1);
    d.build("claw", 1, 0);
    d.run(1);
    let from = d.at(1, -1);
    d.put(from, role::MAIN, "ratchet", ratchets);
    d.events();
    d
}

fn at(x: f64, y: f64) -> Pos {
    Pos::new((x * FX as f64) as i32, (y * FX as f64) as i32)
}

fn gather(d: &mut Driver, pos: Pos, reach: u32) -> u32 {
    d.act(ActionKind::Gather { surface: S, pos, reach });
    d.run(1);
    d.events().iter().map(|e| if let Event::GiveItems { player: PlayerId(0), stack, .. } = e { stack.count } else { 0 }).sum()
}

fn lying(d: &Driver, r: TileRect) -> Vec<Pos> {
    let mut out = vec![];
    d.world.visit_belt_items(S, r, |i| out.extend((0..i.payload.count()).map(|_| i.pos)));
    out
}

fn saved(d: &Driver) -> Vec<u8> {
    d.world.save()
}

fn again(d: &Driver) -> Driver {
    d.resume(World::load(&saved(d)[..]).unwrap())
}

const ALL: TileRect = TileRect { x0: -2, y0: -2, w: 14, h: 14 };

#[test]
fn all_within_reach_is_gathered_and_nothing_else() {
    let mut d = line(90);
    d.run(3000);
    let before = lying(&d, ALL);
    let me = at(3.5, 1.9);
    let near = |p: &Pos| {
        let (dx, dy) = ((p.x - me.x) as i64, (p.y - me.y) as i64);
        dx * dx + dy * dy <= (ARM as i64).pow(2)
    };
    let want = before.iter().filter(|p| near(p)).count() as u32;
    assert!(want >= 8 && before.len() as u32 > want, "{want} of {}", before.len());
    let got = gather(&mut d, me, ARM);
    // The line stood still, so nothing has come or gone in the tick between.
    assert_eq!(got, want);
    // What was behind moves up again.
    d.run(600);
    assert!(lying(&d, ALL).iter().any(near));
}

/// Somebody walks up and down along the line, over the bend, the tunnel and the splitter, with the key held down.
#[test]
fn nothing_is_lost_or_doubled() {
    let mut d = line(400);
    let from = d.at(1, -1);
    let mut bag = 0;
    for turn in 0..4000 {
        let k = (turn / 8 % 40) as f64 / 40.0 * 14.0;
        let me = if k < 6.0 { at(k, 1.5) } else { at(6.5, k - 4.5) };
        bag += gather(&mut d, me, ARM);
        if turn % 500 == 77 {
            // Saved and opened again, all goes on alike.
            let mut copy = again(&d);
            let got = gather(&mut d, me, 2 * ARM);
            assert_eq!(gather(&mut copy, me, 2 * ARM), got, "turn {turn}");
            assert!(saved(&copy) == saved(&d), "turn {turn}");
            bag += got;
        }
    }
    d.run(400);
    // With an arm's length of nothing nobody gets anything.
    assert_eq!(gather(&mut d, at(6.5, 9.5), 0), 0);
    assert_eq!(bag + on_line(&d, from), 400);
}

/// In the crate, in the arm's hand and on the belts, the tunnel included.
fn on_line(d: &Driver, from: EntityId) -> u32 {
    let mut d = again(d);
    let left = d.count(from, role::MAIN, "ratchet");
    let _ = d.events();
    // Taking all of it down hands over whatever is anywhere on it.
    for y in -1..11 {
        for x in 0..9 {
            if let Some(e) = d.world.entity_at(S, x, y).filter(|e| *e != from) {
                d.act(ActionKind::Mine { entity: e });
                d.run(1);
            }
        }
    }
    let ratchet = d.world.protos().item("ratchet").unwrap();
    d.events().iter().map(|e| match e {
        Event::GiveItems { stack, .. } | Event::ItemSpilled { stack, .. } if stack.item == ratchet => stack.count,
        _ => 0,
    }).sum::<u32>() + left
}

#[test]
fn nobody_reaches_across_the_land() {
    let mut d = line(20);
    d.run(900);
    d.act(ActionKind::Gather { surface: S, pos: at(3.5, 1.5), reach: 5 * ARM });
    d.act(ActionKind::Gather { surface: SurfaceId(7), pos: at(3.5, 1.5), reach: ARM });
    d.act(ActionKind::Gather { surface: S, pos: Pos::new(i32::MAX, i32::MIN), reach: ARM });
    d.run(1);
    let refused = d.events().iter().filter(|e| matches!(e, Event::ActionRejected { .. })).count();
    assert_eq!(refused, 2);
    assert_eq!(gather(&mut d, at(30.5, 1.5), ARM), 0);
}

/// The arm that lays on the belt goes on whether somebody gathers or not, and they get all of it.
#[test]
fn the_arm_behind_goes_on() {
    let mut d = Driver::new(t::protos());
    (0..30).for_each(|x| d.build_dir("slatway", x, 0, Dir::E));
    d.build("crate", -2, 0);
    d.build_dir("claw-coal", -1, 0, Dir::W);
    d.run(1);
    let (from, arm) = (d.at(-2, 0), d.at(-1, 0));
    d.put(from, role::MAIN, "plate-blank", 40);
    d.put(arm, role::FUEL, "peat-brick", 12);
    d.events();
    let bag: u32 = (0..12000).map(|turn| gather(&mut d, at((turn / 12 % 20) as f64 * 1.5, 0.5), ARM)).sum();
    assert_eq!((bag, d.count(from, role::MAIN, "plate-blank")), (40, 0));
    assert!(d.count(arm, role::FUEL, "peat-brick") > 0);
}
