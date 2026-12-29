//! Laying floors and made ground, and taking them up. The rules are those the
//! real game showed: what may lie on what, what comes back, and what is in the way.

use std::sync::Arc;
use tp_base::*;
use tp_sim::action::role;
use tp_sim::floors::{Floor, Lays};
use tp_sim::proto::{Prototypes, Table, TileProto};
use tp_sim::testing::{self as t, Driver};
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);
const FILL: &str = "murk-lump";
const FLAGS: &str = "ratchet";
const STRIPES: &str = "plate-blank";

/// Lumps fill a bog, ratchets and plates pave whatever is dry.
fn protos() -> Prototypes {
    let mut p = t::protos();
    let mut tiles: Vec<(String, TileProto)> = (0..p.tiles.len()).map(|i| (p.tiles.name(i).to_string(), p.tiles[i].clone())).collect();
    for name in ["zz-fill", "zz-flags", "zz-stripes-a", "zz-stripes-b"] {
        tiles.push((name.into(), TileProto { mask: 0, ground: 7, swallows: false, holds: true }));
    }
    p.tiles = Table::new(tiles).unwrap();
    p.index();
    let tile = |n: &str| p.tile(n).unwrap();
    let item = |n: &str| p.item(n).unwrap();
    let dry: Vec<TileId> = (0..p.tiles.len()).map(|i| TileId(i as u16)).filter(|t| p.tiles[t.idx()].mask & 1 == 0).collect();
    let lays = |t: &str, on: Vec<TileId>| Lays { tile: tile(t), on, space: false };
    let made = |i: &str, ground: bool, next: &str| Floor { item: item(i), count: 1, ground, next: tile(next) };
    let mut f = tp_sim::floors::FloorProtos::default();
    f.lays = [(item(FILL), lays("zz-fill", vec![tile("bog")])), (item(FLAGS), lays("zz-flags", dry.clone())), (item(STRIPES), lays("zz-stripes-a", dry))].into();
    f.made = [
        (tile("zz-fill"), made(FILL, true, "zz-fill")),
        (tile("zz-flags"), made(FLAGS, false, "zz-flags")),
        (tile("zz-stripes-a"), made(STRIPES, false, "zz-stripes-b")),
        (tile("zz-stripes-b"), made(STRIPES, false, "zz-stripes-a")),
    ]
    .into();
    p.extra.floors = f;
    p
}

struct Yard(Driver);

impl Yard {
    /// Bog in the western half of the first chunk, turf in the eastern.
    fn new() -> Yard {
        let mut b = t::builder(Arc::new(protos()), 5);
        b.surface("", Pos::default(), Day::default());
        b.free_power(S);
        let [bog, turf] = ["bog", "turf"].map(|n| b.protos().tile(n).unwrap());
        for cx in 0..2 {
            b.tiles(S, cx, 0, &(0..1024).map(|i| if cx == 0 && i % 32 < 16 { bog } else { turf }).collect::<Vec<_>>());
        }
        let mut d = Driver::new(protos()).resume(b.finish());
        d.events();
        Yard(d)
    }
    fn lay_all(&mut self, item: &str, turns: u8, tiles: &[(i32, i32)]) -> String {
        let item = self.0.world.protos().item(item).unwrap();
        let quality = self.0.world.protos().quality("b-fine").unwrap();
        self.act(ActionKind::LayFloor { surface: S, item, quality, turns, tiles: tiles.iter().map(|t| Pos::new(t.0, t.1)).collect() })
    }
    fn lay(&mut self, item: &str, x: i32, y: i32) -> String {
        self.lay_all(item, 0, &[(x, y)])
    }
    fn take(&mut self, x: i32, y: i32) -> String {
        self.act(ActionKind::TakeFloor { surface: S, tiles: vec![Pos::new(x, y)] })
    }
    /// What it says, in short: what comes back, or that it was refused.
    fn act(&mut self, kind: ActionKind) -> String {
        self.0.act(kind);
        self.0.run(1);
        let protos = self.0.world.protos().clone();
        let mut said: Vec<String> = vec![];
        for e in self.0.events() {
            match e {
                Event::GiveItems { stack, .. } => {
                    let fine = if stack.quality == protos.base_quality() { "" } else { "fine " };
                    said.push(format!("{} {fine}{}", stack.count, protos.items.name(stack.item.idx())));
                }
                Event::ActionRejected { reason, .. } => said.push(format!("refused {reason}")),
                _ => {}
            }
        }
        said.join(", ")
    }
    /// The tile and what lies under it, down to the ground.
    fn ground(&self, x: i32, y: i32) -> String {
        let (tile, under) = self.0.world.surface(S).unwrap().floor(x, y);
        let all = [tile, under.0, under.1];
        let names = all.iter().filter(|t| t.is_some()).map(|t| self.0.world.protos().tiles.name(t.idx()).trim_start_matches("zz-"));
        names.collect::<Vec<_>>().join(" on ")
    }
}

