//! Block occupancy, claims and the signal states derived from them.

use crate::graph::sort_dedup;
use crate::*;

impl Rail {
    pub fn signal_state(&self, signal: SignalId) -> Option<SignalState> {
        self.signals.get(signal.idx()).filter(|s| s.alive).map(|s| s.state)
    }

    /// The block a signal leads into.
    pub fn signal_block(&self, signal: SignalId) -> Option<BlockId> {
        let s = self.signals.get(signal.idx()).filter(|s| s.alive)?;
        let &(p, _) = self.joints[s.joint as usize].ends[s.side as usize ^ 1].first()?;
        Some(self.block_of(PieceId(p)))
    }

    /// The signals at the exits of a chain signal's block.
    pub fn signal_exits(&self, signal: SignalId) -> impl Iterator<Item = SignalId> + '_ {
        self.signals.get(signal.idx()).into_iter().flat_map(|s| s.next.iter().map(|&n| SignalId(n)))
    }

    /// Holds a signal shut, or lets it go. A train that has already claimed
    /// the block behind it still passes.
    pub fn set_signal_closed(&mut self, signal: SignalId, closed: bool) -> Result<(), RailError> {
        self.commit();
        let s = self.signals.get_mut(signal.idx()).filter(|s| s.alive).ok_or(RailError::Invalid)?;
        if s.closed != closed {
            s.closed = closed;
            let (joint, side) = (s.joint, s.side);
            if let Some(&(p, _)) = self.joints[joint as usize].ends[side as usize ^ 1].first() {
                let b = self.sections[self.pieces[p as usize].sec as usize].block;
                self.free(b);
            }
            for i in 0..self.joints[joint as usize].ends[side as usize].len() {
                let (p, end) = self.joints[joint as usize].ends[side as usize][i];
                let dart = self.dart_of(p, end ^ 1);
                let flags = &mut self.nodes[dart as usize].flags;
                *flags = if closed { *flags | SHUT } else { *flags & !SHUT };
            }
            self.update_signals(&[signal.0]);
        }
        Ok(())
    }

    // ---- occupancy ----

    fn soil(&mut self, b: u32) {
        let block = &mut self.blocks[b as usize];
        if !block.dirty {
            block.dirty = true;
            self.dirty_blocks.push(b);
        }
    }

    /// Lets the trains waiting for a block try again next tick.
    fn free(&mut self, b: u32) {
        let block = &mut self.blocks[b as usize];
        if !block.waiters.is_empty() && !block.freed {
            block.freed = true;
            self.freed.push(b);
        }
    }

    pub(crate) fn occupy(&mut self, t: u32, sec: u32) {
        let s = &mut self.sections[sec as usize];
        s.trains.push(t);
        let b = s.block;
        if s.trains.len() == 1 {
            self.nodes[(sec << 1) as usize].flags |= BUSY;
            self.nodes[(sec << 1) as usize + 1].flags |= BUSY;
        }
        let block = &mut self.blocks[b as usize];
        block.occ += 1;
        if block.tenant == NIL {
            block.tenant = t;
        } else if block.tenant != t {
            let first = block.tenant != MANY;
            block.tenant = MANY;
            self.motion[t as usize].watch = true;
            if first {
                for &s in &self.blocks[b as usize].secs {
                    for &u in &self.sections[s as usize].trains {
                        self.motion[u as usize].watch = true;
                    }
                }
            }
        }
        if self.blocks[b as usize].occ == 1 {
            self.soil(b);
        }
    }

    pub(crate) fn vacate(&mut self, t: u32, sec: u32) {
        let s = &mut self.sections[sec as usize];
        if let Some(i) = s.trains.iter().position(|&x| x == t) {
            s.trains.swap_remove(i);
        }
        let b = s.block;
        if s.trains.is_empty() {
            self.nodes[(sec << 1) as usize].flags &= !BUSY;
            self.nodes[(sec << 1) as usize + 1].flags &= !BUSY;
        }
        let block = &mut self.blocks[b as usize];
        block.occ -= 1;
        if block.occ == 0 {
            block.tenant = NIL;
            self.soil(b);
        } else if block.tenant == MANY {
            let mut all = self.blocks[b as usize].secs.iter().flat_map(|&s| &self.sections[s as usize].trains);
            let one = all.next().copied().unwrap_or(NIL);
            if all.all(|&u| u == one) {
                self.blocks[b as usize].tenant = one;
            }
        }
        self.free(b);
    }

    pub(crate) fn claim(&mut self, t: u32, b: u32) {
        let block = &mut self.blocks[b as usize];
        debug_assert!(block.claimed_by == NIL || block.claimed_by == t);
        block.claimed_by = t;
        block.claims += 1;
        self.soil(b);
    }

    pub(crate) fn unclaim(&mut self, b: u32) {
        let block = &mut self.blocks[b as usize];
        block.claims -= 1;
        if block.claims == 0 {
            block.claimed_by = NIL;
        }
        self.soil(b);
        self.free(b);
    }

    /// Gives up every block claimed but not entered.
    pub(crate) fn lift_claims(&mut self, t: u32) {
        let tr = &self.trains[t as usize];
        for i in tr.front..tr.auth {
            let tr = &self.trains[t as usize];
            let (from, to) = (tr.route[i as usize].dart, tr.route[i as usize + 1].dart);
            if self.nodes[from as usize].end_sig != NIL {
                self.unclaim(self.block_at(to));
            }
        }
        self.reset_auth(t);
    }

    // ---- claiming ahead ----

    /// Whether route entry `k` may be claimed: its block is free, or used only
    /// by this train with the tail out before the head gets there.
    fn is_clear(&self, t: u32, k: usize) -> bool {
        let tr = &self.trains[t as usize];
        let b = self.block_at(tr.route[k].dart);
        let block = &self.blocks[b as usize];
        if (block.occ > 0 && block.tenant != t) || (block.claimed_by != NIL && block.claimed_by != t) {
            return false;
        }
        // Also looks at entries of the claim being put together, which are not
        // on record yet.
        let mut gap = 0;
        for h in tr.route[tr.tail as usize..k].iter().rev() {
            if self.block_at(h.dart) == b {
                return false;
            }
            gap += self.nodes[h.dart as usize].len as i64;
            if gap >= tr.len {
                break;
            }
        }
        true
    }

    /// Tries to pass the signal at the end of the authority. A chain signal
    /// takes the following ones with it, up to and including a normal one.
    pub(crate) fn claim_ahead(&mut self, t: u32) -> Claim {
        self.counters.claims += 1;
        let tr = &self.trains[t as usize];
        let (from, last) = (tr.auth as usize, tr.route.len() - 1);
        let mut i = from;
        loop {
            let next = tr.route[i + 1];
            if self.sections[(next.dart >> 1) as usize].gen != next.gen {
                // Up to here the way is known and claimed, so go that far.
                return Claim::Stale;
            }
            let sig = self.nodes[tr.route[i].dart as usize].end_sig;
            i += 1;
            let mut chain = true;
            if sig != NIL {
                let s = &self.signals[sig as usize];
                if s.closed || !self.is_clear(t, i) {
                    return Claim::Refused(self.block_at(next.dart));
                }
                chain = s.kind == SignalKind::Chain;
            }
            // On to the end of the block.
            while i < last && self.nodes[tr.route[i].dart as usize].end_sig == NIL {
                let next = tr.route[i + 1];
                if self.sections[(next.dart >> 1) as usize].gen != next.gen {
                    return Claim::Stale;
                }
                i += 1;
            }
            if i == last || !chain {
                break;
            }
        }
        for k in from..i {
            let tr = &self.trains[t as usize];
            if self.nodes[tr.route[k].dart as usize].end_sig != NIL {
                let b = self.block_at(tr.route[k + 1].dart);
                self.claim(t, b);
            }
        }
        let tr = &mut self.trains[t as usize];
        for h in &tr.route[from + 1..=i] {
            tr.auth_end += self.nodes[h.dart as usize].len as i64;
        }
        tr.auth = i as u32;
        self.set_limit(t);
        Claim::Granted
    }

    /// Lists a refused train on the block that refused it. Its place in the
    /// queue dates from the first refusal.
    pub(crate) fn wait_for(&mut self, t: u32, b: u32) {
        let tr = &mut self.trains[t as usize];
        if tr.ticket == 0 {
            self.next_ticket += 1;
            tr.ticket = self.next_ticket;
        }
        tr.wait_block = b;
        self.blocks[b as usize].waiters.push(t);
    }

    pub(crate) fn stop_waiting(&mut self, t: u32) {
        let b = core::mem::replace(&mut self.trains[t as usize].wait_block, NIL);
        if b != NIL {
            self.blocks[b as usize].waiters.retain(|&x| x != t);
        }
        self.trains[t as usize].ticket = 0;
    }

    /// Lets trains refused by blocks released last tick try again, the one
    /// that has waited longest first.
    pub(crate) fn wake_blocks(&mut self) {
        if self.freed.is_empty() {
            return;
        }
        let mut list = core::mem::take(&mut self.scratch);
        list.clear();
        for i in 0..self.freed.len() {
            let block = &mut self.blocks[self.freed[i] as usize];
            block.freed = false;
            list.append(&mut block.waiters);
        }
        self.freed.clear();
        for &t in &list {
            self.trains[t as usize].wait_block = NIL;
        }
        list.sort_unstable_by_key(|&t| self.trains[t as usize].ticket);
        for &t in &list {
            match self.claim_ahead(t) {
                Claim::Refused(b) => self.wait_for(t, b),
                Claim::Granted => {
                    self.trains[t as usize].ticket = 0;
                    self.disarm(t);
                    self.activate(t);
                }
                Claim::Stale => {
                    self.trains[t as usize].ticket = 0;
                    self.disarm(t);
                    self.reroute(t);
                }
            }
        }
        self.scratch = list;
    }

    // ---- derived states ----

    /// Finds the exits of the chain signals in `list` again and recomputes
    /// the state of all of them.
    pub(crate) fn relink_signals(&mut self, mut list: Vec<u32>) {
        sort_dedup(&mut list);
        for &s in &list {
            for n in core::mem::take(&mut self.signals[s as usize].next) {
                self.signals[n as usize].deps.retain(|&x| x != s);
            }
        }
        let mut stack = Vec::new();
        for &s in &list {
            let sig = &self.signals[s as usize];
            if !sig.alive || sig.kind != SignalKind::Chain {
                continue;
            }
            let mut next = Vec::new();
            stack.extend(self.joints[sig.joint as usize].ends[sig.side as usize ^ 1].iter().map(|&e| self.entered(e)));
            self.search.start_marks(self.nodes.len());
            stack.retain(|&d| self.search.mark(d));
            while let Some(d) = stack.pop() {
                let node = self.nodes[d as usize];
                if node.end_sig != NIL {
                    next.push(node.end_sig);
                    continue;
                }
                for i in 0..node.n as usize {
                    let n = self.succ(d, i);
                    if self.search.mark(n) {
                        stack.push(n);
                    }
                }
            }
            sort_dedup(&mut next);
            for &n in &next {
                let deps = &mut self.signals[n as usize].deps;
                if let Err(i) = deps.binary_search(&s) {
                    deps.insert(i, s);
                }
            }
            self.signals[s as usize].next = next;
        }
        self.update_signals(&list);
    }

    /// State from the block alone: `Open` if nothing there forbids passing.
    fn block_state(&self, s: u32) -> SignalState {
        let sig = &self.signals[s as usize];
        if sig.closed {
            return SignalState::ClosedByCircuit;
        }
        let Some(&(p, _)) = self.joints[sig.joint as usize].ends[sig.side as usize ^ 1].first() else {
            return SignalState::Open;
        };
        let b = &self.blocks[self.sections[self.pieces[p as usize].sec as usize].block as usize];
        if b.occ > 0 {
            SignalState::Closed
        } else if b.claimed_by != NIL {
            SignalState::Reserved
        } else {
            SignalState::Open
        }
    }

    pub(crate) fn refresh_signals(&mut self) {
        if self.dirty_blocks.is_empty() {
            return;
        }
        let mut list = core::mem::take(&mut self.scratch);
        list.clear();
        for i in 0..self.dirty_blocks.len() {
            let b = &mut self.blocks[self.dirty_blocks[i] as usize];
            b.dirty = false;
            if b.alive {
                list.extend(&b.entry);
            }
        }
        self.dirty_blocks.clear();
        sort_dedup(&mut list);
        self.update_signals(&list);
        self.scratch = list;
    }

    /// Recomputes the listed signals and every chain signal that depends on a
    /// change. Chain signals may form cycles, so the affected ones start as
    /// open as their blocks allow and are lowered until nothing changes. The
    /// result is a property of the network, not of the order of events.
    fn update_signals(&mut self, list: &[u32]) {
        let mut closure = core::mem::take(&mut self.closure);
        closure.clear();
        for &s in list {
            if !self.signals[s as usize].alive {
                continue;
            }
            if self.signals[s as usize].kind == SignalKind::Chain {
                self.enclose(&mut closure, s);
                continue;
            }
            self.counters.signal_updates += 1;
            let state = self.block_state(s);
            let sig = &mut self.signals[s as usize];
            if sig.state != state {
                let turned = (sig.state == SignalState::Open) != (state == SignalState::Open);
                sig.state = state;
                self.events.push(Event::Signal { signal: SignalId(s), state });
                if turned {
                    for i in 0..self.signals[s as usize].deps.len() {
                        let d = self.signals[s as usize].deps[i];
                        self.enclose(&mut closure, d);
                    }
                }
            }
        }
        let mut i = 0;
        while i < closure.len() {
            let s = closure[i].0;
            for k in 0..self.signals[s as usize].deps.len() {
                let d = self.signals[s as usize].deps[k];
                self.enclose(&mut closure, d);
            }
            self.signals[s as usize].state = self.block_state(s);
            i += 1;
        }
        loop {
            let mut changed = false;
            for &(s, _) in &closure {
                self.counters.signal_updates += 1;
                let sig = &self.signals[s as usize];
                if !matches!(sig.state, SignalState::Open | SignalState::Partial) {
                    continue;
                }
                let state = self.exits_state(sig);
                if state != sig.state {
                    self.signals[s as usize].state = state;
                    changed = true;
                }
            }
            if !changed {
                break;
            }
        }
        for &(s, before) in &closure {
            self.in_closure[s as usize] = false;
            let state = self.signals[s as usize].state;
            if state != before {
                self.events.push(Event::Signal { signal: SignalId(s), state });
            }
        }
        self.closure = closure;
    }

    fn enclose(&mut self, closure: &mut Vec<(u32, SignalState)>, s: u32) {
        if !core::mem::replace(&mut self.in_closure[s as usize], true) {
            closure.push((s, self.signals[s as usize].state));
        }
    }

    fn exits_state(&self, sig: &Signal) -> SignalState {
        let (mut all, mut any) = (true, sig.next.is_empty());
        for &n in &sig.next {
            match self.signals[n as usize].state {
                SignalState::Open => any = true,
                SignalState::Partial => {
                    any = true;
                    all = false;
                }
                _ => all = false,
            }
        }
        match (all, any) {
            (true, _) => SignalState::Open,
            (_, true) => SignalState::Partial,
            _ => SignalState::Closed,
        }
    }
}

pub(crate) enum Claim {
    Granted,
    /// The block that is in the way.
    Refused(u32),
    /// The route no longer matches the track.
    Stale,
}
