//! Hubs, silos and landing pads, what they ask of each other, and the pods
//! between them.
//!
//! All three are nodes at a location. Per location, force and item the market
//! lists those that want it and those that have it; only an entry something
//! happened to is looked at.

use crate::*;

int_enum! {
    pub(crate) enum NodeKind {
        Hub = 0,
        Silo = 1,
        Pad = 2,
    }
}

record! {
    /// An item wanted at a hub or a pad.
    #[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
    pub struct Request {
        pub key: Key,
        pub count: u32,
        /// Smallest delivery; zero for the default.
        pub min: u32,
        /// Only asked for at this location; `NONE` for everywhere.
        pub from: LocationId,
        /// Hubs only: may come from silos.
        pub planet: bool,
        /// Hubs only: may come from other platforms.
        pub platforms: bool,
    }
}

impl Request {
    pub fn from_planet(key: Key, count: u32, from: LocationId) -> Request {
        Request { key, count, min: 0, from, planet: true, platforms: false }
    }
}

record! {
    #[derive(Clone, Copy, Default)]
    pub(crate) struct Stock {
        key: Key,
        have: u32,
        /// On its way here.
        coming: u32,
    }
}

record! {
    #[derive(Clone, Default)]
    pub(crate) struct Node {
        pub alive: bool,
        pub kind: u8,
        /// The platform of a hub; the caller's tag otherwise.
        pub owner: u32,
        pub force: u8,
        pub at: LocationId,
        /// A hub or pad takes pods; a silo has a rocket standing ready.
        pub open: bool,
        /// A hub hands items to pads.
        pub gives: bool,
        /// A hub hands items to other hubs.
        pub shares: bool,
        /// Tick of arrival. Those that came first are served first.
        pub since: Tick,
        /// Pods on their way here.
        pub inbound: u32,
        /// By key; covers every key in `wants`.
        pub stock: Vec<Stock>,
        pub wants: Vec<Request>,
    }
}

/// What the requests of a node for one key add up to where it is.
#[derive(Default)]
struct Want {
    count: u32,
    min: u32,
    planet: bool,
    platforms: bool,
}

impl Node {
    fn find(&self, k: Key) -> Result<usize, usize> {
        self.stock.binary_search_by_key(&k, |s| s.key)
    }
    pub fn have(&self, k: Key) -> u32 {
        self.find(k).map_or(0, |i| self.stock[i].have)
    }
    fn coming(&self, k: Key) -> u32 {
        self.find(k).map_or(0, |i| self.stock[i].coming)
    }
    fn stock_mut(&mut self, k: Key) -> &mut Stock {
        let i = self.find(k).unwrap_or_else(|i| {
            self.stock.insert(i, Stock { key: k, have: 0, coming: 0 });
            i
        });
        &mut self.stock[i]
    }
    fn want(&self, k: Key) -> Want {
        let mut sum = Want::default();
        for w in self.wants.iter().filter(|w| w.key == k && (w.from.is_none() || w.from == self.at)) {
            sum.count = sum.count.saturating_add(w.count);
            sum.min = sum.min.max(w.min);
            sum.planet |= w.planet;
            sum.platforms |= w.platforms;
        }
        sum
    }
    fn missing(&self, k: Key) -> u32 {
        self.want(k).count.saturating_sub(self.have(k)).saturating_sub(self.coming(k))
    }
    /// What it can give away.
    fn spare(&self, k: Key) -> u32 {
        match self.kind == NodeKind::Hub as u8 {
            true => self.have(k).saturating_sub(self.want(k).count),
            false => self.have(k),
        }
    }
}

/// Location, force and item.
pub(crate) type Trade = (u16, u8, u32);

#[derive(Clone, Default)]
pub(crate) struct Entry {
    demand: Vec<u32>,
    supply: Vec<u32>,
    /// What the last [`Effect::Demand`] said.
    pub told: u32,
    pub queued: bool,
}

record! {
    #[derive(Clone)]
    pub(crate) struct Pod {
        pub alive: bool,
        pub from: End,
        pub to: End,
        pub depart: Tick,
        pub arrive: Tick,
        pub tag: u32,
        pub cargo: Vec<(Key, u32)>,
    }
}

