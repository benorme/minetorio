//! Logistic robots: roboports with what is docked in them, logistic chests,
//! robots in the air, ghosts, and entities marked for removal.
//!
//! Robots and ghosts are no entities in the world, so nothing is placed for
//! them when they arrive. They wait until every chest is in, for their orders
//! name units that may come later.

use super::*;
use tp_sim::robots::{NO_MAX, TIMES_ONE};
use tp_sim::{RequestFilter, RequestRules, RequestSection, RobotSetup, RobotTask};

/// A robot in the air with its orders as the bundle gives them.
struct Flying {
    setup: RobotSetup,
    /// Repair kits it carries besides its cargo.
    kits: ItemStack,
    orders: Vec<Order>,
}
#[derive(Clone, Copy)]
struct Order {
    kind: Option<RobotOrderKind>,
    target: u64,
    stack: ItemStack,
}
struct Planned {
    unit: u64,
    /// The marker itself, for when the world will not take the ghost.
    marker: EntityInfo,
    ghost: EntityInfo,
}

#[derive(Default)]
pub(super) struct Robots {
    flying: Vec<Flying>,
    planned: Vec<Planned>,
    marks: Vec<EntityId>,
    /// The entity whose state is arriving is the last of `flying`.
    current: bool,
}

impl Builder<'_> {
    /// Takes what is not to be placed like other entities.
    pub(super) fn robots_place(&mut self, p: &Placement, info: EntityInfo) -> bool {
        self.robots.current = false;
        if p.unit == 0 {
            return false;
        }
        if self.kind() == "entity-ghost" {
            // `robots_ghost` finds out of what.
            self.robots.planned.push(Planned { unit: p.unit, marker: info, ghost: info });
            return true;
        }
        let protos = &self.names.protos;
        if !matches!(protos.entities[p.proto.idx()].data, EntityData::Robot { .. }) {
            return false;
        }
        let Some(item) = protos.items.iter().position(|(_, i)| i.places == p.proto) else { return false };
        self.robots.current = true;
        self.robots.flying.push(Flying {
            setup: RobotSetup {
                surface: info.surface,
                force: info.force,
                item: ItemId(item as u16),
                quality: info.quality,
                pos: info.pos,
                energy: 0,
                cargo: ItemStack::EMPTY,
                task: RobotTask::Home,
            },
            kits: ItemStack::EMPTY,
            orders: vec![],
        });
        if p.health.is_some() {
            self.summary.wait("damage");
        }
        true
    }
    pub(super) fn robots_mark(&mut self) {
        match self.cur.id {
            Some(id) => self.robots.marks.push(id),
            None => self.summary.wait("marks for removal"),
        }
    }

    /// Takes stacks that are robots, or that robots hold.
    pub(super) fn robots_stack(&mut self, inv: &str, st: ItemStack) -> bool {
        if let Some(r) = self.robots.flying.last_mut().filter(|_| self.robots.current) {
            let into = if inv == "robot_repair" { &mut r.kits } else { &mut r.setup.cargo };
            let ok = into.is_empty();
            if ok {
                *into = st;
            }
            return ok;
        }
        let port = self.cur.id.filter(|_| self.cur.class == Live::Roboport && inv == "roboport_robot");
        if let Some(id) = port {
            // How full their batteries are is not in the bundle.
            self.b.docked_robots(id, st, None);
            self.summary.items("docked robots", st.count);
        }
        port.is_some()
    }
    pub(super) fn robots_energy(&mut self, stored: u64) -> bool {
        let r = self.robots.flying.last_mut().filter(|_| self.robots.current);
        r.map(|r| r.setup.energy = stored).is_some()
    }
    pub(super) fn robots_orders(&mut self, orders: &[RobotOrder<'_>]) {
        let normal = self.names.normal;
        let Some(r) = self.robots.flying.last_mut().filter(|_| self.robots.current) else { return };
        r.orders = orders
            .iter()
            .map(|o| Order {
                kind: o.kind,
                target: o.target.and_then(Ref::unit).unwrap_or(0),
                stack: o.target_item.as_ref().map_or(ItemStack::EMPTY, |i| ItemStack {
                    item: i.name,
                    quality: if i.quality.is_none() { normal } else { i.quality },
                    count: o.target_count.unwrap_or(1).clamp(0, u32::MAX as i64) as u32,
                }),
            })
            .collect();
    }

    pub(super) fn robots_port(&mut self, cell: &LogisticCell) {
        // One without power is in no network, whatever the world makes of its
        // surroundings.
        if let Some(id) = self.cur.id.filter(|_| !cell.transmitting) {
            self.b.without_power(id);
        }
    }

    /// Takes the network filter of a storage chest.
    pub(super) fn robots_filters(&mut self, filters: &[SlotFilter]) -> bool {
        let keeps = matches!(self.names.protos.entities[self.cur.proto.idx()].data, EntityData::Chest { logistic: 3, .. });
        let Some(id) = self.cur.id.filter(|_| keeps) else { return false };
        for f in filters {
            if let FilterTarget::Item(item) = f.what {
                let quality = f.quality.filter(|_| matches!(f.comparator, None | Some(Comparator::Eq)));
                if f.quality.is_some() && quality.is_none() {
                    self.summary.wait("filters comparing quality");
                }
                self.b.storage_filter(id, item, quality);
            }
        }
        true
    }

    pub(super) fn robots_point(&mut self, p: &LogisticPoint<'_>, from_buffers: bool) {
        let logistic = matches!(self.names.protos.entities[self.cur.proto.idx()].data, EntityData::Chest { logistic: 1.., .. });
        let Some(id) = self.cur.id.filter(|_| logistic) else {
            return self.summary.wait(format!("logistic points: {}", self.kind()));
        };
        // Everything else about a chest's points follows from what it is.
        if !matches!(p.mode, Some(LogisticMode::Requester | LogisticMode::Buffer)) {
            return;
        }
        if !p.enabled {
            self.summary.wait("request points switched off");
        }
        let sections = p.sections.iter().map(|s| self.request_section(s)).collect();
        let rules = RequestRules { from_buffers, exact: p.exact, trash_unrequested: p.trash_not_requested };
        self.b.requests(id, sections, rules);
    }
    fn request_section(&mut self, s: &Section<'_>) -> RequestSection {
        if !matches!(s.kind, None | Some(SectionKind::Manual)) {
            self.summary.wait("request sections filled by something else");
        }
        let amount = |n: i64| n.clamp(0, NO_MAX as i64 - 1) as u32;
        let mut filters = vec![];
        // An empty slot has no value.
        for (f, v) in s.filters.iter().filter_map(|f| Some((f, f.value?))) {
            match (v.id, v.comparator) {
                (SignalId::Item(item), None | Some(Comparator::Eq)) => filters.push(RequestFilter {
                    item,
                    quality: v.quality.unwrap_or(self.names.normal),
                    min: amount(f.min.unwrap_or(0)),
                    max: f.max.map_or(NO_MAX, amount),
                }),
                _ => self.summary.wait("requests for a range of qualities"),
            }
        }
        RequestSection {
            active: s.active,
            multiplier: f2i(s.multiplier * TIMES_ONE as f64 + 0.5).clamp(0, u32::MAX as i64) as u32,
            group: s.group.as_deref().unwrap_or("").into(),
            filters,
        }
    }

    /// Takes the marker of a planned entity.
    pub(super) fn robots_ghost(&mut self, e: &Entity<'_>) -> bool {
        let Class::Ghost(g) = &e.class else { return false };
        let Some(p) = self.robots.planned.last_mut().filter(|p| Some(p.unit) == e.id) else { return false };
        if let Some(GhostOf::Entity(proto)) = g.of {
            p.ghost.proto = proto;
        }
        let body = e.body.as_deref();
        let set = body.is_some_and(|b| {
            !b.item_requests.is_empty() || !b.wires.is_empty() || b.control_behavior.is_some()
                || b.logistic_points.iter().any(|p| p.sections.iter().any(|s| !s.filters.is_empty()))
        });
        if g.recipe.is_some() || set || !e.filters.is_empty() {
            self.summary.wait("settings and contents of ghosts");
        }
        true
    }

    /// Marks, then the ghosts they make room for. Before `units` is sorted.
    pub(super) fn finish_ghosts(&mut self) -> Vec<(u64, u32)> {
        for id in std::mem::take(&mut self.robots.marks) {
            self.b.deconstruct(id);
        }
        let mut ghosts = vec![];
        for p in std::mem::take(&mut self.robots.planned) {
            let (class, inert) = match self.b.ghost(p.ghost) {
                Ok(id) => {
                    ghosts.push((p.unit, id));
                    ("Ghost", false)
                }
                Err(why) => {
                    let what = self.names.entities.name(p.ghost.proto.0);
                    self.summary.wait(format!("ghosts the world refuses, {why:?}: {what}"));
                    match self.b.entity(p.marker) {
                        Ok(id) => self.units.push((p.unit, id)),
                        Err(why) => *self.summary.refused.entry(format!("entity-ghost: {why:?}")).or_default() += 1,
                    }
                    ("entity-ghost", true)
                }
            };
            let rows = if inert { &mut self.summary.inert } else { &mut self.summary.live };
            *rows.entry(class.into()).or_default() += 1;
        }
        ghosts.sort_unstable();
        ghosts
    }

    /// Hands over the robots in the air. Needs `units` sorted.
    pub(super) fn finish_flying(&mut self, ghosts: &[(u64, u32)]) {
        let (mut busy, mut idle) = (0, 0);
        for mut r in std::mem::take(&mut self.robots.flying) {
            let task = self.robot_task(&r, ghosts);
            match task {
                Some(t) => {
                    busy += 1;
                    r.setup.task = t;
                }
                None => {
                    idle += 1;
                    let what = r.orders.first().map(|o| format!("robot orders dropped: {:?}", o.kind));
                    what.into_iter().for_each(|w| self.summary.wait(w));
                }
            }
            // The world's robots hold one stack. One that goes home brings its
            // kits to storage.
            if r.setup.cargo.is_empty() && task.is_none() {
                std::mem::swap(&mut r.setup.cargo, &mut r.kits);
            }
            self.summary.items("robots in flight", r.setup.cargo.count);
            if !r.kits.is_empty() {
                self.summary.wait_items("robots with a cargo: repair kits", r.kits.count);
            }
            self.b.robot(r.setup);
            *self.summary.live.entry("Robot in flight".into()).or_default() += 1;
        }
        if busy + idle > 0 {
            self.summary.notes.push(format!("{busy} robots in flight carry on with their order, {idle} go home"));
        }
    }

    /// What a robot's first orders come down to in the world.
    fn robot_task(&self, r: &Flying, ghosts: &[(u64, u32)]) -> Option<RobotTask> {
        use RobotOrderKind::*;
        let first = r.orders.first()?;
        let chest = |unit: u64| {
            let id = find(&self.units, unit)?;
            let proto = self.b.protos().entities.get(self.b.info(id)?.proto.idx())?;
            matches!(proto.data, EntityData::Chest { logistic: 1.., .. }).then_some(id)
        };
        let ghost = |unit: u64| ghosts.binary_search_by_key(&unit, |g| g.0).ok().map(|i| ghosts[i].1);
        let then = r.orders.get(1);
        let after = then.and_then(|o| o.kind);
        match first.kind? {
            Pickup if after == Some(Deliver) => {
                Some(RobotTask::Fetch { from: chest(first.target)?, to: chest(then?.target)?, stack: first.stack })
            }
            Pickup if after == Some(Construct) => {
                Some(RobotTask::Build { from: Some(chest(first.target)?), ghost: ghost(then?.target)? })
            }
            Deliver => Some(RobotTask::Bring { to: chest(first.target)? }),
            Construct => Some(RobotTask::Build { from: None, ghost: ghost(first.target)? }),
            Deconstruct => Some(RobotTask::TakeApart { entity: find(&self.units, first.target)? }),
            _ => None,
        }
    }
}
