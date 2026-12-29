//! Surfaces whose land is made up from a seed (`tp_land`) and has no edge. A
//! chunk of one is not there until somebody has a use for it: a player comes
//! near, dirty air drifts in, a radar looks. Then it is opened, once and for all:
//! ground, ore, wells, cliffs, rocks, trees and nests, as settings and place alone decide. So a
//! world is only as large as what has been seen of it.

use crate::action::{Event, Reject};
use crate::entity::{Class, EntityInfo};
use crate::proto::*;
use crate::snap::Snap;
use crate::surface::{Day, Surface};
use crate::world::{World, EDGE};
use std::collections::{BTreeMap, VecDeque};
use std::sync::{Arc, Mutex};
use tp_base::*;
use tp_combat::MAX_FORCES;
use tp_land::{Area, Dweller, Kind, Land, Settings, GROUNDS, ROCKS, SIDE, TREES};

/// Chunks opened per tick at most. A ring of land that comes into sight is there
/// within a second, and no tick is late for it.
const OPENED: usize = 2;
/// Chunks that one action may ask for.
const ASKED: usize = 1024;
/// Ticks from one noon to the next if the prototypes do not say: twenty minutes,
/// as in Minecraft.
const DAY: u32 = 20 * 60 * 60;

impl Snap for Settings {
    fn put(&self, w: &mut Writer) {
        w.buf.extend_from_slice(&self.write());
    }
    fn get(r: &mut Reader<'_>) -> Result<Self, SnapError> {
        // Without a generation it is land of the first, and goes on as that.
        let read = if r.form() < form::LAND {
            Settings::read(&<[u8; Settings::BYTES_AT_FIRST]>::get(r)?)
        } else {
            Settings::read(&<[u8; Settings::BYTES]>::get(r)?)
        };
        read.ok_or(SnapError::Invalid("land"))
    }
    fn feed(&self, h: &mut Hasher64) {
        // Of the first it is what it was before there were others.
        h.bytes(&self.write()[..if self.generation == 0 { Settings::BYTES_AT_FIRST } else { Settings::BYTES }]);
    }
}

state_struct! {
    #[derive(Clone, Debug)]
    pub(crate) struct Made {
        settings: Settings,
        /// Whose the nests are, and the trees.
        hive: ForceId,
        wild: ForceId,
    }
}

state_struct! {
    #[derive(Default)]
    pub(crate) struct Lands {
        made: BTreeMap<SurfaceId, Made>,
        /// Chunks wanted, first come, first served. Some may be open already.
        wanted: Vec<(SurfaceId, (i32, i32))>,
    }
}

/// What the land is made of here, by the numbers `tp_land` has for it. Nothing
/// comes of what the prototypes do not know.
pub(crate) struct Stuff {
    grounds: [TileId; GROUNDS.len()],
    trees: [Option<EntityProtoId>; TREES.len()],
    dwellers: [Option<EntityProtoId>; Dweller::ALL.len()],
    rocks: [Option<EntityProtoId>; ROCKS.len()],
    cliff: Option<EntityProtoId>,
    /// And what a usual well has.
    ores: [Option<(ResourceId, u32)>; Kind::ALL.len()],
    /// Land made lately, newest last. Whoever draws a chunk looks at it before it
    /// is opened, so the tick seldom has to make any itself. It would come out
    /// the same, only later.
    made: Mutex<VecDeque<(Place, Arc<Land>)>>,
}
/// Lands of chunks kept: as many as come into sight at once.
const KEPT: usize = 256;
type Place = (SurfaceId, i32, i32);

impl Stuff {
    pub(crate) fn new(p: &Prototypes) -> Stuff {
        let entity = |name: &str, class| p.entity(name).filter(|e| p.class_of(*e) == class);
        Stuff {
            grounds: GROUNDS.map(|n| p.tile(n).unwrap_or(TileId::NONE)),
            trees: TREES.map(|n| entity(n, Class::Tree)),
            dwellers: Dweller::ALL.map(|d| entity(d.name(), if d <= Dweller::Spitters { Class::Nest } else { Class::Turret })),
            rocks: ROCKS.map(|n| entity(n, Class::Inert)),
            cliff: entity("cliff", Class::Inert),
            ores: Kind::ALL.map(|k| p.resource(k.name()).map(|r| (r, p.resources[r.idx()].normal.max(1)))),
            made: Default::default(),
        }
    }
}

