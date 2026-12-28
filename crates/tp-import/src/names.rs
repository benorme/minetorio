//! Name to dense id lookup for everything a bundle can mention.
//!
//! All ids are those of [`tp_sim::Prototypes`]; the tables here only add a hash
//! index, because a bundle asks for millions of names.

use crate::protos;
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::hash::{BuildHasherDefault, Hasher};
use tp_base::*;
use std::sync::Arc;
use tp_sim::proto::ResourceId;
use tp_sim::{Day, Prototypes};

pub use tp_sim::proto::{
    AmmoCategoryId, AsteroidChunkId, EquipmentId, KindId as TypeId, LocationId, RouteId, TechId, VirtualSignalId,
};

/// Short-string hash: multiply and rotate over 8-byte words. Maps using it are only ever
/// looked up, never iterated.
#[derive(Default)]
pub struct NameHasher(u64);
impl Hasher for NameHasher {
    fn write(&mut self, bytes: &[u8]) {
        for c in bytes.chunks(8) {
            let mut w = [0u8; 8];
            w[..c.len()].copy_from_slice(c);
            self.0 = (self.0.rotate_left(5) ^ u64::from_le_bytes(w)).wrapping_mul(0x517C_C1B7_2722_0A95);
        }
    }
    fn finish(&self) -> u64 {
        self.0 ^ (self.0 >> 32)
    }
}

/// Sorted names with a hash index over them.
#[derive(Default)]
pub struct NameTable {
    names: Vec<String>,
    index: HashMap<String, u16, BuildHasherDefault<NameHasher>>,
}
impl NameTable {
    /// Keeps the given order; the position is the id.
    fn ordered<'a>(names: impl Iterator<Item = &'a str>) -> NameTable {
        let names: Vec<String> = names.map(str::to_string).collect();
        let index = names.iter().enumerate().map(|(i, n)| (n.clone(), i as u16)).collect();
        NameTable { names, index }
    }
    fn sorted<'a>(names: impl Iterator<Item = &'a str>) -> NameTable {
        let set: BTreeSet<&str> = names.collect();
        NameTable::ordered(set.into_iter())
    }
    #[inline]
    pub fn find(&self, name: &str) -> Option<u16> {
        self.index.get(name).copied()
    }
    /// The name of an id, or `"?"` for none.
    pub fn name(&self, id: u16) -> &str {
        self.names.get(id as usize).map_or("?", String::as_str)
    }
    pub fn len(&self) -> usize {
        self.names.len()
    }
    pub fn is_empty(&self) -> bool {
        self.names.is_empty()
    }
}

/// `defines.json`: enum path ("control_behavior.type") to its members.
#[derive(Default)]
pub struct Defines(BTreeMap<String, Vec<(String, i64)>>);
impl Defines {
    pub fn from_value(v: &Value) -> Defines {
        let mut d = Defines::default();
        d.add(String::new(), v);
        d
    }
    fn add(&mut self, path: String, v: &Value) {
        for (key, item) in v.as_object().into_iter().flatten() {
            if let Some(n) = item.as_i64() {
                self.0.entry(path.clone()).or_default().push((key.clone(), n));
            } else {
                let sub = if path.is_empty() { key.clone() } else { format!("{path}.{key}") };
                self.add(sub, item);
            }
        }
    }
    /// Every name a number has in an enum.
    pub fn names(&self, path: &str, number: i64) -> impl Iterator<Item = &str> {
        self.0.get(path).into_iter().flatten().filter(move |e| e.1 == number).map(|e| e.0.as_str())
    }
    pub fn has(&self, path: &str, name: &str) -> bool {
        self.0.get(path).is_some_and(|l| l.iter().any(|e| e.0 == name))
    }
}

#[derive(Default)]
pub struct Names {
    pub protos: Arc<Prototypes>,
    pub defines: Defines,
    pub items: NameTable,
    pub fluids: NameTable,
    pub recipes: NameTable,
    pub qualities: NameTable,
    pub tiles: NameTable,
    pub entities: NameTable,
    pub types: NameTable,
    pub technologies: NameTable,
    pub virtual_signals: NameTable,
    pub equipment: NameTable,
    pub asteroid_chunks: NameTable,
    pub locations: NameTable,
    pub routes: NameTable,
    pub ammo_categories: NameTable,
    /// In the order of `forces.jsonl`.
    pub forces: NameTable,
    /// `defines.entity_status`, looked up once per entity.
    pub statuses: NameTable,
    /// What an omitted quality and an omitted force stand for.
    pub normal: QualityId,
    pub neutral: ForceId,
    /// Solar power in orbit of each location, percent.
    pub orbit_sun: Vec<f64>,
    /// The deposit each entity prototype of that sort stands for.
    pub deposits: Vec<ResourceId>,
}

