//! What a player has set on an entity, as a list that can be carried elsewhere: read off one, given to another. Copying from
//! machine to machine goes through this, and whatever else has to put settings back as they were.
//!
//! An entity at its defaults gives the same list as a new one of its kind, never an empty one: giving it to another undoes
//! what was set there.

use crate::action::{role, InvRole, Reject};
use crate::control::{device, Control, DeviceSettings};
use crate::entity::Class;
use crate::proto::{stock, AsteroidChunkId, EntityData, Ingredient};
use crate::rail_sched::TrainSchedule;
use crate::robots::{RequestFilter, RequestRules, RequestSection, NO_MAX, TIMES_ONE};
use crate::space::SpaceSection;
use crate::tune;
use crate::world::World;
use tp_base::*;
use tp_circuit::Params;

state_enum! {
    #[derive(Clone, Debug, PartialEq)]
    pub enum Setting {
        0 => Recipe { recipe: RecipeId, quality: QualityId },
        /// Slots that are reserved, all of them; `NONE` for a free one.
        1 => Slots { role: u8, bar: u16, filters: Vec<ItemId> },
        /// An arm's list, all of it; a quality of `NONE` matches every one.
        2 => Arm { limit: u8, leave_listed: bool, lanes: u8, filtering: bool, filters: Vec<(ItemId, QualityId)> },
        3 => Splitter { in_side: u8, out_side: u8, filter: ItemId },
        4 => PumpFilter { fluid: FluidId },
        5 => Control { control: Control },
        6 => Combinator { params: Params },
        7 => Device { settings: DeviceSettings },
        8 => Requests { sections: Vec<RequestSection>, rules: RequestRules },
        9 => Storage { item: ItemId, quality: QualityId },
        10 => Stop { name: String, limit: u32, priority: u8, enabled: bool },
        11 => Schedule { schedule: TrainSchedule },
        12 => Priority { targets: Vec<EntityProtoId>, only: bool },
        13 => SpaceRequests { sections: Vec<SpaceSection> },
        14 => Silo { automatic: bool },
        15 => Collector { chunks: Vec<AsteroidChunkId> },
        /// What a stop or a carriage is painted, or `NO_COLOUR`.
        16 => Paint { colour: u32 },
    }
}

impl World {
    /// What is set on an entity, in the order it is to be given. Empty for one that has nothing to set.
    pub fn settings(&self, id: EntityId) -> Vec<Setting> {
        let mut v = vec![];
        if let Some(i) = self.crafter_row(id).filter(|i| self.crafter_choosable(*i).is_some()) {
            v.push(Setting::Recipe { recipe: self.crafter_recipe(i), quality: self.crafter_quality(i) });
        }
        if let Some(arm) = self.arm_given(id) {
            v.push(arm);
        }
        let class = self.ents.locate(id).map(|(c, _)| c);
        // A silo keeps what waits for its rocket as chests and landing pads do, but nobody sets that.
        if let Some(c) = self.logistic_chest(id).filter(|_| class == Some(Class::Chest)) {
            match c.mode {
                tp_logi::Mode::Storage => v.push(Setting::Storage { item: c.filter.0, quality: c.filter.1 }),
                tp_logi::Mode::Requester | tp_logi::Mode::Buffer => v.push(Setting::Requests { sections: c.sections.to_vec(), rules: c.rules }),
                _ => {}
            }
        }
        if self.inventory_of(id, role::MAIN).is_some() && self.dock_view(id).is_none() && class != Some(Class::Roboport) {
            v.push(self.slot_settings(id, role::MAIN));
        }
        if let Some(c) = self.splitter_config(id) {
            let side = |s: Option<u8>| s.unwrap_or(2);
            v.push(Setting::Splitter { in_side: side(c.in_prio), out_side: side(c.out_prio), filter: c.filter.map_or(ItemId::NONE, |f| ItemId(f.0 as u16)) });
        }
        if let Some(fluid) = self.pump_filter(id) {
            v.push(Setting::PumpFilter { fluid });
        }
        if let Some(s) = self.stop_view(id) {
            v.push(Setting::Stop { name: s.name.to_string(), limit: s.limit, priority: s.priority, enabled: s.enabled });
        }
        if let Some(colour) = self.colour(id) {
            v.push(Setting::Paint { colour });
        }
        if let Some(schedule) = self.train_schedule(id) {
            v.push(Setting::Schedule { schedule });
        }
        // Not by its view: one that has just been shot has none any more, and leaves this to its ghost.
        if self.turret_row(id).is_some() {
            let (targets, only) = self.turret_priority(id).map_or((vec![], false), |p| (p.0.to_vec(), p.1));
            v.push(Setting::Priority { targets, only });
        }
        if let Some(d) = self.dock_view(id).filter(|_| class == Some(Class::Chest)) {
            v.push(Setting::SpaceRequests { sections: d.sections.to_vec() });
        }
        if let Some(s) = self.silo_view(id) {
            v.push(Setting::Silo { automatic: s.automatic });
        }
        if let Some(c) = self.collector_view(id) {
            let kinds = self.protos.space.asteroids.iter().enumerate();
            let taken = kinds.filter(|(i, a)| a.chunk.is_some() && c.kinds != u64::MAX && c.kinds >> i & 1 != 0);
            v.push(Setting::Collector { chunks: taken.map(|(_, a)| a.chunk).collect() });
        }
        if let Some(params) = self.combinator(id) {
            v.push(Setting::Combinator { params: params.clone() });
        } else if self.takes_control(id) {
            v.push(Setting::Control { control: self.control(id).cloned().unwrap_or_default() });
            if let Some(s) = self.device_settings(id) {
                v.push(Setting::Device { settings: s.clone() });
            }
        }
        v
    }

