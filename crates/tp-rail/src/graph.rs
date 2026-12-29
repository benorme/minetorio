//! Track edits, sections and blocks.

use crate::*;

/// Pieces with their travel direction, tail to head.
pub(crate) type Run = Vec<(u32, u8)>;

/// A train taken off the track while the sections under it are rebuilt.
struct Lifted {
    train: u32,
    run: Run,
    /// Head position from the start of the run.
    head: i64,
    rest: Vec<Hop>,
}

impl Rail {
    // ---- edits ----

    /// Adds a piece. `length` must be at least the straight line between its
    /// ends, rounded up, or routing would not find shortest ways.
    pub fn add_piece(&mut self, length: u32, ends: [End; 2]) -> Result<PieceId, RailError> {
        if length == 0 || length > 1 << 24 || ends.iter().any(|e| e.side > 1) {
            return Err(RailError::Invalid);
        }
        let dx = ends[0].pos.x as i128 - ends[1].pos.x as i128;
        let dy = ends[0].pos.y as i128 - ends[1].pos.y as i128;
        if (length as i128).pow(2) < dx * dx + dy * dy {
            return Err(RailError::TooShort);
        }
        let clash = |e: &End| {
            self.joint_of.get(&e.joint).map(|&j| &self.joints[j as usize]).is_some_and(|j| j.is_used() && j.pos != e.pos)
        };
        if ends.iter().any(clash) || (ends[0].joint == ends[1].joint && ends[0].pos != ends[1].pos) {
            return Err(RailError::Invalid);
        }
        // A joint takes 255 pieces a side, far more than fit round a point.
        let crowded = |e: &End| self.joint_of.get(&e.joint).is_some_and(|&j| self.joints[j as usize].ends[e.side as usize].len() > 253);
        if ends.iter().any(crowded) {
            return Err(RailError::Taken);
        }
        let id = self.pieces.len() as u32;
        let joint = ends.map(|e| self.joint(e));
        self.pieces.push(Piece {
            alive: true,
            len: length,
            joint,
            side: [ends[0].side, ends[1].side],
            sec: NIL,
            idx: 0,
            off: 0,
            flip: false,
            cross: Vec::new(),
            stops: Vec::new(),
        });
        for e in 0..2u8 {
            let list = &mut self.joints[joint[e as usize] as usize].ends[ends[e as usize].side as usize];
            let at = list.binary_search(&(id, e)).unwrap_or_else(|i| i);
            list.insert(at, (id, e));
            self.dirty_joints.push(joint[e as usize]);
        }
        Ok(PieceId(id))
    }

    fn joint(&mut self, e: End) -> u32 {
        let next = self.joints.len() as u32;
        let j = *self.joint_of.entry(e.joint).or_insert(next);
        if j == next {
            self.joints.push(Joint { key: e.joint, pos: e.pos, ends: [Vec::new(), Vec::new()], sig: [NIL; 2] });
        }
        self.joints[j as usize].pos = e.pos;
        j
    }

    /// Removes a piece. Stops on it lose their track and close.
    pub fn remove_piece(&mut self, piece: PieceId) -> Result<(), RailError> {
        let p = self.piece_ref(piece)?;
        let (sec, joint, side) = (p.sec, p.joint, p.side);
        if sec != NIL {
            if self.is_covered(piece.0) {
                return Err(RailError::Occupied);
            }
            self.dirty_sections.push(sec);
        }
        for e in 0..2 {
            self.joints[joint[e] as usize].ends[side[e] as usize].retain(|&x| x != (piece.0, e as u8));
            self.dirty_joints.push(joint[e]);
        }
        let p = &mut self.pieces[piece.idx()];
        p.alive = false;
        for c in core::mem::take(&mut p.cross) {
            self.pieces[c as usize].cross.retain(|&x| x != piece.0);
            self.touch_piece(c);
        }
        for s in core::mem::take(&mut self.pieces[piece.idx()].stops) {
            self.stops[s as usize].at.piece = PieceId::NONE;
            self.abandon_stop(s, false);
            let name = self.stops[s as usize].name;
            self.wake_name(name);
        }
        Ok(())
    }