impl Names {
    /// What sort of entity a prototype is.
    pub fn type_of(&self, p: EntityProtoId) -> TypeId {
        self.protos.entities.get(p.idx()).map_or(TypeId::NONE, |e| e.kind)
    }

    /// `light` is `daylight` of the manifest: when it gets dark where nobody has
    /// changed it. Exports before 28 December 2026 have none.
    pub fn lit(mut self, light: &Value) -> Names {
        let at = ["dusk", "evening", "morning", "dawn"].map(|k| light[k].as_f64().map(crate::load::part_of_day));
        if let ([Some(dusk), Some(evening), Some(morning), Some(dawn)], Some(p)) = (at, Arc::get_mut(&mut self.protos)) {
            if dusk <= evening && evening <= morning && morning <= dawn {
                p.extra.day = Day { dusk, evening, morning, dawn, ..p.extra.day };
            }
        }
        self
    }

    /// `dump` is the text of `prototypes.json`; `forces` are the force names in
    /// file order.
    /// `footprints` is `footprints.json`, the game's word on how entities stand.
    /// `combat` is `combat.json` and the `map_settings` of the manifest, since
    /// format 3.
    pub fn new(dump: &str, defines: &Value, footprints: &Value, forces: &[String], combat: Option<(&Value, &Value)>) -> Result<Names, String> {
        let root = crate::slim::parse(dump).map_err(|e| e.to_string())?;
        let mut protos = protos::from_value(&root)?;
        let sun = |n: &str| ["planet", "space-location"].iter().find_map(|k| root[*k][n]["solar_power_in_space"].as_f64());
        let orbit_sun = protos.locations.iter().map(|l| sun(l.0).unwrap_or(100.0)).collect();
        for (name, f) in footprints.as_object().into_iter().flatten() {
            let side = |i: usize| f["tiles"][i].as_u64().and_then(|n| u8::try_from(n).ok()).filter(|n| *n > 0);
            let (Some(w), Some(h)) = (side(0), side(1)) else { return Err(format!("{name}: bad footprint")) };
            let turns = f["turns"].as_bool().unwrap_or(false);
            protos.entities.edit(name, |e| (e.w, e.h, e.turns) = (w, h, turns));
        }
        if let Some((numbers, rules)) = combat {
            protos::combat::fill(&mut protos, &root, numbers, rules)?;
        }
        fn table<T>(t: &tp_sim::proto::Table<T>) -> NameTable {
            NameTable::ordered(t.iter().map(|e| e.0))
        }
        let mut n = Names {
            items: table(&protos.items),
            fluids: table(&protos.fluids),
            recipes: table(&protos.recipes),
            qualities: table(&protos.qualities),
            tiles: table(&protos.tiles),
            entities: table(&protos.entities),
            types: table(&protos.kinds),
            technologies: table(&protos.techs),
            virtual_signals: table(&protos.virtual_signals),
            equipment: table(&protos.equipment),
            asteroid_chunks: table(&protos.asteroid_chunks),
            locations: table(&protos.locations),
            routes: table(&protos.routes),
            ammo_categories: table(&protos.ammo_categories),
            forces: NameTable::ordered(forces.iter().map(String::as_str)),
            orbit_sun,
            deposits: protos.entities.iter().map(|e| protos.resource(e.0).unwrap_or(ResourceId::NONE)).collect(),
            defines: Defines::from_value(defines),
            protos: Arc::new(protos),
            ..Default::default()
        };
        let statuses = n.defines.0.get("entity_status").into_iter().flatten().map(|e| e.0.as_str());
        n.statuses = NameTable::sorted(statuses);
        n.normal = n.qualities.find("normal").map_or(QualityId::NONE, |i| QualityId(i as u8));
        n.neutral = n.forces.find("neutral").map_or(ForceId::NONE, |i| ForceId(i as u8));
        Ok(n)
    }
}
