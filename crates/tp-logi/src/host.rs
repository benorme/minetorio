//! What a host needs to wire the crate up: lookups that keep it from storing
//! things twice, and robots placed in the middle of a task.

use crate::*;

/// The task of a robot that is placed in mid-air.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Errand {
    /// On its way to pick up at `from`, then to bring it to `to`.
    Fetch { from: PointId, to: PointId },
    /// Carrying its load to `to`.
    Bring { to: PointId },
    /// On its way to pick up what `job` needs.
    FetchFor { from: PointId, job: JobId },
    /// Carrying what `job` needs, or on its way to a job that needs nothing.
    Serve { job: JobId },
}

impl Logi {
    /// The clock and value a charge ends at, if `token` belongs to one that is
    /// under way. A caller whose timer came early waits for that instead.
    #[inline]
    pub fn charge_end(&self, token: u32) -> Option<(u32, u64)> {
        if token & CLOCK_BIT == 0 {
            return None;
        }
        let r = self.robots.get((token & !CLOCK_BIT) as usize)?;
        (r.state == State::Charging as u8).then(|| (self.ports[r.port as usize].clock, r.end))
    }

    /// What a point is known to hold of `key`; `None` if the item is neither
    /// held, requested nor under way there.
    #[inline]
    pub fn known(&self, p: PointId, key: Key) -> Option<u32> {
        self.find_slot(p.0, key).map(|s| self.slots[s as usize].have)
    }
    /// Items a point is known to hold, in no particular order.
    pub fn held(&self, p: PointId) -> impl Iterator<Item = (Key, u32)> + '_ {
        self.slots_of(p.0).map(|s| &self.slots[s as usize]).filter(|s| s.have > 0).map(|s| (s.key, s.have))
    }
    #[inline]
    pub fn free_stacks(&self, p: PointId) -> u32 {
        self.points[p.idx()].free
    }

    /// The empty stacks changed, and no item count with them.
    pub fn set_free_stacks(&mut self, p: PointId, free: u32) {
        self.points[p.idx()].free = free;
        self.touch_point(p.0);
    }
    pub fn point_mode(&self, p: PointId) -> Mode {
        self.mode(p.0)
    }

    /// Docked robots of a port, longest docked first.
    pub fn docked_robots(&self, p: PortId, kind: RobotKind) -> impl Iterator<Item = RobotId> + '_ {
        let some = |r: u32| (r != NIL).then_some(r);
        std::iter::successors(some(self.ports[p.idx()].first[kind as usize]), move |&r| some(self.robots[r as usize].next))
            .map(RobotId)
    }
    /// Robots a port could still take in.
    pub fn room_to_dock_at(&self, p: PortId) -> u32 {
        self.dock_room(p.0)
    }
    /// Robots charging at a port, and waiting there for a pad.
    pub fn pad_use(&self, p: PortId) -> (u32, u32) {
        let port = &self.ports[p.idx()];
        let some = |r: u32| (r != NIL).then_some(r);
        let queue = std::iter::successors(some(port.first[2]), |&r| some(self.robots[r as usize].next));
        let on = port.pads.iter().filter(|&&r| r != NIL && self.state(r) == State::Charging).count();
        (on as u32, queue.count() as u32)
    }
    /// Every robot, by id.
    pub fn robots(&self) -> impl Iterator<Item = RobotView> + '_ {
        (0..self.robots.len() as u32).filter_map(|r| self.robot(RobotId(r)))
    }
    /// The smallest load that a robot of this kind and force can carry.
    pub fn payload(&self, force: ForceId, kind: RobotKind) -> Option<u32> {
        let same = |s: &RobotSpec| s.kind == kind as u8;
        match self.flights.get(force.idx()) {
            Some(f) => f.iter().zip(&self.robot_specs).filter(|(_, s)| same(s)).map(|(f, _)| f.payload).min(),
            None => self.robot_specs.iter().filter(|s| same(s)).map(|s| s.payload).min(),
        }
    }
    pub fn net_place(&self, n: NetId) -> (SurfaceId, ForceId, u32) {
        let v = &self.nets[n.idx()];
        (SurfaceId(v.surface), ForceId(v.force), v.ports)
    }

    /// Adds a robot in the middle of a task, for imports. `load` is what it
    /// carries, or what it is to pick up. Contents, requests and jobs must have
    /// been reported before. `None`, and no robot, if the task is impossible
    /// now: use [`Logi::add_flying_robot`] then.
    #[allow(clippy::too_many_arguments)]
    pub fn add_busy_robot(
        &mut self,
        surface: SurfaceId,
        force: ForceId,
        pos: Pos,
        spec: RobotSpecId,
        tag: u32,
        energy: u64,
        load: Option<(Key, u32)>,
        errand: Errand,
    ) -> Option<RobotId> {
        let (key, n) = load.unwrap_or((Key::NONE, 0));
        let (from, to, job) = match errand {
            Errand::Fetch { from, to } => (Some(from), Some(to), None),
            Errand::Bring { to } => (None, Some(to), None),
            Errand::FetchFor { from, job } => (Some(from), None, Some(job)),
            Errand::Serve { job } => (None, None, Some(job)),
        };
        let kind = self.robot_specs[spec.idx()].kind;
        if (kind == RobotKind::Construction as u8) != job.is_some() || (job.is_none() && n == 0) {
            return None;
        }
        // Everything is checked before anything is reserved.
        let near = |p: PointId| {
            let p = &self.points[p.idx()];
            (p.alive && p.surface == surface.0 && p.force == force.0 && p.net != NIL).then_some(p.net)
        };
        let mut nets = [NIL; 8];
        let mut nets = match (to, job) {
            (Some(p), _) => vec![near(p)?],
            (_, Some(j)) => {
                let j = self.jobs.get(j.idx()).filter(|j| j.alive && j.key == key)?;
                // A job without items counts visits.
                if j.done + j.inc + n.max(1) > j.need {
                    return None;
                }
                let found = self.construction_nets(j, &mut nets);
                nets[..found].to_vec()
            }
            _ => return None,
        };
        let mut src = NIL;
        if let Some(p) = from {
            let net = near(p)?;
            nets.retain(|&m| m == net);
            src = self.find_slot(p.0, key)?;
            // More may be booked than lies there, see `assign_slot`.
            if self.mode(p.0) == Mode::Requester || n == 0 {
                return None;
            }
        }
        let net = *nets.first()?;
        if to.is_some_and(|p| self.room(p.0, key) < n) {
            return None;
        }

        let r = self.new_robot(surface, force, pos, spec, tag, energy, net);
        self.comes_out(r);
        let mut t = Task { kind: 2, src, dst: NIL, job: NIL, n: n.max(1) };
        if src != NIL {
            self.edit(src, false, |v| v.out += n);
        } else {
            self.robots[r as usize].key = key;
            self.robots[r as usize].n = n;
        }
        if let Some(p) = to {
            t.kind = 1;
            t.dst = self.need_slot(p.0, key);
            self.edit(t.dst, false, |v| v.inc += n);
        }
        if let Some(j) = job {
            t.job = j.0;
            self.jobs[j.idx()].inc += t.n;
            self.refresh_job(j.0);
        }
        self.tasks[r as usize][0] = t;
        self.robots[r as usize].phase = if src != NIL { Phase::Fetch } else { Phase::Carry } as u8;
        self.think(r);
        Some(RobotId(r))
    }
}