    /// Declares that two pieces cross at grade without sharing a joint, which
    /// puts them in one block.
    pub fn add_crossing(&mut self, a: PieceId, b: PieceId) -> Result<(), RailError> {
        self.piece_ref(a)?;
        self.piece_ref(b)?;
        if a == b {
            return Err(RailError::Invalid);
        }
        for (x, y) in [(a, b), (b, a)] {
            let list = &mut self.pieces[x.idx()].cross;
            if let Err(i) = list.binary_search(&y.0) {
                list.insert(i, y.0);
                self.touch_piece(x.0);
            }
        }
        Ok(())
    }

    /// Adds a signal for trains leaving `piece` through `end`.
    pub fn add_signal(&mut self, piece: PieceId, end: u8, kind: SignalKind) -> Result<SignalId, RailError> {
        let p = self.piece_ref(piece)?;
        if end > 1 {
            return Err(RailError::Invalid);
        }
        let (joint, side) = (p.joint[end as usize], p.side[end as usize]);
        let slot = &mut self.joints[joint as usize].sig[side as usize];
        if *slot != NIL {
            return Err(RailError::Taken);
        }
        let id = self.signals.len() as u32;
        *slot = id;
        self.signals.push(Signal {
            alive: true,
            joint,
            side,
            kind,
            closed: false,
            state: SignalState::Open,
            next: Vec::new(),
            deps: Vec::new(),
        });
        self.in_closure.push(false);
        self.dirty_joints.push(joint);
        Ok(SignalId(id))
    }

    pub fn remove_signal(&mut self, signal: SignalId) -> Result<(), RailError> {
        let s = self.signals.get_mut(signal.idx()).filter(|s| s.alive).ok_or(RailError::Invalid)?;
        s.alive = false;
        let (joint, side) = (s.joint, s.side);
        self.joints[joint as usize].sig[side as usize] = NIL;
        self.dirty_joints.push(joint);
        Ok(())
    }

    fn touch_piece(&mut self, piece: u32) {
        self.dirty_joints.push(self.pieces[piece as usize].joint[0]);
    }

    fn piece_ref(&self, piece: PieceId) -> Result<&Piece, RailError> {
        self.pieces.get(piece.idx()).filter(|p| p.alive).ok_or(RailError::Invalid)
    }

    // ---- views ----

    /// Zero for an unknown piece.
    pub fn piece_length(&self, piece: PieceId) -> u32 {
        self.piece_ref(piece).map_or(0, |p| p.len)
    }

    pub fn section_of(&self, piece: PieceId) -> SectionId {
        self.pieces.get(piece.idx()).filter(|p| p.alive).map_or(SectionId::NONE, |p| SectionId(p.sec))
    }

