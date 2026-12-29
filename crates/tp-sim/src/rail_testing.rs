//! For tests and benchmarks only: invented rail prototypes and a pen that lays
//! track piece after piece.

use crate::proto::*;
use crate::rail_geom::{shape, signal_joints, stop_joint, track, RailEnd};
use crate::testing::protos;
use tp_base::*;

/// The small test set plus track, signals, stops and rolling stock.
pub fn rail_protos() -> Prototypes {
    with_rails(protos())
}

/// Any test set plus those, and what they are laid with.
pub fn with_rails(p: Prototypes) -> Prototypes {
    let mut p = bare_rails(p);
    // One item lays them all; what a longer piece costs is what one gets for it.
    let mut items: Vec<(String, ItemProto)> = p.items.iter().map(|(n, i)| (n.into(), i.clone())).collect();
    items.push(("tie-stock".into(), ItemProto { stack_size: 100, places: p.entity("tieway").unwrap(), ..Default::default() }));
    items.extend(["tub", "hauler"].map(|n| (n.to_string(), ItemProto { stack_size: 5, places: p.entity(n).unwrap(), ..Default::default() })));
    p.items = Table::new(items).unwrap();
    let stock = ItemId(p.items.find("tie-stock").unwrap() as u16);
    let mut rows: Vec<_> = p.entities.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    for (n, e) in rows.iter_mut().filter(|r| r.0.contains("tieway")) {
        let price = if n.contains("slant") { 2 } else if n.ends_with("ease") || n.ends_with("bend") { 3 } else if n.contains("climb") { 8 } else { 1 };
        e.mined = vec![Product::plain(stock, price)];
    }
    p.entities = Table::new(rows).unwrap();
    p.index();
    p
}

/// Any test set plus those by themselves: no item lays them.
pub fn bare_rails(mut p: Prototypes) -> Prototypes {
    let mut rows: Vec<_> = p.entities.iter().map(|(n, e)| (n.to_string(), e.clone())).collect();
    // An arm that needs no power.
    let mut crank = rows.iter().find(|r| r.0 == "claw").unwrap().1.clone();
    if let EntityData::Inserter { source, .. } = &mut crank.data {
        *source = EnergySource::default();
    }
    rows.push(("claw-crank".into(), crank));
    let mut add = |n: &str, w: u8, h: u8, solid: bool, data: EntityData| {
        rows.push((n.into(), EntityProto {
            w, h, kind: Default::default(), turns: true, solid, mask: 1, mined: vec![], fluid_boxes: vec![], group: 0, data,
        }));
    };
    for (n, w, h, kind) in [
        ("tieway", 2, 2, track::STRAIGHT),
        ("tieway-slant", 2, 4, track::HALF_DIAGONAL),
        ("tieway-ease", 2, 4, track::CURVE_A),
        ("tieway-bend", 4, 4, track::CURVE_B),
        ("tieway-climb", 2, 16, track::RAMP),
    ] {
        add(n, w, h, false, EntityData::Track { kind, elevated: false });
        if kind != track::RAMP {
            add(&format!("high-{n}"), w, h, false, EntityData::Track { kind, elevated: true });
        }
    }
    add("lamp", 1, 1, true, EntityData::RailSignal { chain: false });
    add("lamp-linked", 1, 1, true, EntityData::RailSignal { chain: true });
    add("halt", 2, 2, true, EntityData::TrainStop {});
    let one = tp_rail::Q16;
    let car = StockProto {
        kind: stock::CARGO,
        weight: 1100,
        braking_q16: 4 * one,
        friction_q16: one / 3,
        air_q16: one / 90,
        joint_distance: 1024,
        connection_distance: 768,
        slots: 10,
        ..Default::default()
    };
    let hauler = StockProto {
        kind: stock::ENGINE,
        weight: 1900,
        max_speed: tp_rail::SPEED_ONE,
        braking_q16: 9 * one,
        usage: parse_energy("540kW").unwrap(),
        source: EnergySource {
            kind: source::BURNER,
            effectivity: BP as u32,
            fuel_mask: 1,
            fuel_slots: 2,
            burnt_slots: 1,
            drain: 0,
            start: 0,
        },
        slots: 0,
        ..car.clone()
    };
    add("tub", 2, 6, false, EntityData::Stock { s: car.clone() });
    add("bowser", 2, 6, false, EntityData::Stock { s: StockProto { kind: stock::FLUID, slots: 0, capacity: 900 * FLUID_ONE, ..car } });
    add("hauler", 2, 6, false, EntityData::Stock { s: hauler });
    p.entities = Table::new(rows).unwrap();
    p.index();
    p
}