/// A chunk that is not open yet, as it will be. Can be looked at without the
/// world, which has better things to do meanwhile.
pub struct Unopened {
    place: Place,
    settings: Settings,
    stuff: Arc<Stuff>,
}
impl Unopened {
    /// All tiles, row by row, and what ore is on which.
    pub fn look(&self) -> (Vec<TileId>, Vec<(u16, ResourceId, u32)>) {
        let land = self.stuff.land(&self.settings, self.place);
        (self.stuff.tiles(&land), self.stuff.ore(&self.settings, &land, self.place))
    }
}

impl Stuff {
    /// Without the lock, so that two may do the same work, but nobody waits.
    fn land(&self, s: &Settings, place: Place) -> Arc<Land> {
        let made = |m: &VecDeque<(Place, Arc<Land>)>| m.iter().rfind(|e| e.0 == place).map(|e| e.1.clone());
        if let Some(land) = self.made.lock().ok().and_then(|m| made(&m)) {
            return land;
        }
        let land = Arc::new(tp_land::land(s, place.1, place.2));
        if let Ok(mut m) = self.made.lock() {
            if m.len() == KEPT {
                m.pop_front();
            }
            m.push_back((place, land.clone()));
        }
        land
    }
    fn tiles(&self, land: &Land) -> Vec<TileId> {
        land.ground.iter().flatten().map(|g| self.grounds[*g as usize]).collect()
    }
    /// None lies under water.
    fn ore(&self, s: &Settings, land: &Land, (_, cx, cy): Place) -> Vec<(u16, ResourceId, u32)> {
        let g = tp_land::chunk(s, cx, cy);
        let dry = |i: usize| land.is_dry(i % SIDE, i / SIDE);
        let mut out = vec![];
        for (i, (k, n)) in g.kind.iter().zip(&g.amount).enumerate().filter(|(i, (k, _))| **k > 0 && dry(*i)) {
            if let Some((kind, _)) = self.ores[*k as usize - 1] {
                out.push((i as u16, kind, *n));
            }
        }
        if let Some((kind, usual)) = self.ores[Kind::Oil as usize] {
            for w in &g.wells {
                let i = w.y.rem_euclid(CHUNK) * CHUNK + w.x.rem_euclid(CHUNK);
                if !dry(i as usize) {
                    continue;
                }
                out.push((i as u16, kind, (usual as u64 * w.percent as u64 / 100).clamp(1, u32::MAX as u64) as u32));
            }
        }
        out
    }
}

impl World {
    /// A new surface whose land is made up. All in one, so that nobody ever sees it
    /// without ground.
    pub(crate) fn open_land(&mut self, name: String, settings: Settings) -> Result<(), Reject> {
        if self.surfaces.iter().any(|s| s.name == name) {
            return Err(Reject::Blocked);
        }
        if self.land_stuff.grounds.contains(&TileId::NONE) {
            return Err(Reject::BadPrototype);
        }
        let (hive, wild) = (self.force_called("enemy")?, self.force_called("neutral")?);
        self.make_neutral(wild);
        self.make_hive(hive, 0);
        let mut s = Surface::default();
        s.name = name;
        let day = self.protos.extra.day;
        s.day = Day { length: if day.length == 0 { DAY } else { day.length }, ..day };
        let surface = self.add_surface(s);
        self.lands.made.insert(surface, Made { settings, hive, wild });
        self.events.push(Event::SurfaceCreated { surface });
        Ok(())
    }
    /// The force with this name, which there is from now on.
    fn force_called(&mut self, name: &str) -> Result<ForceId, Reject> {
        if let Some(i) = self.forces.iter().position(|f| f.name == name) {
            return Ok(ForceId(i as u8));
        }
        let new = self.forces.len().max(self.sides.default.idx() + 1);
        if new >= MAX_FORCES {
            return Err(Reject::NotSupported);
        }
        let f = ForceId(new as u8);
        self.force_mut(f).name = name.into();
        Ok(f)
    }

