//! What the renderer and the GUI read about robots and their networks.

use crate::entity::EntityInfo;
use crate::proto::EntityData;
use crate::robots::{robot_stack, RequestRules, RequestSection};
use crate::surface::TileRect;
use crate::world::World;
use tp_base::*;
use tp_logi::{ItemTotals, Key, Mode, NetCounts, NetId, RobotKind, RobotView};

/// A network as a whole.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct NetworkView {
    pub id: NetId,
    pub surface: SurfaceId,
    pub force: ForceId,
    pub roboports: u32,
    pub logistic: NetCounts,
    pub construction: NetCounts,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RoboportView {
    /// `NONE` without power.
    pub network: NetId,
    /// Docked robots by kind and quality, in stacks as a chest would hold them, and then the places still empty.
    pub robots: Vec<ItemStack>,
    /// Docked, `[logistic, construction]`.
    pub docked: [u32; 2],
    pub charging: u32,
    /// Waiting here for a pad.
    pub waiting: u32,
    /// Micro-joules per tick at full power.
    pub draw: u64,
    /// Speed of its clock in the last tick, `0..=CLOCK_ONE`.
    pub power: u32,
    /// Half edges of its areas in position units.
    pub logistic_radius: i32,
    pub construction_radius: i32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct LogisticChestView<'a> {
    pub mode: Mode,
    /// `NONE` out of reach of every network.
    pub network: NetId,
    pub sections: &'a [RequestSection],
    pub rules: RequestRules,
    /// Storage filter: item, and quality or `NONE` for any.
    pub filter: (ItemId, QualityId),
}

impl World {
    /// Robots in the air over `r`, with position and cargo as of the last tick,
    /// in no particular order. Costs what flies near the rectangle.
    pub fn visit_robots(&self, s: SurfaceId, r: TileRect, f: impl FnMut(RobotView)) {
        let max = Pos::new((r.x0 + r.w) * FX, (r.y0 + r.h) * FX);
        self.robots.logi.robots_in(s, Pos::new(r.x0 * FX, r.y0 * FX), max, f);
    }
    /// The item a robot is, from its view.
    pub fn robot_item(v: &RobotView) -> ItemStack {
        robot_stack(v.tag, 1)
    }

    pub fn logistic_networks(&self) -> impl Iterator<Item = NetworkView> + '_ {
        self.robots.logi.networks().map(|n| self.network_view(n))
    }
    fn network_view(&self, id: NetId) -> NetworkView {
        let l = &self.robots.logi;
        let (surface, force, roboports) = l.net_place(id);
        let (logistic, construction) = (l.counts(id, RobotKind::Logistic), l.counts(id, RobotKind::Construction));
        NetworkView { id, surface, force, roboports, logistic, construction }
    }
    /// Supply and demand of every item in a network, by item.
    pub fn network_items(&self, n: NetId) -> Vec<(Key, ItemTotals)> {
        self.robots.logi.items(n)
    }
    pub fn network_item(&self, n: NetId, item: ItemId, quality: QualityId) -> ItemTotals {
        self.robots.logi.item_totals(n, Key::new(item, quality))
    }
    /// The network of a roboport or logistic chest.
    pub fn logistic_network_of(&self, id: EntityId) -> Option<NetId> {
        let n = match (self.roboport_row(id), self.logi_chest(id)) {
            (Some(i), _) => self.robots.logi.port_network(self.robots.ports[i].port),
            (_, Some(l)) => self.robots.logi.point_network(self.robots.chests[l].point),
            _ => return None,
        };
        n.is_some().then_some(n)
    }

    pub fn roboport_view(&self, id: EntityId) -> Option<RoboportView> {
        let i = self.roboport_row(id)?;
        let (row, l) = (&self.robots.ports[i], &self.robots.logi);
        let mut kinds: Vec<ItemStack> = vec![];
        for r in [RobotKind::Logistic, RobotKind::Construction].into_iter().flat_map(|k| l.docked_robots(row.port, k)) {
            let one = robot_stack(l.robot(r)?.tag, 1);
            match kinds.iter_mut().find(|s| (s.item, s.quality) == (one.item, one.quality)) {
                Some(s) => s.count += 1,
                None => kinds.push(one),
            }
        }
        let &EntityInfo { proto, .. } = self.ents.info(id)?;
        let EntityData::Roboport { r } = &self.protos.entities[proto.idx()].data else { return None };
        let mut robots = vec![];
        for mut left in kinds {
            let stack = self.protos.items[left.item.idx()].stack_size.max(1);
            while left.count > 0 {
                let count = left.count.min(stack);
                robots.push(ItemStack { count, ..left });
                left.count -= count;
            }
        }
        // Robots count one by one against what a port holds, so that a few of each kind may lie in more stacks than it has places.
        robots.resize(robots.len().max(r.robot_slots as usize), ItemStack::EMPTY);
        let (charging, waiting) = l.pad_use(row.port);
        Some(RoboportView {
            network: l.port_network(row.port),
            robots,
            docked: l.docked(row.port),
            charging,
            waiting,
            draw: self.roboport_draw(i),
            power: self.clocks.step(row.clock) as u32,
            logistic_radius: r.logistic_radius,
            construction_radius: r.construction_radius,
        })
    }

    pub fn logistic_chest(&self, id: EntityId) -> Option<LogisticChestView<'_>> {
        let c = &self.robots.chests[self.logi_chest(id)?];
        let l = &self.robots.logi;
        let any = Key::any_quality(ItemId(0)).quality();
        let quality = if !c.filter.is_some() || c.filter.quality() == any { QualityId::NONE } else { c.filter.quality() };
        Some(LogisticChestView {
            mode: l.point_mode(c.point),
            network: l.point_network(c.point),
            sections: &c.sections,
            rules: c.rules,
            filter: (if c.filter.is_some() { c.filter.item() } else { ItemId::NONE }, quality),
        })
    }
    /// Items robots are about to fetch from a chest, and to bring to it.
    pub fn robots_due(&self, id: EntityId, item: ItemId, quality: QualityId) -> (u32, u32) {
        self.logi_chest(id).map_or((0, 0), |l| {
            self.robots.logi.targeted(self.robots.chests[l].point, Key::new(item, quality))
        })
    }
    /// Counters and the crate itself, for tests and tools.
    pub fn robots(&self) -> &tp_logi::Logi {
        &self.robots.logi
    }
}
