//! Name to dense id lookup for everything a bundle can mention.
//!
//! Items, fluids, recipes, qualities, tiles and entities use the ids of
//! [`tp_sim::Prototypes`]. The other kinds have no table in the sim yet; they
//! get ids here by the same rule (sorted name), so every peer agrees.

use crate::protos;
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::hash::{BuildHasherDefault, Hasher};
use tp_base::*;
use tp_sim::Prototypes;

dense_id!(/// Prototype category of an entity ("inserter", "tree", ...).
    TypeId, u16);
dense_id!(TechId, u16);
dense_id!(VirtualSignalId, u16);
dense_id!(EquipmentId, u16);
dense_id!(AsteroidChunkId, u16);
dense_id!(/// A planet or another place a platform can stop at.
    LocationId, u16);
dense_id!(RouteId, u16);
dense_id!(AmmoCategoryId, u16);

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
    pub protos: Prototypes,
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
    /// Prototype category of each entity prototype.
    pub type_of: Vec<TypeId>,
}

impl Names {
    /// `dump` is the text of `prototypes.json`; `forces` are the force names in
    /// file order.
    pub fn new(dump: &str, defines: &Value, forces: &[String]) -> Result<Names, String> {
        let root = crate::slim::parse(dump).map_err(|e| e.to_string())?;
        let protos = protos::from_value(&root)?;
        let names_in = |kinds: &[&str]| {
            NameTable::sorted(kinds.iter().filter_map(|k| root[*k].as_object()).flatten().map(|e| e.0.as_str()))
        };
        let all = root.as_object().ok_or("the dump is not an object")?;
        let gear: Vec<&str> = all.keys().map(String::as_str).filter(|k| k.ends_with("equipment")).collect();
        let types = NameTable::sorted(protos::entity_kinds());
        let mut n = Names {
            items: NameTable::ordered(protos.items.iter().map(|e| e.0)),
            fluids: NameTable::ordered(protos.fluids.iter().map(|e| e.0)),
            recipes: NameTable::ordered(protos.recipes.iter().map(|e| e.0)),
            qualities: NameTable::ordered(protos.qualities.iter().map(|e| e.0)),
            tiles: NameTable::ordered(protos.tiles.iter().map(|e| e.0)),
            entities: NameTable::ordered(protos.entities.iter().map(|e| e.0)),
            technologies: names_in(&["technology"]),
            virtual_signals: names_in(&["virtual-signal"]),
            equipment: names_in(&gear),
            asteroid_chunks: names_in(&["asteroid-chunk"]),
            locations: names_in(&["planet", "space-location"]),
            routes: names_in(&["space-connection"]),
            ammo_categories: names_in(&["ammo-category"]),
            forces: NameTable::ordered(forces.iter().map(String::as_str)),
            defines: Defines::from_value(defines),
            type_of: vec![TypeId::NONE; protos.entities.len()],
            types,
            protos,
            ..Default::default()
        };
        for kind in protos::entity_kinds() {
            let id = TypeId(n.types.find(kind).unwrap_or(u16::MAX));
            for name in root[kind].as_object().into_iter().flatten().map(|e| e.0) {
                if let Some(e) = n.entities.find(name) {
                    n.type_of[e as usize] = id;
                }
            }
        }
        let statuses = n.defines.0.get("entity_status").into_iter().flatten().map(|e| e.0.as_str());
        n.statuses = NameTable::sorted(statuses);
        n.normal = n.qualities.find("normal").map_or(QualityId::NONE, |i| QualityId(i as u8));
        n.neutral = n.forces.find("neutral").map_or(ForceId::NONE, |i| ForceId(i as u8));
        Ok(n)
    }
}