/// `Reject::Blocked` and `Reject::NotSupported`.
const REFUSED: &str = "refused 4";
const NOTHING_TO_TAKE: &str = "refused 5";

#[test]
fn what_goes_on_what() {
    let mut y = Yard::new();
    assert_eq!((y.lay(FILL, 20, 0).as_str(), y.ground(20, 0).as_str()), (REFUSED, "turf"));
    assert_eq!((y.lay(FLAGS, 3, 0).as_str(), y.ground(3, 0).as_str()), (REFUSED, "bog"));
    assert_eq!((y.lay(FLAGS, 20, 0).as_str(), y.ground(20, 0).as_str()), ("", "flags on turf"));
    assert_eq!((y.lay(FILL, 3, 0).as_str(), y.ground(3, 0).as_str()), ("", "fill on bog"));
    assert_eq!((y.lay(FILL, 3, 0).as_str(), y.ground(3, 0).as_str()), (REFUSED, "fill on bog"));
    assert_eq!((y.lay(FLAGS, 3, 0).as_str(), y.ground(3, 0).as_str()), ("", "flags on fill on bog"));
    // A floor takes the place of a floor, which comes back.
    assert_eq!((y.lay(STRIPES, 3, 0).as_str(), y.ground(3, 0).as_str()), ("1 ratchet", "stripes-a on fill on bog"));
    assert_eq!((y.lay(STRIPES, 3, 0).as_str(), y.ground(3, 0).as_str()), (REFUSED, "stripes-a on fill on bog"));
    assert_eq!((y.lay_all(STRIPES, 1, &[(3, 0)]).as_str(), y.ground(3, 0).as_str()), ("1 plate-blank", "stripes-b on fill on bog"));
    // Nobody has surveyed that.
    assert_eq!(y.lay(FLAGS, 3, 100), REFUSED);
}

#[test]
fn taken_up_one_by_one() {
    let mut y = Yard::new();
    y.lay(FILL, 3, 0);
    y.lay(FLAGS, 3, 0);
    y.lay(FLAGS, 20, 0);
    assert_eq!((y.take(3, 0).as_str(), y.ground(3, 0).as_str()), ("1 ratchet", "fill on bog"));
    assert_eq!((y.take(3, 0).as_str(), y.ground(3, 0).as_str()), ("1 murk-lump", "bog"));
    assert_eq!((y.take(3, 0).as_str(), y.ground(3, 0).as_str()), (NOTHING_TO_TAKE, "bog"));
    assert_eq!((y.take(20, 0).as_str(), y.ground(20, 0).as_str()), ("1 ratchet", "turf"));
}

#[test]
fn many_at_once() {
    let mut y = Yard::new();
    // Three of bog, one of them named twice, and two of turf.
    assert_eq!(y.lay_all(FILL, 0, &[(14, 0), (15, 0), (13, 0), (13, 0), (16, 0), (17, 0)]), "3 fine murk-lump");
    assert_eq!([13, 14, 15, 16].map(|x| y.ground(x, 0)), ["fill on bog", "fill on bog", "fill on bog", "turf"]);
    // Over the border of two chunks, each of which is announced once.
    y.0.act(ActionKind::LayFloor {
        surface: S, item: y.0.world.protos().item(FLAGS).unwrap(), quality: QualityId(0), turns: 0, tiles: (28..36).map(|x| Pos::new(x, 5)).collect(),
    });
    y.0.run(1);
    let changed: Vec<_> = y.0.events().into_iter().filter(|e| matches!(e, Event::TilesChanged { .. })).collect();
    assert_eq!(changed, [Event::TilesChanged { surface: S, cx: 0, cy: 0 }, Event::TilesChanged { surface: S, cx: 1, cy: 0 }]);
}