    pub fn section_pieces(&self, section: SectionId) -> impl Iterator<Item = PieceId> + '_ {
        self.sections.get(section.idx()).into_iter().flat_map(|s| s.pieces.iter().map(|&p| PieceId(p)))
    }

    pub fn section_count(&self) -> usize {
        self.sections.len() - self.free_sections.len()
    }

    /// Pieces that end on one side of a joint, with the end that does.
    pub fn ends_at(&self, joint: u64, side: u8) -> impl Iterator<Item = (PieceId, u8)> + '_ {
        let j = self.joint_of.get(&joint).map(|&j| &self.joints[j as usize]);
        j.into_iter().flat_map(move |j| j.ends[(side & 1) as usize].iter().map(|&(p, e)| (PieceId(p), e)))
    }

    /// Whether trains leaving a piece through `end` meet a signal there.
    pub fn has_signal(&self, piece: PieceId, end: u8) -> bool {
        self.piece_ref(piece).is_ok_and(|p| {
            let e = (end & 1) as usize;
            self.joints[p.joint[e] as usize].sig[p.side[e] as usize] != NIL
        })
    }

    pub fn block_count(&self) -> usize {
        self.blocks.iter().filter(|b| b.alive).count()
    }

    pub fn block_of(&self, piece: PieceId) -> BlockId {
        match self.section_of(piece) {
            s if s.is_none() => BlockId::NONE,
            s => BlockId(self.sections[s.idx()].block),
        }
    }

    pub fn is_block_occupied(&self, block: BlockId) -> bool {
        self.blocks.get(block.idx()).is_some_and(|b| b.occ > 0)
    }

    /// The train that has claimed the block and not entered it yet.
    pub fn block_claimant(&self, block: BlockId) -> TrainId {
        self.blocks.get(block.idx()).map_or(TrainId::NONE, |b| TrainId(b.claimed_by))
    }

    // ---- darts ----

    pub(crate) fn dart_of(&self, piece: u32, dir: u8) -> u32 {
        let p = &self.pieces[piece as usize];
        p.sec << 1 | (dir ^ p.flip as u8) as u32
    }

    /// Distance from the start of the dart to the start of the piece.
    pub(crate) fn offset_in_dart(&self, piece: u32, dart: u32) -> u32 {
        let p = &self.pieces[piece as usize];
        if dart & 1 == 0 {
            p.off
        } else {
            self.nodes[dart as usize].len - p.off - p.len
        }
    }

    pub(crate) fn dart_pieces(&self, dart: u32, mut f: impl FnMut(u32, u8)) {
        let list = &self.sections[(dart >> 1) as usize].pieces;
        let rev = (dart & 1) as u8;
        for i in 0..list.len() {
            let p = list[if rev == 1 { list.len() - 1 - i } else { i }];
            f(p, rev ^ self.pieces[p as usize].flip as u8);
        }
    }

    pub(crate) fn hop(&self, dart: u32) -> Hop {
        Hop { dart, gen: self.sections[(dart >> 1) as usize].gen }
    }

    pub(crate) fn block_at(&self, dart: u32) -> u32 {
        self.sections[(dart >> 1) as usize].block
    }

    /// Joint and arriving side at the end of a dart.
    pub(crate) fn dart_end(&self, dart: u32) -> (u32, usize) {
        let list = &self.sections[(dart >> 1) as usize].pieces;
        let p = &self.pieces[if dart & 1 == 0 { list[list.len() - 1] } else { list[0] } as usize];
        let end = ((dart & 1) as u8 ^ p.flip as u8 ^ 1) as usize;
        (p.joint[end], p.side[end] as usize)
    }

    /// The dart entered by going into `end` of `piece`.
    pub(crate) fn entered(&self, (piece, end): (u32, u8)) -> u32 {
        self.dart_of(piece, end)
    }

    fn build_node(&mut self, dart: u32) {
        let (j, side) = self.dart_end(dart);
        let joint = &self.joints[j as usize];
        let s = &self.sections[(dart >> 1) as usize];
        let last = s.pieces[s.pieces.len() - 1] as usize;
        let mut node = Node {
            len: self.pieces[last].off + self.pieces[last].len,
            end_sig: joint.sig[side],
            x: joint.pos.x,
            y: joint.pos.y,
            succ: [NIL; INLINE],
            n: 0,
            flags: if s.trains.is_empty() { 0 } else { BUSY },
            stops: s.stops[(dart & 1) as usize].len() as u16,
        };
        if node.end_sig != NIL && self.signals[node.end_sig as usize].closed {
            node.flags |= SHUT;
        }
        let one_way = joint.sig[side] == NIL && joint.sig[side ^ 1] != NIL;
        if !one_way {
            let out = &joint.ends[side ^ 1];
            node.n = out.len() as u8;
            for (slot, &e) in node.succ.iter_mut().zip(out) {
                *slot = self.entered(e);
            }
        }
        self.nodes[dart as usize] = node;
    }

    pub(crate) fn build_nodes(&mut self, sec: u32) {
        self.build_node(sec << 1);
        self.build_node(sec << 1 | 1);
    }

    pub(crate) fn succ(&self, dart: u32, i: usize) -> u32 {
        let n = &self.nodes[dart as usize];
        if (n.n as usize) <= INLINE {
            return n.succ[i];
        }
        let (j, side) = self.dart_end(dart);
        self.entered(self.joints[j as usize].ends[side ^ 1][i])
    }

    /// Brings the stop lists of a piece's section up to date.
    pub(crate) fn refresh_stops(&mut self, piece: u32) {
        let sec = self.pieces[piece as usize].sec;
        if sec == NIL || !self.pieces[piece as usize].alive {
            return;
        }
        let mut lists = [Vec::new(), Vec::new()];
        for &p in &self.sections[sec as usize].pieces {
            for &s in &self.pieces[p as usize].stops {
                let at = self.stops[s as usize].at;
                let dart = self.dart_of(p, at.dir);
                lists[(dart & 1) as usize].push((self.offset_in_dart(p, dart) + at.offset, s));
            }
        }
        for (d, l) in lists.iter_mut().enumerate() {
            l.sort_unstable();
            self.nodes[(sec << 1) as usize + d].stops = l.len() as u16;
        }
        self.sections[sec as usize].stops = lists;
    }

    // ---- commit ----

    /// Applies the edits made since the last call. Cost is in proportion to
    /// the blocks at the edited joints, so a whole layout is best added in one
    /// go. Every tick starts with this.
    pub fn commit(&mut self) {
        if self.dirty_joints.is_empty() {
            return;
        }
        let mut joints = core::mem::take(&mut self.dirty_joints);
        sort_dedup(&mut joints);
        let mut old = core::mem::take(&mut self.dirty_sections);
        let mut loose = Vec::new();
        for &j in &joints {
            for &(p, _) in self.joints[j as usize].ends.iter().flatten() {
                match self.pieces[p as usize].sec {
                    NIL => loose.push(p),
                    s => old.push(s),
                }
            }
        }
        sort_dedup(&mut old);
        let mut blocks: Vec<u32> = old.iter().map(|&s| self.sections[s as usize].block).collect();
        sort_dedup(&mut blocks);

        let lifted = self.lift_trains(&blocks);

        // Signals to look at again: at edited joints and around old blocks.
        let mut signals: Vec<u32> = joints.iter().flat_map(|&j| self.joints[j as usize].sig).filter(|&s| s != NIL).collect();
        let mut sections = Vec::new();
        for &b in &blocks {
            let b = &mut self.blocks[b as usize];
            b.alive = false;
            signals.append(&mut b.entry);
            sections.append(&mut b.secs);
        }
        self.free_blocks.extend(blocks.iter().rev());
        sections.retain(|s| old.binary_search(s).is_err());

        for &s in &old {
            let sec = &mut self.sections[s as usize];
            sec.alive = false;
            sec.gen = sec.gen.wrapping_add(1);
            loose.append(&mut sec.pieces);
            self.nodes[(s << 1) as usize] = NO_NODE;
            self.nodes[(s << 1) as usize + 1] = NO_NODE;
        }
        self.free_sections.extend(old.iter().rev());
        loose.retain(|&p| self.pieces[p as usize].alive);
        sort_dedup(&mut loose);
        for &p in &loose {
            self.pieces[p as usize].sec = NIL;
        }
        let fresh_from = sections.len();
        for &p in &loose {
            if self.pieces[p as usize].sec == NIL {
                sections.push(self.form_section(p));
            }
        }

        // Darts leading into a rebuilt section hold its old id.
        let mut around = Vec::new();
        for &s in &sections[fresh_from..] {
            for d in 0..2 {
                let (j, _) = self.dart_end(s << 1 | d);
                around.extend(self.joints[j as usize].ends.iter().flatten().map(|&(p, _)| self.pieces[p as usize].sec));
            }
        }
        sort_dedup(&mut around);
        for s in around {
            self.build_nodes(s);
        }
        for &p in &loose {
            if !self.pieces[p as usize].stops.is_empty() {
                self.refresh_stops(p);
            }
        }

        sort_dedup(&mut sections);
        self.form_blocks(&sections, &mut signals);
        self.relink_signals(signals);
        self.replace_trains(lifted);
        self.wake_no_path();
        self.refresh_signals();
    }

    /// The end that a plain run continues into, or `None` at a junction, a
    /// signal or the end of the track.
    fn run_on(&self, piece: u32, end: usize) -> Option<(u32, u8)> {
        let p = &self.pieces[piece as usize];
        let j = &self.joints[p.joint[end] as usize];
        let plain = j.sig == [NIL; 2] && j.ends[0].len() == 1 && j.ends[1].len() == 1;
        plain.then(|| j.ends[p.side[end] as usize ^ 1][0])
    }

    fn form_section(&mut self, seed: u32) -> u32 {
        // Walk back to where the run starts; a ring starts at the seed.
        let (mut first, mut out) = (seed, 0u8);
        while let Some((q, e)) = self.run_on(first, out as usize) {
            if q == seed {
                (first, out) = (seed, 0);
                break;
            }
            (first, out) = (q, e ^ 1);
        }
        let id = self.free_sections.pop().unwrap_or(self.sections.len() as u32);
        if id as usize == self.sections.len() {
            self.sections.push(Section::default());
            self.nodes.extend([NO_NODE; 2]);
        }
        let mut list = Vec::new();
        let (mut p, mut enter, mut off) = (first, out, 0u32);
        let mut crossed = false;
        loop {
            let piece = &mut self.pieces[p as usize];
            piece.sec = id;
            piece.idx = list.len() as u32;
            piece.off = off;
            piece.flip = enter == 1;
            off += piece.len;
            crossed |= !piece.cross.is_empty();
            list.push(p);
            match self.run_on(p, enter as usize ^ 1) {
                Some((q, e)) if q != first => (p, enter) = (q, e),
                _ => break,
            }
        }
        let s = &mut self.sections[id as usize];
        debug_assert!(s.trains.is_empty());
        s.alive = true;
        s.pieces = list;
        s.block = NIL;
        s.crossed = crossed;
        s.stops = [Vec::new(), Vec::new()];
        id
    }

    fn form_blocks(&mut self, sections: &[u32], signals: &mut Vec<u32>) {
        for &s in sections {
            self.sections[s as usize].block = NIL;
        }
        let mut stack = Vec::new();
        for &seed in sections {
            if self.sections[seed as usize].block != NIL {
                continue;
            }
            let id = self.free_blocks.pop().unwrap_or(self.blocks.len() as u32);
            if id as usize == self.blocks.len() {
                self.blocks.push(Block::new());
            }
            let (mut secs, mut entry) = (Vec::new(), Vec::new());
            self.sections[seed as usize].block = id;
            stack.push(seed);
            while let Some(s) = stack.pop() {
                secs.push(s);
                let mut near = |rail: &mut Rail, p: u32| {
                    let q = rail.pieces[p as usize].sec;
                    if rail.sections[q as usize].block == NIL {
                        rail.sections[q as usize].block = id;
                        stack.push(q);
                    }
                    debug_assert_eq!(rail.sections[q as usize].block, id);
                };
                for d in 0..2 {
                    let (j, side) = self.dart_end(s << 1 | d);
                    let sig = self.joints[j as usize].sig;
                    if sig[side ^ 1] != NIL {
                        entry.push(sig[side ^ 1]);
                    }
                    for x in 0..2 {
                        if x == side || sig == [NIL; 2] {
                            for i in 0..self.joints[j as usize].ends[x].len() {
                                let p = self.joints[j as usize].ends[x][i].0;
                                near(self, p);
                            }
                        }
                    }
                }
                if self.sections[s as usize].crossed {
                    for i in 0..self.sections[s as usize].pieces.len() {
                        let p = self.sections[s as usize].pieces[i] as usize;
                        for k in 0..self.pieces[p].cross.len() {
                            let q = self.pieces[p].cross[k];
                            near(self, q);
                        }
                    }
                }
            }
            sort_dedup(&mut secs);
            sort_dedup(&mut entry);
            signals.extend(&entry);
            let b = &mut self.blocks[id as usize];
            debug_assert!(b.occ == 0 && b.claims == 0 && b.waiters.is_empty());
            b.alive = true;
            b.secs = secs;
            b.entry = entry;
        }
    }

    // ---- trains and edits ----

    /// Pieces the train stands on, and with `ahead` those up to the end of its
    /// authority, with the head's distance from the start of the first.
    pub(crate) fn unroll(&self, t: u32, ahead: bool) -> (Run, i64) {
        let (tr, m) = (&self.trains[t as usize], &self.motion[t as usize]);
        let tail = m.head - tr.len;
        let last = if ahead { tr.auth } else { tr.front };
        let (mut run, mut base) = (Run::new(), 0);
        let mut at = tr.tail_start;
        for h in &tr.route[tr.tail as usize..=last as usize] {
            self.dart_pieces(h.dart, |p, d| {
                let end = at + self.pieces[p as usize].len as i64;
                if end > tail && (ahead || at < m.head) {
                    if run.is_empty() {
                        base = at;
                    }
                    run.push((p, d));
                }
                at = end;
            });
        }
        (run, m.head - base)
    }

    fn is_covered(&self, piece: u32) -> bool {
        let sec = self.pieces[piece as usize].sec;
        self.sections[sec as usize].trains.iter().any(|&t| self.unroll(t, false).0.iter().any(|&(p, _)| p == piece))
    }

    fn connected(&self, a: (u32, u8), b: (u32, u8)) -> bool {
        let (p, q) = (&self.pieces[a.0 as usize], &self.pieces[b.0 as usize]);
        let (e, f) = (a.1 as usize ^ 1, b.1 as usize);
        p.alive && q.alive && p.joint[e] == q.joint[f] && p.side[e] != q.side[f]
    }

    /// Finds the pieces under a train of length `len` with its head at `head`.
    pub(crate) fn trace_back(&self, head: TrackPos, trail: &[PieceId], len: i64) -> Result<(Run, i64), RailError> {
        let p = self.piece_ref(head.piece)?;
        if head.dir > 1 || head.offset == 0 || head.offset > p.len {
            return Err(RailError::Invalid);
        }
        let mut run = vec![(head.piece.0, head.dir)];
        let mut have = head.offset as i64;
        let mut trail = trail.iter();
        while have < len {
            let (q, d) = run[run.len() - 1];
            let q = &self.pieces[q as usize];
            let behind = &self.joints[q.joint[d as usize] as usize].ends[q.side[d as usize] as usize ^ 1];
            let &(b, e) = match trail.next() {
                Some(want) => behind.iter().find(|x| x.0 == want.0),
                None => behind.first(),
            }
            .ok_or(RailError::NoRoom)?;
            run.push((b, e ^ 1));
            have += self.pieces[b as usize].len as i64;
        }
        run.reverse();
        Ok((run, have))
    }

    /// Puts a train on the track over `run`; pieces past the head become its
    /// route. Returns the number of pieces used: the rest are gone.
    pub(crate) fn lay(&mut self, t: u32, run: &[(u32, u8)], head: i64) -> usize {
        let mut route = core::mem::take(&mut self.trains[t as usize].route);
        route.clear();
        let mut used = 0;
        let mut end = 0i64;
        let mut base = 0i64;
        for (i, &(p, d)) in run.iter().enumerate() {
            if !self.pieces[p as usize].alive || (i > 0 && !self.connected(run[i - 1], (p, d))) {
                break;
            }
            let dart = self.dart_of(p, d);
            let off = self.offset_in_dart(p, dart) as i64;
            let len = self.nodes[dart as usize].len as i64;
            if i == 0 {
                base = off;
            }
            // Same section again only if this piece follows on inside it.
            if i == 0 || route[route.len() - 1] != self.hop(dart) || off == 0 {
                route.push(self.hop(dart));
                end += len;
            }
            used = i + 1;
        }
        debug_assert!(end >= base + head);
        let tr = &mut self.trains[t as usize];
        tr.route = route;
        tr.tail = 0;
        tr.tail_start = 0;
        self.motion[t as usize].head = base + head;
        self.find_front(t);
        self.board(t);
        used
    }

    /// Recomputes `front` and the crossing marks from the head position.
    pub(crate) fn find_front(&mut self, t: u32) {
        let (tr, m) = (&mut self.trains[t as usize], &mut self.motion[t as usize]);
        let mut i = tr.tail;
        let mut end = tr.tail_start + self.nodes[tr.route[i as usize].dart as usize].len as i64;
        m.leave = end + tr.len;
        while end < m.head {
            i += 1;
            end += self.nodes[tr.route[i as usize].dart as usize].len as i64;
        }
        tr.front = i;
        m.enter = end;
        self.reset_auth(t);
    }

    /// Occupies the sections under a train.
    pub(crate) fn board(&mut self, t: u32) {
        for i in self.trains[t as usize].tail..=self.trains[t as usize].front {
            let sec = self.trains[t as usize].route[i as usize].dart >> 1;
            self.occupy(t, sec);
        }
    }

    pub(crate) fn lift_body(&mut self, t: u32) {
        for i in self.trains[t as usize].tail..=self.trains[t as usize].front {
            let sec = self.trains[t as usize].route[i as usize].dart >> 1;
            self.vacate(t, sec);
        }
    }

    fn lift_trains(&mut self, blocks: &[u32]) -> Vec<Lifted> {
        let mut trains = Vec::new();
        for &b in blocks {
            let b = &self.blocks[b as usize];
            for &s in &b.secs {
                trains.extend(&self.sections[s as usize].trains);
            }
            trains.extend(&b.waiters);
            if b.claimed_by != NIL {
                trains.push(b.claimed_by);
            }
        }
        sort_dedup(&mut trains);
        let mut out = Vec::new();
        for &train in &trains {
            let (run, head) = self.unroll(train, true);
            let tr = &self.trains[train as usize];
            out.push(Lifted { train, run, head, rest: tr.route[tr.auth as usize + 1..].to_vec() });
        }
        for &t in &trains {
            self.lift_claims(t);
            self.lift_body(t);
            let b = core::mem::replace(&mut self.trains[t as usize].wait_block, NIL);
            if b != NIL {
                self.blocks[b as usize].waiters.retain(|&x| x != t);
                self.disarm(t);
                self.activate(t);
            }
        }
        for &b in blocks {
            debug_assert_eq!(self.blocks[b as usize].occ, 0);
            debug_assert_eq!(self.blocks[b as usize].claims, 0);
        }
        self.freed.retain(|b| blocks.binary_search(b).is_err());
        for &b in blocks {
            self.blocks[b as usize].freed = false;
        }
        out
    }

    fn replace_trains(&mut self, lifted: Vec<Lifted>) {
        for l in &lifted {
            let t = l.train;
            let used = self.lay(t, &l.run, l.head);
            self.check_past(t);
            let tr = &mut self.trains[t as usize];
            // The route after the authority still fits if it starts where the
            // relaid part ends.
            let mut whole = used == l.run.len();
            if let Some(next) = l.rest.first() {
                let last = tr.route[tr.route.len() - 1].dart;
                whole &= self.sections[(next.dart >> 1) as usize].gen == next.gen && {
                    let (p, _) = l.run[l.run.len() - 1];
                    self.offset_in_dart(p, last) + self.pieces[p as usize].len == self.nodes[last as usize].len
                };
                if whole {
                    self.trains[t as usize].route.extend(&l.rest);
                }
            } else if tr.complete {
                // The last section may now reach past the goal, or end before
                // it.
                let at = tr.goal.map_or(TrackPos::default(), |g| g.at);
                whole &= at.piece.is_some() && self.pieces[at.piece.idx()].alive;
                if whole {
                    let hop = self.hop(self.dart_of(at.piece.0, at.dir));
                    let tr = &mut self.trains[t as usize];
                    match tr.route.iter().rposition(|h| *h == hop) {
                        Some(i) if i >= tr.front as usize => tr.route.truncate(i + 1),
                        _ => whole = false,
                    }
                }
            }
            self.reset_auth(t);
            if !whole && self.trains[t as usize].complete {
                self.reroute(t);
            }
        }
        for l in &lifted {
            self.reclaim(l.train);
        }
    }
}

impl Joint {
    fn is_used(&self) -> bool {
        self.ends.iter().any(|e| !e.is_empty())
    }
}

impl Block {
    pub(crate) fn new() -> Block {
        Block {
            alive: false,
            secs: Vec::new(),
            entry: Vec::new(),
            occ: 0,
            tenant: NIL,
            claimed_by: NIL,
            claims: 0,
            waiters: Vec::new(),
            dirty: false,
            freed: false,
        }
    }
}

pub(crate) fn sort_dedup(v: &mut Vec<u32>) {
    v.sort_unstable();
    v.dedup();
}