    fn slot_settings(&self, id: EntityId, r: InvRole) -> Setting {
        let (bar, filters) = self.inventory_settings(id, r).expect("asked of an inventory it has");
        Setting::Slots { role: r, bar, filters: filters.to_vec() }
    }

    /// Whether an entity can have circuit settings, combinators aside, which have only their own.
    fn takes_control(&self, id: EntityId) -> bool {
        self.wire_sides(id) != 0 && self.combinator(id).is_none()
    }

    /// Set one of these on an entity. What it cannot have is refused and changes nothing.
    pub(crate) fn give_setting(&mut self, id: EntityId, s: Setting, player: PlayerId) -> Result<(), Reject> {
        use crate::action::ActionKind as A;
        self.ents.locate(id).ok_or(Reject::NoSuchEntity)?;
        let entity = id;
        match s {
            Setting::Recipe { recipe, quality } => {
                if self.crafter_row(id).is_some_and(|i| (self.crafter_recipe(i), self.crafter_quality(i)) == (recipe, quality)) {
                    // Setting it again would throw out what is in the works.
                    return Ok(());
                }
                self.apply(player, A::SetRecipe { entity, recipe, quality })
            }
            Setting::Slots { role: r, bar, filters } => {
                let inv = self.inventory_of(id, r).ok_or(Reject::NotSupported)?;
                if filters.iter().any(|f| f.is_some() && f.idx() >= self.protos.items.len()) {
                    return Err(Reject::BadPrototype);
                }
                if self.logi_chest(id).is_none() {
                    for k in 0..self.inv.slots(inv).len() as u16 {
                        self.inv.set_filter(&mut self.ents, inv, k, filters.get(k as usize).copied().unwrap_or(ItemId::NONE));
                    }
                }
                self.inv.set_bar(&mut self.ents, inv, bar);
                Ok(())
            }
            Setting::Arm { limit, leave_listed, lanes, filtering, filters } => self.arm_give(id, limit, leave_listed, lanes, filtering, &filters),
            Setting::Splitter { in_side, out_side, filter } => self.apply(player, A::SetSplitter { entity, in_side, out_side, filter }),
            Setting::PumpFilter { fluid } => self.apply(player, A::SetPumpFilter { entity, fluid }),
            Setting::Control { control } => self.set_control(id, control),
            Setting::Combinator { params } => self.set_combinator(id, params),
            Setting::Device { settings } => self.set_device(id, settings),
            Setting::Requests { sections, rules } => {
                self.set_requests(id, sections)?;
                self.set_request_rules(id, rules)
            }
            Setting::Storage { item, quality } => self.set_storage_filter(id, item, quality),
            Setting::Stop { name, limit, priority, enabled } => self.apply(player, A::SetStop { entity, name, limit, priority, enabled }),
            Setting::Schedule { schedule } => self.apply(player, A::SetSchedule { entity, schedule, current: 0 }),
            Setting::Priority { targets, only } => self.set_priority(id, targets, only),
            Setting::SpaceRequests { sections } => self.set_space_requests(id, sections),
            Setting::Silo { automatic } => self.apply(player, A::SetSilo { entity, automatic }),
            Setting::Collector { chunks } => self.collector_filter(id, &chunks),
            Setting::Paint { colour } => self.apply(player, A::SetColour { entity, colour }),
        }
    }
}