#[derive(Clone, Debug)]
pub struct Laid {
    pub name: String,
    pub pos: Pos,
    pub dir: Dir,
}

/// Lays track from a point, heading somewhere.
#[derive(Clone, Debug)]
pub struct Pen {
    pub at: Pos,
    pub heading: Dir,
    pub high: bool,
    pub laid: Vec<Laid>,
}

impl Pen {
    /// Tile coordinates of a joint.
    pub fn new(x: i32, y: i32, heading: Dir) -> Pen {
        Pen { at: Pos::new(x * FX, y * FX), heading, high: false, laid: vec![] }
    }
    fn put(&mut self, name: String, pos: Pos, dir: Dir) {
        self.laid.push(Laid { name, pos, dir });
    }
    /// One piece that leaves here and turns by `turn` sixteenths.
    pub fn piece(&mut self, name: &str, kind: u8, turn: i8) -> &mut Self {
        let out = Dir((self.heading.0 as i8 + turn).rem_euclid(16) as u8);
        let back = Dir((self.heading.0 + 8) & 15);
        for dir in (0..16).map(Dir) {
            let Some((ends, _)) = shape(kind, self.high && kind != track::RAMP, dir) else { continue };
            for (a, b) in [(0, 1), (1, 0)] {
                let level = kind != track::RAMP || (ends[a].layer == 1) == self.high;
                if ends[a].dir == back && ends[b].dir == out && level {
                    let pos = Pos::new(self.at.x - ends[a].pos.x, self.at.y - ends[a].pos.y);
                    let up = if self.high && kind != track::RAMP { "high-" } else { "" };
                    self.put(format!("{up}{name}"), pos, dir);
                    self.at = ends[b].moved(pos).pos;
                    self.heading = out;
                    self.high = ends[b].layer == 1;
                    return self;
                }
            }
        }
        panic!("no such piece from {:?}", self.heading)
    }
    pub fn ahead(&mut self, n: u32) -> &mut Self {
        for _ in 0..n {
            match self.heading.0 & 1 {
                0 => self.piece("tieway", track::STRAIGHT, 0),
                _ => self.piece("tieway-slant", track::HALF_DIAGONAL, 0),
            };
        }
        self
    }
    /// An eighth of a turn; 1 is right.
    pub fn eighth(&mut self, side: i8) -> &mut Self {
        if self.heading.is_cardinal() {
            self.piece("tieway-ease", track::CURVE_A, side).piece("tieway-bend", track::CURVE_B, side)
        } else {
            self.piece("tieway-bend", track::CURVE_B, side).piece("tieway-ease", track::CURVE_A, side)
        }
    }
    pub fn quarter(&mut self, side: i8) -> &mut Self {
        self.eighth(side).eighth(side)
    }
    pub fn climb(&mut self) -> &mut Self {
        self.piece("tieway-climb", track::RAMP, 0)
    }
    /// A signal at this joint for trains going the way of the pen.
    pub fn signal(&mut self, linked: bool) -> &mut Self {
        self.lamp(linked, self.heading)
    }
    /// The same for trains that come the other way.
    pub fn signal_back(&mut self, linked: bool) -> &mut Self {
        self.lamp(linked, Dir((self.heading.0 + 8) & 15))
    }
    fn lamp(&mut self, linked: bool, way: Dir) -> &mut Self {
        let dir = Dir((way.0 + 8) & 15);
        let d = signal_joints(dir).0[0].expect("the first always exists");
        let pos = Pos::new(self.at.x - d.x, self.at.y - d.y);
        self.put(if linked { "lamp-linked" } else { "lamp" }.into(), pos, dir);
        self
    }
    /// A stop whose trains end at this joint. Lay a straight piece first.
    pub fn stop(&mut self) -> &mut Self {
        let d = stop_joint(self.heading);
        self.put("halt".into(), Pos::new(self.at.x - d.x, self.at.y - d.y), self.heading);
        self
    }
    pub fn end(&self) -> RailEnd {
        RailEnd { pos: self.at, dir: self.heading, layer: self.high as u8 }
    }
}