fn enter(list: &mut Vec<u32>, n: u32, on: bool) -> bool {
    match (list.binary_search(&n), on) {
        (Err(i), true) => {
            list.insert(i, n);
            true
        }
        (Ok(i), false) => {
            list.remove(i);
            true
        }
        _ => false,
    }
}

impl Space {
    // ---- nodes ----

    pub(crate) fn add_node(&mut self, n: Node) -> u32 {
        alloc(&mut self.nodes, &mut self.free_nodes, n)
    }
    pub(crate) fn remove_node(&mut self, n: u32) {
        self.move_node(n, LocationId::NONE);
        self.nodes[n as usize].alive = false;
        self.release(n);
    }
    /// The id is free again once nothing is on its way there.
    fn release(&mut self, n: u32) {
        let node = &mut self.nodes[n as usize];
        if !node.alive && node.inbound == 0 {
            *node = Node::default();
            self.free_nodes.push(n);
        }
    }

    /// Brings the market entry of `(n, k)` up to date and has it looked at if
    /// anyone asks.
    fn relist(&mut self, n: u32, k: Key) {
        let node = &self.nodes[n as usize];
        if node.at.is_none() {
            return;
        }
        let kind = node.kind;
        let wants = kind != NodeKind::Silo as u8 && node.want(k).count > 0;
        let gives = kind != NodeKind::Pad as u8 && node.have(k) > 0;
        self.list(n, k, wants, gives);
    }

    fn list(&mut self, n: u32, k: Key, wants: bool, gives: bool) {
        let node = &self.nodes[n as usize];
        let trade = (node.at.0, node.force, k.0);
        if !wants && !gives && !self.market.contains_key(&trade) {
            return;
        }
        let e = self.market.entry(trade).or_default();
        enter(&mut e.demand, n, wants);
        enter(&mut e.supply, n, gives);
        if !e.queued && (!e.demand.is_empty() || e.told != 0) {
            e.queued = true;
            self.trades.push(trade);
        }
    }

    pub(crate) fn move_node(&mut self, n: u32, to: LocationId) {
        for i in 0..self.nodes[n as usize].stock.len() {
            let k = self.nodes[n as usize].stock[i].key;
            if self.nodes[n as usize].at.is_some() {
                self.list(n, k, false, false);
            }
        }
        let node = &mut self.nodes[n as usize];
        node.at = to;
        node.since = self.now;
        self.relist_all(n);
    }

    fn relist_all(&mut self, n: u32) {
        for i in 0..self.nodes[n as usize].stock.len() {
            self.relist(n, self.nodes[n as usize].stock[i].key);
        }
    }

    pub(crate) fn set_gates(&mut self, n: u32, open: bool, gives: bool) {
        let node = &mut self.nodes[n as usize];
        if (node.open, node.gives) != (open, gives) {
            (node.open, node.gives) = (open, gives);
            self.relist_all(n);
        }
    }

    /// The market as loaded nodes imply it, without queueing anything.
    pub(crate) fn rebuild_market(&mut self, told: Vec<(Trade, u32)>, trades: Vec<Trade>) {
        for n in 0..self.nodes.len() as u32 {
            if self.nodes[n as usize].alive {
                self.relist_all(n);
            }
        }
        self.trades.clear();
        self.market.values_mut().for_each(|e| e.queued = false);
        for (t, n) in told {
            self.market.entry(t).or_default().told = n;
        }
        for t in trades {
            self.market.entry(t).or_default().queued = true;
            self.trades.push(t);
        }
    }

    fn node_ref(&self, n: u32, kind: NodeKind) -> Result<&Node, SpaceError> {
        self.nodes.get(n as usize).filter(|x| x.alive && x.kind == kind as u8).ok_or(SpaceError::Unknown)
    }

    fn add_fixed(&mut self, kind: NodeKind, at: LocationId, force: ForceId, open: bool, tag: u32) -> Result<u32, SpaceError> {
        if at.idx() >= self.map.locations.len() {
            return Err(SpaceError::Unknown);
        }
        let node = Node { alive: true, kind: kind as u8, owner: tag, force: force.0, at, open, since: self.now, ..Default::default() };
        Ok(self.add_node(node))
    }