/// What copying gives, from one kind of thing to another. Everything about it is in this one place. Measured from every kind to
/// every other (`tests/copying.rs` of `tp-import`).
impl World {
    /// What of one entity's settings goes over to another, as that one takes it.
    fn goes_over(&self, from: EntityId, to: EntityId) -> Result<Vec<Setting>, Reject> {
        let (a, b) = (self.ents.info(from).ok_or(Reject::NoSuchEntity)?, self.ents.info(to).ok_or(Reject::NoSuchEntity)?);
        if a.force != b.force {
            return Err(Reject::WrongForce);
        }
        if from == to {
            return Ok(vec![]);
        }
        let there = self.settings(to);
        let mut here = self.settings(from);
        if let Some(i) = self.crafter_row(from).filter(|i| self.crafter_choosable(*i).is_none() && !self.crafter_proto(*i).0.auto_recipe) {
            // One that makes a single thing for ever still says what it needs for that.
            here.push(Setting::Recipe { recipe: self.crafter_recipe(i), quality: self.crafter_quality(i) });
        }
        let rail = (self.rail_kind(from), self.rail_kind(to));
        let mut v = vec![];
        for s in here {
            let like = there.iter().find(|t| std::mem::discriminant(*t) == std::mem::discriminant(&s));
            match (&s, like) {
                (Setting::Recipe { recipe, quality }, _) => {
                    let made = self.crafter_row(to).and_then(|i| self.crafter_choosable(i));
                    // What one's side has not found out goes nowhere, as nobody could set it by hand.
                    let can = |made: u64| recipe.is_none() || self.protos.recipes[recipe.idx()].categories & made != 0 && self.recipe_open(b.force, *recipe);
                    if made.is_some_and(can) {
                        v.push(s);
                    } else if let Some(Setting::Arm { limit, leave_listed, lanes, .. }) = there.iter().find(|t| matches!(t, Setting::Arm { .. })) {
                        let filters: Vec<_> = self.asked_for(*recipe).map(|i| (i.item, *quality)).collect();
                        if !filters.is_empty() {
                            // What takes nothing but fluids says nothing to an arm, which would stand still with an empty list.
                            v.push(Setting::Arm { limit: *limit, leave_listed: *leave_listed, lanes: *lanes, filtering: true, filters });
                        }
                    } else if there.iter().any(|t| matches!(t, Setting::Requests { .. })) {
                        v.extend(self.orders(from, to, *recipe, *quality));
                    }
                }
                (Setting::Control { control }, Some(Setting::Control { control: own })) => {
                    if [from, to].iter().all(|id| self.ents.locate(*id).is_some_and(|(c, _)| c == Class::Chest)) {
                        // Chests give theirs to machines and take theirs from them, but not among each other.
                    } else if self.is_kin(from, to) {
                        v.push(s);
                    } else if self.has_gate(from) && self.has_gate(to) {
                        v.push(Setting::Control { control: Control { gated: control.gated, when: control.when, ..own.clone() } });
                    }
                }
                (Setting::Combinator { params: p }, Some(Setting::Combinator { params: q })) if std::mem::discriminant(p) != std::mem::discriminant(q) => {}
                (Setting::Device { settings: p }, Some(Setting::Device { settings: q })) if std::mem::discriminant(p) != std::mem::discriminant(q) => {}
                (Setting::Slots { .. }, Some(_)) if rail != (None, None) && rail != (Some('w'), Some('w')) => {}
                // A stop paints what stops there, a locomotive its stop, and a wagon only its like.
                (Setting::Paint { .. }, Some(_)) if !matches!(rail, (Some('s'), Some('s' | 'l' | 'w')) | (Some('l'), Some('l' | 's')) | (Some('w'), Some('w'))) => {}
                (Setting::Schedule { .. }, Some(_)) if rail != (Some('l'), Some('l')) => {}
                (Setting::Priority { .. }, Some(_)) if self.is_artillery(from) || self.is_artillery(to) => {}
                (Setting::SpaceRequests { .. }, Some(_)) if self.is_hub(from) != self.is_hub(to) => {}
                // What a chest is asked for and what a landing pad is.
                (Setting::Requests { sections, .. }, None) if there.iter().any(|t| matches!(t, Setting::SpaceRequests { .. })) && !self.is_hub(to) => {
                    let ask = |f: &RequestFilter| tp_space::Request { key: tp_space::Key::new(f.item, f.quality), count: f.min, ..Default::default() };
                    let there = |s: &RequestSection| SpaceSection {
                        active: s.active,
                        multiplier: s.multiplier,
                        group: s.group.clone(),
                        requests: s.filters.iter().map(ask).collect(),
                    };
                    v.push(Setting::SpaceRequests { sections: sections.iter().map(there).collect() });
                }
                (Setting::SpaceRequests { sections }, None) if !self.is_hub(from) => {
                    let Some(Setting::Requests { rules, .. }) = there.iter().find(|t| matches!(t, Setting::Requests { .. })) else { continue };
                    let ask = |r: &tp_space::Request| RequestFilter { item: r.key.item(), quality: r.key.quality(), min: r.count, max: NO_MAX };
                    let there = |s: &SpaceSection| RequestSection {
                        active: s.active,
                        multiplier: s.multiplier,
                        group: s.group.clone(),
                        filters: s.requests.iter().map(ask).collect(),
                    };
                    v.push(Setting::Requests { sections: sections.iter().map(there).collect(), rules: *rules });
                }
                (_, Some(_)) => v.push(s),
                (_, None) => {}
            }
        }
        Ok(v)
    }

