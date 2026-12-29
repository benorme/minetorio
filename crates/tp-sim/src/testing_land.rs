//! For tests only: prototypes with the names that `tp_land` uses.

use crate::proto::*;
use crate::surface::{Day, DAY_ONE};
use tp_land::{Dweller, Kind, GROUNDS, ROCKS, TREES};

/// The names of the land among those of the other tests.
pub fn protos() -> Prototypes {
    let mut p = crate::robot_testing::protos();
    let mut tiles: Vec<(String, TileProto)> = p.tiles.iter().map(|(n, t)| (n.into(), t.clone())).collect();
    tiles.retain(|t| !GROUNDS.contains(&t.0.as_str()));
    tiles.extend(GROUNDS.map(|n| (n.into(), TileProto { mask: n.ends_with("water") as u64, ..Default::default() })));
    p.tiles = Table::new(tiles).unwrap();
    let mut ores: Vec<(String, ResourceProto)> = p.resources.iter().map(|(n, r)| (n.into(), r.clone())).collect();
    ores.retain(|o| Kind::ALL.iter().all(|k| k.name() != o.0));
    ores.extend(Kind::ALL.map(|k| {
        let infinite = k == Kind::Oil;
        (k.name().into(), ResourceProto { normal: if infinite { 5_000 } else { 0 }, infinite, ..Default::default() })
    }));
    p.resources = Table::new(ores).unwrap();
    let mut rows: Vec<(String, EntityProto)> = p.entities.iter().map(|(n, e)| (n.into(), e.clone())).collect();
    let mut add = |n: &str, (w, h): (u8, u8), data| {
        let (mined, fluid_boxes) = (vec![], vec![]);
        rows.push((n.into(), EntityProto { w, h, solid: true, mask: 1, mined, fluid_boxes, group: 0, data, kind: KindId::NONE, turns: false }))
    };
    TREES.iter().for_each(|n| add(n, (1, 1), EntityData::Tree { stages: 4 }));
    ROCKS.iter().for_each(|n| add(n, if *n == "huge-rock" { (3, 2) } else { (2, 2) }, EntityData::Inert {}));
    add("cliff", (2, 1), EntityData::Inert {});
    for d in Dweller::ALL {
        match d {
            Dweller::Biters | Dweller::Spitters => add(d.name(), (5, 5), EntityData::Nest { spec: 0 }),
            _ => add(d.name(), (2, 2), EntityData::Turret { spec: 3, slots: 0, ammo: 0, stock: 0, fluid_per_shot: 0, source: Default::default() }),
        }
    }
    p.entities = Table::new(rows).unwrap();
    p.extra.day = Day { length: 21_000, dusk: DAY_ONE / 5, ..Day::default() };
    crate::testing_combat::add(p)
}