    /// A silo on the ground at `at`, without a rocket.
    pub fn add_silo(&mut self, at: LocationId, force: ForceId, tag: u32) -> Result<SiloId, SpaceError> {
        self.add_fixed(NodeKind::Silo, at, force, false, tag).map(SiloId)
    }
    pub fn add_pad(&mut self, at: LocationId, force: ForceId, tag: u32) -> Result<PadId, SpaceError> {
        self.add_fixed(NodeKind::Pad, at, force, true, tag).map(PadId)
    }
    pub fn remove_silo(&mut self, s: SiloId) -> Result<(), SpaceError> {
        self.node_ref(s.0, NodeKind::Silo)?;
        self.remove_node(s.0);
        Ok(())
    }
    /// Pods on their way to it will report their cargo lost.
    pub fn remove_pad(&mut self, s: PadId) -> Result<(), SpaceError> {
        self.node_ref(s.0, NodeKind::Pad)?;
        self.remove_node(s.0);
        Ok(())
    }

    /// Whether a rocket stands ready. The crate clears it at each launch.
    pub fn set_silo_ready(&mut self, s: SiloId, ready: bool) -> Result<(), SpaceError> {
        self.node_ref(s.0, NodeKind::Silo)?;
        self.set_gates(s.0, ready, false);
        Ok(())
    }

    /// Items that fit one rocket and one pod dropped by a hub. Zero: it cannot
    /// be sent that way.
    pub fn set_item_loads(&mut self, item: ItemId, per_rocket: u32, per_pod: u32) {
        if self.loads.len() <= item.idx() {
            self.loads.resize(item.idx() + 1, [0; 2]);
        }
        self.loads[item.idx()] = [per_rocket, per_pod];
        self.requeue_all();
    }

    /// The rules of trade changed.
    pub(crate) fn requeue_all(&mut self) {
        for (&t, e) in self.market.iter_mut().filter(|(_, e)| !e.queued && !e.demand.is_empty()) {
            e.queued = true;
            self.trades.push(t);
        }
    }

    fn set_have(&mut self, n: u32, key: Key, have: u32) -> bool {
        let node = &mut self.nodes[n as usize];
        if node.have(key) == have {
            return false;
        }
        node.stock_mut(key).have = have;
        self.relist(n, key);
        true
    }

    /// What a silo could load. Absolute, like the two below; the crate does the
    /// sums for its own effects.
    pub fn set_silo_stock(&mut self, s: SiloId, key: Key, have: u32) -> Result<(), SpaceError> {
        self.node_ref(s.0, NodeKind::Silo)?;
        self.set_have(s.0, key, have);
        Ok(())
    }
    pub fn set_pad_stock(&mut self, s: PadId, key: Key, have: u32) -> Result<(), SpaceError> {
        self.node_ref(s.0, NodeKind::Pad)?;
        self.set_have(s.0, key, have);
        Ok(())
    }
    /// Counts as activity if it changes anything.
    pub fn set_hub_stock(&mut self, p: PlatformId, key: Key, have: u32) -> Result<(), SpaceError> {
        self.check(p)?;
        if self.set_have(self.platforms[p.idx()].node, key, have) {
            self.stir(p.0, true);
        }
        Ok(())
    }

