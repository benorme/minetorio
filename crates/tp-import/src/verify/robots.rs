//! Roboports, robots, logistic chests and their networks against the bundle.

use super::*;
use tp_sim::robots::NO_MAX;
use tp_sim::RequestSection;

type Key = (ItemId, QualityId);

#[derive(Default)]
pub(super) struct Seen {
    /// Items that a network of the source counts but that are in things the
    /// world has no logistic point for, by network.
    elsewhere: BTreeMap<u64, BTreeMap<Key, i64>>,
    /// Items at logistic chests that robots are on their way to, theirs and
    /// ours.
    promised: BTreeMap<u64, BTreeMap<Key, [i64; 2]>>,
}

/// Active sections added up: least and most per item.
fn totals(sections: &[RequestSection]) -> BTreeMap<Key, (u64, u64)> {
    let mut sum = BTreeMap::new();
    for s in sections.iter().filter(|s| s.active) {
        let times = |n: u32| (n as u64 * s.multiplier as u64).div_ceil(65536);
        for f in &s.filters {
            let e: &mut (u64, u64) = sum.entry((f.item, f.quality)).or_default();
            e.0 += times(f.min);
            e.1 = if f.max == NO_MAX { u64::MAX } else { e.1.saturating_add(times(f.max)) };
        }
    }
    sum
}

impl Check<'_> {
    /// True if the entity is none in the world.
    pub(super) fn robots_entity(&mut self, unit: u64, e: &Entity<'_>, body: &Body<'_>) -> bool {
        let w = &self.to.world;
        if let Class::Ghost(_) = &e.class {
            let ours = self.to.ghosts.binary_search_by_key(&unit, |g| g.0).ok().and_then(|i| w.ghost(self.to.ghosts[i].1));
            if let Some(g) = ours {
                self.out.check("ghost", g.info.pos == e.pos && g.info.dir == e.dir, || unit.to_string());
                return true;
            }
        }
        if let Class::Robot(_) = &e.class {
            return true;
        }
        let Some(id) = self.to.entity(unit) else { return false };
        if let Class::Roboport(p) = &e.class {
            if let (Some(c), Some(v)) = (&p.logistic_cell, w.roboport_view(id)) {
                let want = [c.logistic_robots, c.construction_robots];
                self.out.check("roboport's docked robots", v.docked == want, || format!("{:?} instead of {want:?}, {unit}", v.docked));
                self.out.check("roboport in a network or not", v.network.is_some() == c.transmitting, || unit.to_string());
            }
        }
        let chest = w.logistic_chest(id);
        if chest.is_none() {
            if let Some(net) = body.logistic_points.iter().find_map(|p| p.network) {
                let to = self.robots.elsewhere.entry(net).or_default();
                for row in body.inventories.iter().filter(|i| &*i.name != "roboport_robot").flat_map(|i| &i.slots) {
                    *to.entry((row.item, row.quality)).or_default() += row.count as i64;
                }
            }
            return false;
        }
        // Landing pads and silos have a point for each of their parts.
        let joined = body.logistic_points.iter().find(|p| p.network.is_some());
        let (Some(c), Some(p)) = (chest, joined.or(body.logistic_points.first())) else { return false };
        self.out.check("logistic chest in a network or not", c.network.is_some() == p.network.is_some(), || unit.to_string());
        let want: BTreeMap<Key, (u64, u64)> = p
            .filters
            .iter()
            .filter_map(|r| {
                let item = w.protos().item(r.name.as_deref()?)?;
                let most = r.max_count.map_or(u64::MAX, |m| m.max(0) as u64);
                Some(((item, r.quality?), (r.count.max(0) as u64, most)))
            })
            .collect();
        let ours = totals(c.sections);
        if (!want.is_empty() || !ours.is_empty()) && !self.space_asks(id) {
            self.out.check("requests add up to the same", ours == want, || format!("{ours:?} instead of {want:?}, {unit}"));
        }
        for (k, what, list) in [(1, "robots bringing to a chest", &p.deliver), (0, "robots fetching from a chest", &p.pickup)] {
            for i in list {
                let due = w.robots_due(id, i.name, i.quality);
                let ours = [due.0, due.1][k] as i64;
                self.out.check(what, ours == i.count, || format!("{ours} instead of {} {}, {unit}", i.count, w.protos().items.name(i.name.idx())));
                if let Some(net) = p.network.filter(|_| k == 0) {
                    let both = self.robots.promised.entry(net).or_default().entry((i.name, i.quality)).or_default();
                    both[0] += i.count;
                    both[1] += ours;
                }
            }
        }
        false
    }

    pub(super) fn logistic_network(&mut self, n: &LogisticNetwork<'_>) {
        let w = &self.to.world;
        let mut ours: Vec<_> = n.cells.iter().map(|c| c.unit().and_then(|u| w.logistic_network_of(self.to.entity(u)?))).collect();
        ours.sort_unstable();
        ours.dedup();
        let view = match ours[..] {
            [Some(one)] => w.logistic_networks().find(|v| v.id == one),
            _ => None,
        };
        let whole = view.is_some_and(|v| v.roboports as usize == n.cells.len());
        self.out.check("logistic network has the same roboports", whole, || format!("network {}: {ours:?}", n.id));
        let Some(v) = view else { return };
        let robots = [v.logistic.total, v.construction.total];
        let want = [n.all_logistic_robots, n.all_construction_robots].map(|x| x as u32);
        self.out.check("logistic network has the same robots", robots == want, || format!("{robots:?} instead of {want:?}, network {}", n.id));
        let none = BTreeMap::new();
        let elsewhere = self.robots.elsewhere.get(&n.id).unwrap_or(&none);
        let promised = self.robots.promised.get(&n.id);
        for i in &n.contents {
            let key = (i.name, i.quality);
            let [theirs, mine] = promised.and_then(|p| p.get(&key)).copied().unwrap_or_default();
            // The stock, without regard to who is on the way to it. What is
            // promised at inert holders shows in the source only.
            let want = (i.count + theirs).max(0);
            let ours = w.network_item(v.id, i.name, i.quality).supply as i64 + mine;
            let other = elsewhere.get(&key).copied().unwrap_or(0);
            let name = || format!("{ours} instead of {want} {}, {other} elsewhere, network {}", w.protos().items.name(i.name.idx()), n.id);
            if ours < want && ours + other >= want {
                self.out.explained("network stock partly in landing pads, silos and roboports, not there for robots yet".into(), name);
            } else {
                self.out.check("network stock", ours == want, name);
            }
        }
    }
}
