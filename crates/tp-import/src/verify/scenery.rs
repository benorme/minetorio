//! Trees, rocks and cliffs, each where it stood, and the cliffs running the way they ran.

use super::*;
use std::cmp::Ordering;
use tp_sim::view::shape::CLIFF;

type Place = (SurfaceId, EntityProtoId, Pos);

#[derive(Default)]
pub(super) struct Seen {
    given: Vec<Place>,
    cliffs: BTreeMap<Place, String>,
}

impl Check<'_> {
    pub(super) fn stands(&mut self, e: &Entity<'_>) {
        if let Class::Scenery { cliff, .. } = &e.class {
            let at = (self.fights.surface, e.proto, e.pos);
            self.scenery.given.push(at);
            if let Some(way) = cliff {
                self.scenery.cliffs.insert(at, way.to_string());
            }
        }
    }

    pub(super) fn scenery(&mut self) {
        let Seen { mut given, cliffs } = std::mem::take(&mut self.scenery);
        let w = &self.to.world;
        given.sort_unstable();
        let kinds: std::collections::BTreeSet<EntityProtoId> = given.iter().map(|g| g.1).collect();
        let mut ours: Vec<Place> = w.entities().iter().filter(|(_, i)| kinds.contains(&i.proto)).map(|(_, i)| (i.surface, i.proto, i.pos)).collect();
        ours.sort_unstable();
        let what = "trees, rocks and cliffs, each in its place";
        let (mut a, mut b) = (given.iter().peekable(), ours.iter().peekable());
        loop {
            let side = match (a.peek(), b.peek()) {
                (None, None) => break,
                (Some(_), None) => Ordering::Less,
                (None, Some(_)) => Ordering::Greater,
                (Some(x), Some(y)) => x.cmp(y),
            };
            let at = if side.is_le() { a.next() } else { None };
            let at = if side.is_ge() { b.next() } else { at };
            self.out.check(what, side.is_eq(), || format!("{at:?} is only in {}", if side.is_lt() { "the source" } else { "the world" }));
        }

        let mut ways: BTreeMap<Place, u8> = w.cliffs().filter_map(|(id, way)| w.entities().info(id).map(|i| ((i.surface, i.proto, i.pos), way))).collect();
        let what = "cliffs, the way they run";
        for (at, want) in cliffs {
            let way = ways.remove(&at).map_or("nothing", |n| CLIFF[n as usize - 1]);
            self.out.check(what, way == want, || format!("{way} instead of {want} at {:?}", at.2));
        }
        self.out.check(what, ways.is_empty(), || format!("{} that the source has not", ways.len()));
    }
}