    fn set_wants(&mut self, n: u32, wants: &[Request]) -> Result<(), SpaceError> {
        if wants.iter().any(|w| w.key.is_none() || (w.from.is_some() && w.from.idx() >= self.map.locations.len())) {
            return Err(SpaceError::Invalid);
        }
        let node = &mut self.nodes[n as usize];
        node.wants.clear();
        node.wants.extend_from_slice(wants);
        wants.iter().for_each(|w| _ = node.stock_mut(w.key));
        self.relist_all(n);
        Ok(())
    }
    /// Replaces the requests of a platform.
    pub fn set_requests(&mut self, p: PlatformId, wants: &[Request]) -> Result<(), SpaceError> {
        self.check(p)?;
        self.set_wants(self.platforms[p.idx()].node, wants)?;
        self.stir(p.0, false);
        Ok(())
    }
    pub fn set_pad_requests(&mut self, s: PadId, wants: &[Request]) -> Result<(), SpaceError> {
        self.node_ref(s.0, NodeKind::Pad)?;
        self.set_wants(s.0, wants)
    }
    /// Whether other platforms at the same place may request from this one.
    pub fn set_sharing(&mut self, p: PlatformId, shares: bool) -> Result<(), SpaceError> {
        self.check(p)?;
        let n = self.platforms[p.idx()].node;
        self.nodes[n as usize].shares = shares;
        self.relist_all(n);
        Ok(())
    }

    // ---- matching ----

    /// Matches every entry something happened to since the last call.
    pub(crate) fn trade(&mut self) {
        if self.trades.is_empty() {
            return;
        }
        // Sending off cargo may queue entries again; those wait a tick.
        let mut trades = std::mem::replace(&mut self.trades, std::mem::take(&mut self.trades_done));
        trades.sort_unstable();
        for &t in &trades {
            self.work.trades += 1;
            self.match_up(t);
        }
        trades.clear();
        self.trades_done = trades;
    }

    fn match_up(&mut self, t: Trade) {
        let key = Key(t.2);
        let mut queue = std::mem::take(&mut self.scratch);
        queue.clear();
        let e = self.market.get_mut(&t).expect("a queued entry stays");
        e.queued = false;
        queue.extend_from_slice(&e.demand);
        queue.sort_unstable_by_key(|&n| (self.nodes[n as usize].since, n));
        let mut short = 0u32;
        for &d in &queue {
            while self.nodes[d as usize].open && self.nodes[d as usize].missing(key) > 0 {
                let Some((s, n)) = self.find_supply(t, d, key) else { break };
                self.send(s, d, key, n);
            }
            let node = &self.nodes[d as usize];
            if node.kind == NodeKind::Hub as u8 && node.open && node.want(key).planet {
                short = short.saturating_add(node.missing(key));
            }
        }
        self.scratch = queue;
        let e = self.market.get_mut(&t).expect("a queued entry stays");
        if e.told != short {
            e.told = short;
            self.out.effects.push(Effect::Demand { location: LocationId(t.0), force: ForceId(t.1), key, missing: short });
        }
    }

    /// The node that can send the most of `key` to `d`, and how much.
    fn find_supply(&self, t: Trade, d: u32, key: Key) -> Option<(u32, u32)> {
        let to = &self.nodes[d as usize];
        let (want, missing) = (to.want(key), to.missing(key));
        let to_hub = to.kind == NodeKind::Hub as u8;
        let loads = self.loads.get(key.item().idx()).copied().unwrap_or_default();
        let mut best: Option<(u32, u32)> = None;
        for &s in &self.market[&t].supply {
            let from = &self.nodes[s as usize];
            let silo = from.kind == NodeKind::Silo as u8;
            let may = match (silo, to_hub) {
                (true, true) => from.open && want.planet,
                (true, false) => false,
                (false, true) => s != d && from.shares && want.platforms,
                (false, false) => from.gives,
            };
            let cap = loads[!silo as usize];
            if !may || cap == 0 {
                continue;
            }
            let least = match want.min {
                0 if silo && self.tuning.full_rockets => cap,
                0 => 1,
                m => m.min(cap),
            };
            let n = from.spare(key).min(cap).min(missing.max(least));
            if n >= least && best.is_none_or(|(_, b)| n > b) {
                best = Some((s, n));
            }
        }
        best
    }

    fn end_of(&self, n: u32) -> End {
        let node = &self.nodes[n as usize];
        match NodeKind::from_u8(node.kind) {
            Some(NodeKind::Silo) => End::Silo(SiloId(n)),
            Some(NodeKind::Pad) => End::Pad(PadId(n)),
            _ => End::Hub(PlatformId(node.owner)),
        }
    }

