//! Read-only views for the renderer and the GUI.

use crate::math::along;
use crate::*;

/// A robot outside its port, at the time of the last tick.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct RobotView {
    pub robot: RobotId,
    pub spec: RobotSpecId,
    pub tag: u32,
    /// `NONE` far from every network.
    pub net: NetId,
    pub state: State,
    pub pos: Pos,
    /// End of the current leg, for its heading; equal to `pos` when hovering.
    pub to: Pos,
    pub energy: u64,
    pub key: Key,
    pub count: u32,
}

/// Robots of one kind in one network.
#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
pub struct NetCounts {
    pub total: u32,
    pub docked: u32,
    /// Docked, hovering or on the way to dock.
    pub available: u32,
    pub charging: u32,
    /// In a queue for a pad.
    pub waiting: u32,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
pub struct ItemTotals {
    /// In supplying points and not reserved.
    pub supply: u64,
    /// Requested, and neither there nor on the way.
    pub demand: u64,
}

impl Logi {
    pub(crate) fn position(&self, r: u32) -> Pos {
        let rob = &self.robots[r as usize];
        if !self.in_motion(r) {
            return rob.from;
        }
        let q = self.flight(r).covered(rob.energy, self.now - rob.depart);
        along(rob.from, rob.to, rob.dist, q)
    }

    /// `None` for ids not in use.
    pub fn robot(&self, id: RobotId) -> Option<RobotView> {
        let rob = self.robots.get(id.idx()).filter(|r| r.state != State::Dead as u8)?;
        let state = self.state(id.0);
        let energy = if self.in_motion(id.0) {
            self.flight(id.0).energy_after(rob.energy, self.now - rob.depart)
        } else {
            rob.energy
        };
        Some(RobotView {
            robot: id,
            spec: RobotSpecId(rob.spec),
            tag: rob.tag,
            net: NetId(rob.net),
            state,
            pos: self.position(id.0),
            to: rob.to,
            energy,
            key: if rob.n > 0 { rob.key } else { Key::NONE },
            count: rob.n,
        })
    }

    /// Robots outside their ports within `min..max`, in no particular order.
    /// Costs O(legs that pass near the rectangle).
    pub fn robots_in(&self, surface: SurfaceId, min: Pos, max: Pos, mut f: impl FnMut(RobotView)) {
        self.legs.for_each(surface.0, min, max, |r| {
            let rob = &self.robots[r as usize];
            // Most misses show in the bounding box of the leg alone.
            if rob.from.x.max(rob.to.x) < min.x
                || rob.from.y.max(rob.to.y) < min.y
                || rob.from.x.min(rob.to.x) >= max.x
                || rob.from.y.min(rob.to.y) >= max.y
                || rob.surface != surface.0
            {
                return;
            }
            let p = self.position(r);
            if p.x >= min.x && p.x < max.x && p.y >= min.y && p.y < max.y {
                f(self.robot(RobotId(r)).expect("listed robots exist"));
            }
        });
    }

    pub fn networks(&self) -> impl Iterator<Item = NetId> + '_ {
        (0..self.nets.len() as u32).filter(|&n| self.nets[n as usize].alive).map(NetId)
    }
    pub fn port_network(&self, p: PortId) -> NetId {
        NetId(self.ports[p.idx()].net)
    }
    pub fn point_network(&self, p: PointId) -> NetId {
        NetId(self.points[p.idx()].net)
    }
    pub fn point_tag(&self, p: PointId) -> u32 {
        self.points[p.idx()].tag
    }
    pub fn port_tag(&self, p: PortId) -> u32 {
        self.ports[p.idx()].tag
    }
    /// Docked robots of a port, `[logistic, construction]`.
    pub fn docked(&self, p: PortId) -> [u32; 2] {
        self.ports[p.idx()].docked
    }

    pub fn counts(&self, n: NetId, kind: RobotKind) -> NetCounts {
        let c = &self.nets[n.idx()].count[kind as usize];
        let of = |s: State| c[s as usize];
        NetCounts {
            total: c.iter().sum(),
            docked: of(State::Docked),
            available: of(State::Docked) + of(State::Hover) + of(State::ToDock),
            charging: of(State::Charging),
            waiting: of(State::Waiting),
        }
    }

    pub fn item_totals(&self, n: NetId, key: Key) -> ItemTotals {
        self.find_row(n.0, key).map_or(ItemTotals::default(), |r| {
            let r = &self.rows[r as usize];
            ItemTotals { supply: r.supply, demand: r.demand }
        })
    }
    /// Every item with supply or demand in the network, by key.
    pub fn items(&self, n: NetId) -> Vec<(Key, ItemTotals)> {
        let rows = self.net_rows[n.idx()].iter().map(|&r| &self.rows[r as usize]);
        let mut v: Vec<_> = rows
            .filter(|r| r.supply + r.demand > 0)
            .map(|r| (r.key, ItemTotals { supply: r.supply, demand: r.demand }))
            .collect();
        v.sort_unstable_by_key(|e| e.0);
        v
    }

    /// Takes note of what changed since the last call: each network whose supply
    /// of some item did, and as the result whether any port changed network.
    pub fn drain_changed(&mut self, mut f: impl FnMut(NetId)) -> bool {
        self.news.drain(..).for_each(|n| f(NetId(n)));
        std::mem::take(&mut self.regrouped)
    }
    /// Items a network can supply, in no particular order.
    pub fn supplies(&self, n: NetId) -> impl Iterator<Item = (Key, u64)> + '_ {
        let rows = self.net_rows.get(n.idx()).into_iter().flatten().map(|&r| &self.rows[r as usize]);
        rows.filter(|r| r.supply > 0).map(|r| (r.key, r.supply))
    }

    /// Reserved for pick-up at a point, and on the way to it.
    pub fn targeted(&self, p: PointId, key: Key) -> (u32, u32) {
        self.find_slot(p.0, key).map_or((0, 0), |s| (self.slots[s as usize].out, self.slots[s as usize].inc))
    }
}
