//! Invented robots, roboports and logistic chests on top of
//! `testing::protos`. For tests and benchmarks only.

use crate::proto::*;
use crate::testing;
use tp_base::*;

/// Tiles per tick of both robots.
pub const SPEED: f64 = 0.125;
pub const PAYLOAD: u32 = 2;
pub const BATTERY: u64 = 1_000_000_000_000;
/// Per pad and tick: a full charge takes 500 ticks.
pub const CHARGE_RATE: u64 = BATTERY / 500;

/// Items sort after those of `testing::protos`, whose ids thus stay.
pub fn protos() -> Prototypes {
    let mut p = testing::protos();
    let electric = EnergySource { kind: source::ELECTRIC, effectivity: BP as u32, ..Default::default() };
    let robot = |construction: bool| RobotProto {
        construction,
        speed: SPEED,
        max_speed: 0.0,
        max_energy: BATTERY,
        energy_per_tick: BATTERY / 100_000,
        energy_per_tile: BATTERY / 1000,
        slow: 0.25,
        min_to_charge: 0.2,
        max_to_charge: 0.9,
        payload: PAYLOAD,
        max_payload: 0,
    };
    let nest = RoboportProto {
        logistic_radius: 20 * FX,
        connection_radius: 20 * FX,
        construction_radius: 40 * FX,
        approach: 4 * FX as u32,
        usage: 1_000_000,
        charge_rate: CHARGE_RATE,
        pads: vec![Pos::new(-300, -200), Pos::new(300, -200), Pos::new(-300, 200), Pos::new(300, 200)],
        robot_slots: 4,
        material_slots: 2,
        kits: vec![ItemId(0)],
        source: electric,
    };
    let bin = |logistic: u8| EntityData::Chest { slots: 12, logistic };
    // Name, edge, data, and the item it is built from, which mining returns.
    let new: Vec<(&str, u8, EntityData)> = vec![
        ("zz-nest", 4, EntityData::Roboport { r: nest }),
        ("zz-porter", 1, EntityData::Robot { r: robot(false) }),
        ("zz-mason", 1, EntityData::Robot { r: robot(true) }),
        ("zz-bin-offer", 1, bin(1)),
        ("zz-bin-shed", 1, bin(2)),
        ("zz-bin-keep", 1, bin(3)),
        ("zz-bin-stock", 1, bin(4)),
        ("zz-bin-call", 1, bin(5)),
        ("zz-post", 1, EntityData::Inert {}),
    ];
    let mut items: Vec<(String, ItemProto)> = p.items.iter().map(|(n, i)| (n.into(), i.clone())).collect();
    items.extend(new.iter().map(|e| (e.0.into(), ItemProto { stack_size: 50, ..Default::default() })));
    let names = Table::new(items.clone()).expect("unique names");
    let mut rows: Vec<(String, EntityProto)> = p.entities.iter().map(|(n, e)| (n.into(), e.clone())).collect();
    for (name, w, data) in new {
        let mined = vec![Product::plain(ItemId(names.find(name).expect("just added") as u16), 1)];
        rows.push((name.into(), EntityProto { w, h: w, solid: true, mask: 1, mined, fluid_boxes: vec![], group: 0, data, kind: Default::default(), turns: Default::default() }));
    }
    p.entities = Table::new(rows).expect("unique names");
    for (name, item) in &mut items {
        if name.starts_with("zz-") {
            item.places = p.entity(name).expect("same name");
        }
    }
    p.items = Table::new(items).expect("unique names");
    for bin in ["zz-bin-stock", "zz-bin-call"] {
        p.trash_slots.insert(p.entity(bin).expect("just added"), 4);
    }
    p.index();
    p
}