    fn send(&mut self, s: u32, d: u32, key: Key, count: u32) {
        let (from, to) = (self.end_of(s), self.end_of(d));
        self.nodes[s as usize].stock_mut(key).have -= count;
        self.relist(s, key);
        if let End::Hub(p) = from {
            self.stir(p.0, true);
        } else {
            self.set_gates(s, false, false);
        }
        let pod = self.start_pod(from, to, &[(key, count)], 0);
        self.out.effects.push(Effect::Send { pod, from, to, key, count });
    }

    // ---- pods ----

    fn node_of(&self, e: End) -> Option<u32> {
        match e {
            End::Silo(s) => Some(s.0),
            End::Pad(s) => Some(s.0),
            End::Hub(p) => Some(self.platforms[p.idx()].node),
            End::Ground { .. } => None,
        }
    }

    /// Puts back a pod that was already on its way, `left` ticks from landing.
    pub fn add_pod(&mut self, from: End, to: End, cargo: &[(Key, u32)], tag: u32, left: u32) -> Result<PodId, SpaceError> {
        for e in [from, to] {
            match e {
                End::Silo(s) => _ = self.node_ref(s.0, NodeKind::Silo)?,
                End::Pad(d) => _ = self.node_ref(d.0, NodeKind::Pad)?,
                End::Hub(p) => self.check(p)?,
                End::Ground { location, .. } => _ = self.location(location).ok_or(SpaceError::Unknown)?,
            }
        }
        if matches!(to, End::Silo(_)) || !Self::cargo_is_sound(cargo) {
            return Err(SpaceError::Invalid);
        }
        Ok(self.start_pod_for(from, to, cargo, tag, left))
    }

    fn start_pod(&mut self, from: End, to: End, cargo: &[(Key, u32)], tag: u32) -> PodId {
        let t = &self.tuning;
        let ticks = match (from, to) {
            (End::Silo(_), _) => t.pod_up,
            (_, End::Hub(_)) => t.pod_across,
            _ => t.pod_down,
        };
        self.start_pod_for(from, to, cargo, tag, ticks)
    }
    fn start_pod_for(&mut self, from: End, to: End, cargo: &[(Key, u32)], tag: u32, ticks: u32) -> PodId {
        let arrive = self.now + ticks.max(1) as Tick;
        let id = self.free_pods.pop().unwrap_or(self.pods.len() as u32);
        if id as usize == self.pods.len() {
            self.pods.push(Pod { alive: false, from, to, depart: 0, arrive: 0, tag: 0, cargo: vec![] });
        }
        // The slot keeps its cargo list, so a steady flow does not allocate.
        let pod = &mut self.pods[id as usize];
        (pod.alive, pod.from, pod.to, pod.tag) = (true, from, to, tag);
        (pod.depart, pod.arrive) = (self.now, arrive);
        pod.cargo.extend_from_slice(cargo);
        if let Some(n) = self.node_of(to) {
            self.nodes[n as usize].inbound += 1;
            for &(k, c) in cargo {
                self.nodes[n as usize].stock_mut(k).coming += c;
                self.relist(n, k);
            }
        }
        if let End::Hub(p) = to {
            // It has to wait for this one now, whatever else it lacks.
            if self.platforms[p.idx()].state == State::NoThrust as u8 {
                self.enqueue(p.0);
            }
        }
        self.out.wakes.push(Wake { at: arrive, token: token(POD, id) });
        PodId(id)
    }

    fn cargo_is_sound(cargo: &[(Key, u32)]) -> bool {
        cargo.iter().all(|&(k, n)| k.is_some() && n > 0 && n < 1 << 30)
    }

    /// Launches a rocket the caller has loaded, to a platform above. The crate
    /// changes no stock but what is on its way there. A platform that still
    /// lacks its starter pack comes into being when the pod lands.
    pub fn launch(&mut self, s: SiloId, p: PlatformId, cargo: &[(Key, u32)], tag: u32) -> Result<PodId, SpaceError> {
        self.check(p)?;
        let at = self.node_ref(s.0, NodeKind::Silo)?.at;
        let pl = &self.platforms[p.idx()];
        let unbuilt = pl.stage != Stage::Built as u8;
        if pl.at != at || !(unbuilt || self.nodes[pl.node as usize].open) {
            return Err(SpaceError::NotThere);
        }
        if !Self::cargo_is_sound(cargo) {
            return Err(SpaceError::Invalid);
        }
        if unbuilt {
            self.platforms[p.idx()].stage = Stage::OnTheWay as u8;
            self.enqueue(p.0);
        }
        self.set_gates(s.0, false, false);
        Ok(self.start_pod(End::Silo(s), End::Hub(p), cargo, tag))
    }

