//! What items lay on the ground, and what comes up again.

use super::*;
use tp_sim::floors::{Floor, Lays};

pub(super) fn fill(p: &mut Prototypes, c: &Ctx<'_>, root: &Value) {
    let tile = |v: &Value| v.as_str().and_then(|n| p.tile(n));
    let mut floors = tp_sim::floors::FloorProtos::default();
    for (name, v) in root.as_object().into_iter().flat_map(|kinds| kinds.keys()).flat_map(|kind| category(root, kind)) {
        let places = &v["place_as_tile"];
        let (Some(item), Some(tile_laid)) = (p.item(name), tile(&places["result"])) else { continue };
        let layers = places["condition"]["layers"].as_object();
        let only: Vec<TileId> = list(&places["tile_condition"]).iter().filter_map(tile).collect();
        let against = layers.map_or(0, |m| c.layers.of(m.keys().map(String::as_str)));
        // Not on ground with one of these layers, or, inverted, only on such ground.
        let wants = flag(places, "invert", false);
        let ids = (0..p.tiles.len()).map(|i| TileId(i as u16));
        let on = ids.filter(|t| (p.tiles[t.idx()].mask & against != 0) == wants && (only.is_empty() || only.contains(t))).collect();
        floors.lays.insert(item, Lays { tile: tile_laid, on, space: wants });
    }
    for (name, v) in category(root, "tile") {
        let mine = &v["minable"];
        let mined = match list(&mine["results"]).first() {
            Some(r) => (r["name"].as_str(), uint(r, "amount", 1)),
            None => (mine["result"].as_str(), uint(mine, "count", 1)),
        };
        let (Some(id), Some(item)) = (p.tile(name), mined.0.and_then(|n| p.item(n))) else { continue };
        let next = tile(&v["next_direction"]).unwrap_or(id);
        floors.made.insert(id, Floor { item, count: mined.1 as u32, ground: flag(v, "is_foundation", false), next });
    }
    p.extra.floors = floors;
}