#[test]
fn what_stands_there_keeps_its_ground() {
    let mut y = Yard::new();
    for x in 2..6 {
        y.lay(FILL, x, 3);
        y.lay(FLAGS, x, 3);
    }
    y.0.build("crate", 3, 3);
    y.0.run(1);
    y.0.events();
    // Paving comes up from under a chest, as the ground below bears it; the ground itself does not.
    assert_eq!((y.take(3, 3).as_str(), y.ground(3, 3).as_str()), ("1 ratchet", "fill on bog"));
    assert_eq!((y.take(3, 3).as_str(), y.ground(3, 3).as_str()), (REFUSED, "fill on bog"));
    // And can be laid under it again.
    assert_eq!((y.lay(FLAGS, 3, 3).as_str(), y.ground(3, 3).as_str()), ("", "flags on fill on bog"));
    // Something lies there.
    y.take(5, 3);
    y.0.build("bin", 20, 3);
    let mut b = Driver::new(protos()).resume(World::load(&y.0.world.save()).unwrap());
    std::mem::swap(&mut b, &mut y.0);
    y.0.run(1);
    y.0.events();
    let chest = y.0.at(3, 3);
    y.0.put(chest, role::MAIN, "ratchet", 1);
    y.0.run(1);
    y.0.events();
    assert_eq!(y.0.count(chest, role::MAIN, "ratchet"), 1);
    assert_eq!((y.take(5, 3).as_str(), y.ground(5, 3).as_str()), ("1 murk-lump", "bog"));
}

/// An item on the ground would sink.
#[test]
fn what_lies_there_too() {
    let mut b = t::builder(Arc::new(protos()), 5);
    b.surface("", Pos::default(), Day::default());
    let [bog, fill] = ["bog", "zz-fill"].map(|n| b.protos().tile(n).unwrap());
    let item = b.protos().item("ratchet").unwrap();
    b.tiles(S, 0, 0, &[fill; 1024]);
    b.under(S, 0, 0, &[(0, (bog, TileId::NONE)), (1, (bog, TileId::NONE))]);
    b.lay(S, Pos::new(FX / 2, FX / 2), ItemStack { item, quality: QualityId(0), count: 1 });
    let mut y = Yard(Driver::new(protos()).resume(b.finish()));
    y.0.events();
    assert_eq!((y.take(0, 0).as_str(), y.ground(0, 0).as_str()), (REFUSED, "fill on bog"));
    assert_eq!((y.take(1, 0).as_str(), y.ground(1, 0).as_str()), ("1 murk-lump", "bog"));
    // Nobody knows what lies under the others.
    assert_eq!(y.take(2, 0), NOTHING_TO_TAKE);
}

#[test]
fn layers_are_saved_and_forgotten() {
    let mut y = Yard::new();
    y.lay(FILL, 3, 0);
    y.lay(FLAGS, 3, 0);
    y.lay(FILL, 4, 0);
    let again = World::load(&y.0.world.save()).unwrap();
    assert_eq!(again.checksum(), y.0.world.checksum());
    y.0 = Driver::new(protos()).resume(again);
    assert_eq!(y.ground(3, 0), "flags on fill on bog");
    // The whole field is set anew: only what changes loses what is under it.
    let mut tiles = y.0.world.surface(S).unwrap().chunk(0, 0).unwrap().tiles.clone();
    tiles[3] = y.0.world.protos().tile("turf").unwrap();
    y.act(ActionKind::SetTiles { surface: S, cx: 0, cy: 0, tiles });
    assert_eq!((y.ground(3, 0).as_str(), y.ground(4, 0).as_str()), ("turf", "fill on bog"));
}