    /// Sends a pod the caller has loaded from a hub to a pad, another hub at
    /// the same place, or the bare ground.
    pub fn drop_from(&mut self, p: PlatformId, to: End, cargo: &[(Key, u32)], tag: u32) -> Result<PodId, SpaceError> {
        self.check(p)?;
        let at = self.platforms[p.idx()].at;
        let there = match to {
            End::Silo(_) => return Err(SpaceError::Invalid),
            End::Pad(d) => self.node_ref(d.0, NodeKind::Pad)?.at,
            End::Hub(q) => {
                self.check(q)?;
                let n = &self.nodes[self.platforms[q.idx()].node as usize];
                if n.open && q != p { n.at } else { LocationId::NONE }
            }
            End::Ground { location, .. } => location,
        };
        if at.is_none() || at != there {
            return Err(SpaceError::NotThere);
        }
        if !Self::cargo_is_sound(cargo) {
            return Err(SpaceError::Invalid);
        }
        self.stir(p.0, true);
        Ok(self.start_pod(End::Hub(p), to, cargo, tag))
    }

    pub(crate) fn land(&mut self, id: u32) {
        let Some(pod) = self.pods.get(id as usize).filter(|p| p.alive && p.arrive == self.now) else { return };
        self.work.pods_landed += 1;
        let (from, to, tag) = (pod.from, pod.to, pod.tag);
        // Dead perhaps, but not reused while something is on its way there.
        let node = self.node_of(to);
        let there = node.is_none_or(|n| self.nodes[n as usize].alive);
        let pod_id = PodId(id);
        self.out.effects.push(Effect::Landed { pod: pod_id, from, to, tag, lost: !there });
        for i in 0..self.pods[id as usize].cargo.len() {
            let (key, count) = self.pods[id as usize].cargo[i];
            self.out.effects.push(Effect::Unload { pod: pod_id, from, to, key, count, lost: !there });
            if let Some(n) = node {
                let s = self.nodes[n as usize].stock_mut(key);
                s.coming -= count;
                if there {
                    s.have = s.have.saturating_add(count);
                    self.relist(n, key);
                }
            }
        }
        let pod = &mut self.pods[id as usize];
        pod.alive = false;
        pod.cargo.clear();
        self.free_pods.push(id);
        if let Some(n) = node {
            self.nodes[n as usize].inbound -= 1;
            self.release(n);
        }
        if let (End::Hub(p), true) = (to, there) {
            if self.platforms[p.idx()].stage == Stage::OnTheWay as u8 {
                self.platforms[p.idx()].stage = Stage::Built as u8;
            }
            self.stir(p.0, true);
        }
    }

    /// Whether every total agrees with the pods under way.
    pub(crate) fn cargo_adds_up(&self) -> bool {
        let mut coming: std::collections::BTreeMap<(u32, Key), u64> = Default::default();
        let mut inbound = vec![0u32; self.nodes.len()];
        for p in self.pods.iter().filter(|p| p.alive) {
            if let Some(n) = self.node_of(p.to) {
                inbound[n as usize] += 1;
                p.cargo.iter().for_each(|&(k, c)| *coming.entry((n, k)).or_default() += c as u64);
            }
        }
        self.nodes.iter().enumerate().all(|(n, node)| {
            node.inbound == inbound[n]
                && node.stock.windows(2).all(|w| w[0].key < w[1].key)
                && node.wants.iter().all(|w| node.find(w.key).is_ok())
                && node.stock.iter().all(|s| s.coming as u64 == coming.remove(&(n as u32, s.key)).unwrap_or(0))
        }) && coming.is_empty()
    }
}