    /// Nothing has a use for a chunk that is not on a surface with land.
    pub(crate) fn want_chunks(&mut self, surface: SurfaceId, chunks: &[(i32, i32)]) -> Result<(), Reject> {
        let edge = EDGE / (FX * CHUNK) as u32;
        if chunks.len() > ASKED || chunks.iter().any(|c| c.0.unsigned_abs() > edge || c.1.unsigned_abs() > edge) {
            return Err(Reject::Blocked);
        }
        if !self.lands.made.contains_key(&surface) {
            return Err(Reject::NoSuchSurface);
        }
        chunks.iter().for_each(|c| self.want_chunk(surface, *c));
        Ok(())
    }
    /// Something other than a player has a use for a chunk.
    pub(crate) fn want_chunk(&mut self, s: SurfaceId, (cx, cy): (i32, i32)) {
        if self.lands.made.contains_key(&s) && !self.is_open(s, cx, cy) {
            self.lands.wanted.push((s, (cx, cy)));
        }
    }
    /// The land leaves no tile of a chunk without ground.
    fn is_open(&self, s: SurfaceId, cx: i32, cy: i32) -> bool {
        self.surfaces[s.idx()].chunk(cx, cy).is_some_and(|c| c.tiles[0].is_some())
    }
    /// What a chunk will be like, if it is still to be opened.
    pub fn unopened(&self, s: SurfaceId, cx: i32, cy: i32) -> Option<Unopened> {
        let made = self.lands.made.get(&s).filter(|_| !self.is_open(s, cx, cy))?;
        Some(Unopened { place: (s, cx, cy), settings: made.settings.clone(), stuff: self.land_stuff.clone() })
    }

    pub(crate) fn open_wanted(&mut self) {
        let (mut seen, mut opened) = (0, 0);
        while opened < OPENED && seen < self.lands.wanted.len() {
            let (s, c) = self.lands.wanted[seen];
            opened += self.open_chunk(s, c) as usize;
            seen += 1;
        }
        self.lands.wanted.drain(..seen);
    }

    /// Whether it was still to be opened.
    pub(crate) fn open_chunk(&mut self, s: SurfaceId, (cx, cy): (i32, i32)) -> bool {
        let Some(Made { settings, hive, wild }) = self.lands.made.get(&s).cloned() else { return false };
        if self.is_open(s, cx, cy) {
            return false;
        }
        let stuff = self.land_stuff.clone();
        let land = stuff.land(&settings, (s, cx, cy));
        self.surfaces[s.idx()].set_tiles(cx, cy, &stuff.tiles(&land));
        let place = |i: u16| Pos::new(cx * CHUNK + i as i32 % CHUNK, cy * CHUNK + i as i32 / CHUNK);
        let ore: Vec<_> = stuff.ore(&settings, &land, (s, cx, cy)).into_iter().map(|(i, kind, n)| (place(i), (kind, n))).collect();
        self.set_ores(s, &ore);

        let plain = self.protos.plain();
        let new = |proto, pos, force| EntityInfo { surface: s, proto, pos, dir: Dir(0), quality: plain, force };
        let cliffs = land.cliffs.iter().filter_map(|c| Some((new(stuff.cliff?, c.at(), wild), Class::Inert, c.run + 1)));
        let rocks = land.rocks.iter().filter_map(|r| Some((new(stuff.rocks[r.kind as usize]?, r.at(), wild), Class::Inert, 0)));
        let trees = land.trees.iter().filter_map(|t| Some((new(stuff.trees[t.kind as usize]?, t.at(), wild), Class::Tree, 0)));
        let mut nests = vec![];
        tp_land::nests(&settings, Area::chunk(cx, cy), |n| {
            let middle = |v: i32| v * FX + FX / 2;
            nests.extend(stuff.dwellers[n.what as usize].map(|p| new(p, Pos::new(middle(n.x), middle(n.y)), hive)));
        });
        for (e, class, way) in cliffs.chain(rocks).chain(trees) {
            // Somebody may have built here over the rim of the next chunk.
            if self.placeable(&e, &[]).is_ok() {
                let id = self.place_unlinked(e, class, self.protos.entities[e.proto.idx()].solid);
                if way > 0 {
                    self.cliffs.insert(id, way);
                }
                self.site_built(EntityId::NONE, &e);
            }
        }
        self.combat.groves.remove(&(s.0, (cx, cy)));
        self.survey(s, cx, cy);
        for n in nests {
            // Where there is no room for one, there is none. Like those that creatures add, nobody built them.
            if self.placeable(&n, &[]).is_ok() {
                self.raise(n);
                self.site_built(EntityId::NONE, &n);
            }
        }
        self.events.push(Event::TilesChanged { surface: s, cx, cy });
        true
    }
}

const _: () = assert!(SIDE == CHUNK as usize);
