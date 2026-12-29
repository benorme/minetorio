//! `WorldBuilder` methods for logistic networks. Place roboports and chests
//! with `WorldBuilder::entity` and fill chests with `WorldBuilder::slot`
//! (`role::MAIN`, `role::TRASH`) like any others; what is here comes on top.
//! Robots are placed by `finish`, when every network and chest is known.

use crate::action::Reject;
use crate::build::WorldBuilder;
use crate::entity::EntityInfo;
use crate::robots::{RequestRules, RequestSection};
use crate::world::World;
use tp_base::*;
use tp_logi::*;

/// What a robot in the air is about to do.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RobotTask {
    /// Nothing known: store the cargo, charge, dock.
    Home,
    /// Pick up `stack` at a chest, then bring it to another.
    Fetch { from: EntityId, to: EntityId, stack: ItemStack },
    /// Bring the cargo to a chest.
    Bring { to: EntityId },
    /// Pick up the item for a ghost, or bring it if it is the cargo.
    Build { from: Option<EntityId>, ghost: u32 },
    /// Take a marked entity apart.
    TakeApart { entity: EntityId },
}

#[derive(Clone, Copy, Debug)]
pub struct RobotSetup {
    pub surface: SurfaceId,
    pub force: ForceId,
    /// The robot as an item.
    pub item: ItemId,
    pub quality: QualityId,
    pub pos: Pos,
    /// Micro-joules.
    pub energy: u64,
    pub cargo: ItemStack,
    pub task: RobotTask,
}

/// Robots kept back until `finish`.
#[derive(Default)]
pub(crate) struct Pending {
    docked: Vec<(EntityId, ItemStack, u64)>,
    flying: Vec<RobotSetup>,
}

impl WorldBuilder {
    /// Robots docked in a roboport. `energy`: micro-joules each, `None` for a
    /// full battery.
    pub fn docked_robots(&mut self, roboport: EntityId, robots: ItemStack, energy: Option<u64>) {
        self.robots.docked.push((roboport, robots, energy.unwrap_or(u64::MAX)));
    }
    /// Energy in a roboport's own store, micro-joules.
    pub fn roboport_energy(&mut self, roboport: EntityId, uj: u64) {
        // Nothing is lost where nothing was to be put into a port without a store.
        let ok = self.w.store_set(roboport, uj) || uj == 0;
        self.ignored += !ok as u32;
    }
    pub fn robot(&mut self, r: RobotSetup) {
        self.robots.flying.push(r);
    }
    /// Request sections of a requester or buffer chest.
    pub fn requests(&mut self, chest: EntityId, sections: Vec<RequestSection>, rules: RequestRules) -> bool {
        let ok = self.w.set_requests(chest, sections).is_ok() && self.w.set_request_rules(chest, rules).is_ok();
        self.ignored += !ok as u32;
        ok
    }
    /// The network filter of a storage chest; `None` accepts every quality.
    pub fn storage_filter(&mut self, chest: EntityId, item: ItemId, quality: Option<QualityId>) -> bool {
        let ok = self.w.set_storage_filter(chest, item, quality.unwrap_or(QualityId::NONE)).is_ok();
        self.ignored += !ok as u32;
        ok
    }
    /// A planned entity. Mark what stands in its way first.
    pub fn ghost(&mut self, info: EntityInfo) -> Result<u32, Reject> {
        self.w.place_ghost(info)
    }
    /// Mark an entity for removal by robots.
    pub fn deconstruct(&mut self, id: EntityId) {
        let ok = self.w.mark_deconstruct(id, true).is_ok();
        self.ignored += !ok as u32;
    }

    /// The last step of `finish`.
    pub(crate) fn finish_robots(&mut self) {
        let Pending { docked, flying } = std::mem::take(&mut self.robots);
        // Only told, not put to sleep: that is up to its first wake, as for a
        // chest just built.
        for l in 0..self.w.robots.chests.len() {
            self.w.chest_tidy(l);
            self.w.chest_report(l);
        }
        for (id, st, energy) in docked {
            let n = self.w.put_robots(id, st, energy).unwrap_or(0);
            self.ignored += (n < st.count) as u32;
        }
        for r in flying {
            let ok = self.w.add_robot_in_air(&r);
            self.ignored += !ok as u32;
        }
        self.w.drain_robots(None);
        self.w.events.clear();
    }
}

impl World {
    /// False if it is no robot. One whose task is impossible is sent home.
    fn add_robot_in_air(&mut self, r: &RobotSetup) -> bool {
        let Some(spec) = self.robots.spec_of(r.item) else { return false };
        let tag = Key::new(r.item, r.quality).0;
        let load = |st: ItemStack| (st.count > 0).then(|| (Key::new(st.item, st.quality), st.count));
        let cargo = load(r.cargo);
        let (load, errand) = match self.errand(r) {
            Some((st, e)) => (load(st), Some(e)),
            None => (None, None),
        };
        let logi = &mut self.robots.logi;
        let busy = errand.and_then(|e| logi.add_busy_robot(r.surface, r.force, r.pos, spec, tag, r.energy, load, e));
        if busy.is_none() {
            logi.add_flying_robot(r.surface, r.force, r.pos, spec, tag, r.energy, cargo);
        }
        true
    }

    /// The load and the errand that a task comes down to.
    fn errand(&self, r: &RobotSetup) -> Option<(ItemStack, Errand)> {
        // A chest as a destination is its main inventory; as a source it is
        // where the item is, which for a requester can only be the trash.
        let main = |id: EntityId| self.logi_chest(id).map(|l| self.robots.chests[l].point);
        let source = |id: EntityId, st: ItemStack| {
            let c = &self.robots.chests[self.logi_chest(id)?];
            let has = |p: PointId| {
                p.is_some()
                    && self.robots.logi.point_mode(p) != Mode::Requester
                    && self.robots.logi.known(p, Key::new(st.item, st.quality)).is_some_and(|n| n >= st.count)
            };
            [c.trash_point, c.point].into_iter().find(|&p| has(p))
        };
        let empty = r.cargo.is_empty();
        match r.task {
            RobotTask::Home => None,
            RobotTask::Fetch { from, to, stack } if empty => {
                Some((stack, Errand::Fetch { from: source(from, stack)?, to: main(to)? }))
            }
            RobotTask::Bring { to } if !empty => Some((r.cargo, Errand::Bring { to: main(to)? })),
            RobotTask::Build { from, ghost } => {
                let g = self.ghost(ghost).filter(|g| g.job.is_some())?;
                let one = ItemStack { item: g.item, quality: g.info.quality, count: 1 };
                match from {
                    None if r.cargo == one => Some((one, Errand::Serve { job: g.job })),
                    Some(from) if empty => Some((one, Errand::FetchFor { from: source(from, one)?, job: g.job })),
                    _ => None,
                }
            }
            RobotTask::TakeApart { entity } if empty => {
                Some((ItemStack::EMPTY, Errand::Serve { job: self.mark_job(entity)? }))
            }
            _ => None,
        }
    }
}
