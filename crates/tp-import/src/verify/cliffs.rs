//! Every cliff in its place, running the way it ran.

use super::*;
use tp_sim::view::shape::CLIFF;

#[derive(Default)]
pub(super) struct Seen {
    given: BTreeMap<(SurfaceId, Pos, EntityProtoId), String>,
}

impl Check<'_> {
    pub(super) fn cliff(&mut self, e: &Entity<'_>) {
        if let Class::Scenery { cliff: Some(way), .. } = &e.class {
            self.cliffs.given.insert((self.fights.surface, e.pos, e.proto), way.to_string());
        }
    }

    pub(super) fn cliffs(&mut self) {
        let w = &self.to.world;
        let mut ours: BTreeMap<_, u8> = w.cliffs().filter_map(|(id, way)| w.entities().info(id).map(|i| ((i.surface, i.pos, i.proto), way))).collect();
        for (at, want) in std::mem::take(&mut self.cliffs.given) {
            let way = ours.remove(&at).map_or("nothing", |n| CLIFF[n as usize - 1]);
            self.out.check("cliffs, their place and the way they run", way == want, || format!("{way} instead of {want} at {:?}", at.1));
        }
        self.out.check("cliffs, their place and the way they run", ours.is_empty(), || format!("{} that the source has not", ours.len()));
    }
}
