//! More invented prototypes, for circuits. For tests and benchmarks only.

use crate::control::device;
use crate::proto::*;
use crate::signals::{special, VirtualProto};
use crate::world::World;
use tp_base::*;

/// [`crate::testing::protos`] with circuit devices, a tank and named signals.
pub fn protos() -> Prototypes {
    let mut p = crate::testing::protos();
    let electric = EnergySource { kind: source::ELECTRIC, effectivity: BP as u32, ..Default::default() };
    let unit = |n: &str, h: u8, kind: u8, usage: u64, source: EnergySource| {
        let data = EntityData::Device { kind, usage, source, reach: 9 * FX };
        (n.to_string(), EntityProto { w: 1, h, kind: KindId::NONE, turns: true, solid: true, mask: 1, mined: vec![], fluid_boxes: vec![], group: 0, data })
    };
    let mut rows: Vec<_> = p.entities.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    let kw = |n: u64| n * parse_energy("1kW").unwrap();
    rows.push(unit("teller", 1, device::CONSTANT, 0, EnergySource::default()));
    rows.push(unit("reckoner", 2, device::ARITHMETIC, kw(1), electric));
    rows.push(unit("judge", 2, device::DECIDER, kw(1), electric));
    rows.push(unit("picker", 2, device::SELECTOR, kw(1), electric));
    rows.push(unit("glim", 1, device::LAMP, kw(5), electric));
    rows.push(unit("breaker", 2, device::SWITCH, 0, EnergySource::default()));
    rows.push(unit("klaxon", 1, device::SPEAKER, kw(2), electric));
    rows.push(unit("slate", 1, device::PANEL, 0, EnergySource::default()));
    p.entities = Table::new(rows).unwrap();
    let plain = VirtualProto::default();
    let hue = |colour| VirtualProto { is_colour: true, colour, ..plain };
    let any = |special| VirtualProto { special, ..plain };
    p.signals.virtuals = Table::new(vec![
        ("sig-a".into(), plain),
        ("sig-b".into(), plain),
        ("sig-c".into(), plain),
        ("sig-teal".into(), hue(0x00_8080)),
        ("sig-umber".into(), hue(0x63_5147)),
        ("sig-each".into(), any(special::EACH)),
        ("sig-any".into(), any(special::ANYTHING)),
        ("sig-every".into(), any(special::EVERYTHING)),
    ])
    .unwrap();
    p.index();
    p
}

/// What the fluid stage will report for a tank.
pub fn tank_reading(w: &mut World, id: EntityId, fluid: FluidId, amount: i32, degrees: i32) {
    w.set_tank_reading(id, fluid, amount, degrees);
}