    /// The items a recipe takes, none twice.
    fn asked_for(&self, recipe: RecipeId) -> impl Iterator<Item = &Ingredient> + '_ {
        self.protos.recipes.get(recipe.idx()).filter(|_| recipe.is_some()).into_iter().flat_map(|r| &r.ingredients)
    }

    /// What a machine needs for half a minute's work, or for one piece if that takes longer, as an order to a chest.
    fn orders(&self, from: EntityId, to: EntityId, recipe: RecipeId, quality: QualityId) -> Option<Setting> {
        let rules = self.logistic_chest(to)?.rules;
        let slots = self.inv.slots(self.inventory_of(to, role::MAIN)?).len() as u64;
        let (energy, own) = self.protos.recipes.get(recipe.idx()).map_or((1.0, 0), |r| (r.energy, r.order_seconds));
        let seconds = if own > 0 { own as f64 } else { tune::ORDER_SECONDS };
        // A hair more, for what comes out just below a whole number.
        let times = (seconds * self.crafter_speed(self.crafter_row(from)?) / energy).max(1.0) + 1e-9;
        let fits = |times: f64| {
            self.asked_for(recipe).map(|i| ((i.count as f64 * times) as u64).div_ceil(self.protos.items[i.item.idx()].stack_size.max(1) as u64)).sum::<u64>() <= slots
        };
        let (mut low, mut high) = (0.0, times);
        if !fits(times) {
            for _ in 0..40 {
                let mid = (low + high) / 2.0;
                *if fits(mid) { &mut low } else { &mut high } = mid;
            }
        } else {
            low = times;
        }
        let filters: Vec<_> = self.asked_for(recipe).map(|i| RequestFilter { item: i.item, quality, min: (i.count as f64 * low) as u32, max: NO_MAX }).collect();
        let sections = if filters.is_empty() { vec![] } else { vec![RequestSection { active: true, multiplier: TIMES_ONE, group: String::new(), filters }] };
        Some(Setting::Requests { sections, rules })
    }

    /// 's' for a stop, 'l' for a locomotive, 'w' for a cargo wagon, '-' for any other carriage.
    fn rail_kind(&self, id: EntityId) -> Option<char> {
        Some(match self.ents.locate(id)? {
            (Class::TrainStop, _) => 's',
            (Class::Stock, i) if self.rails.stock[i].kind == stock::ENGINE => 'l',
            (Class::Stock, i) if self.rails.stock[i].kind == stock::CARGO => 'w',
            (Class::Stock, _) => '-',
            _ => return None,
        })
    }

    fn is_artillery(&self, id: EntityId) -> bool {
        let Some(EntityData::Turret { spec, .. }) = self.ents.info(id).map(|i| &self.protos.entities[i.proto.idx()].data) else { return false };
        self.protos.combat.artillery.iter().any(|a| a.0 == *spec)
    }

    fn is_hub(&self, id: EntityId) -> bool {
        self.dock_view(id).is_some_and(|d| d.hub)
    }

    /// Whether two are of one kind to a wire: one takes all circuit settings of the other.
    fn is_kin(&self, a: EntityId, b: EntityId) -> bool {
        let kind = |id| {
            let (class, _) = self.ents.locate(id)?;
            let more = match &self.protos.entities[self.ents.info(id)?.proto.idx()].data {
                EntityData::Device { kind, .. } => *kind,
                EntityData::Chest { logistic, .. } => (*logistic != 0) as u8,
                EntityData::Belt { kind, .. } => *kind,
                EntityData::Crafter { c } => c.auto_recipe as u8 + 2 * c.fixed_recipe.is_some() as u8 + 4 * self.crafter_row(id).is_some_and(|i| self.crafter_is_silo(i)) as u8,
                _ => 0,
            };
            // Things without a class of their own are like nothing but themselves.
            Some((class, more, (class == Class::Inert).then_some(self.ents.info(id)?.proto)))
        };
        kind(a).is_some() && kind(a) == kind(b)
    }

    /// Whether a signal can switch it on and off. That one condition goes from any of these to any other.
    fn has_gate(&self, id: EntityId) -> bool {
        let (Some((class, _)), Some(info)) = (self.ents.locate(id), self.ents.info(id)) else { return false };
        match (&self.protos.entities[info.proto.idx()].data, class) {
            (EntityData::Device { kind, .. }, _) => matches!(*kind, device::LAMP | device::SWITCH),
            (EntityData::Chest { logistic, .. }, _) => *logistic != 0 && self.dock_view(id).is_none(),
            (EntityData::Belt { kind, .. }, _) => *kind == 0,
            (EntityData::Crafter { .. }, _) => self.crafter_row(id).is_some_and(|i| !self.crafter_is_silo(i)),
            (_, c) => matches!(c, Class::Loader | Class::Inserter | Class::Drill | Class::Pump | Class::Boiler | Class::Turret | Class::TrainStop | Class::Collector),
        }
    }

    /// Whether [`ActionKind::CopySettings`](crate::ActionKind) from the one to the other gives anything; of one and itself, whether
    /// there is anything to give. `None` if one of them is gone.
    pub fn copies(&self, from: EntityId, to: EntityId) -> Option<bool> {
        self.ents.info(from).and(self.ents.info(to))?;
        Some(if from == to { !self.settings(from).is_empty() } else { self.goes_over(from, to).is_ok_and(|v| !v.is_empty()) })
    }

    /// Give an entity what is set on another, as far as it goes over. Refused if nothing does.
    ///
    /// The two are named and not the settings, so that what counts is how the first is set at the tick this is done.
    pub(crate) fn copy_settings(&mut self, player: PlayerId, from: EntityId, to: EntityId) -> Result<(), Reject> {
        let (mut given, mut why) = (false, Reject::NotSupported);
        for s in self.goes_over(from, to)? {
            match self.give_setting(to, s, player) {
                Ok(()) => given = true,
                Err(e) => why = e,
            }
        }
        if !given {
            return Err(why);
        }
        self.changed(to);
        Ok(())
    }
}
