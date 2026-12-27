//! Layout helpers shared by the tests. All layouts and numbers are invented.
#![allow(dead_code)]

use tp_base::{Hasher64, Pos, Reader, Rng, Snapshot, StateHash, Writer, FX};
use tp_rail::*;

pub const TILE: u32 = FX as u32;

pub fn engine(faces_front: bool) -> Carriage {
    Carriage {
        joint_distance: 4 * TILE,
        connection_distance: 2 * TILE,
        overhang: TILE,
        weight: 1500,
        friction_q16: Q16 / 3,
        braking_q16: 9 * Q16,
        air_q16: Q16 / 100,
        max_speed: SPEED_ONE,
        loco: Some(Loco { traction_q16: 8 * Q16, faces_front, fuel: Fuel::PLAIN }),
    }
}

pub fn wagon() -> Carriage {
    Carriage { weight: 900, braking_q16: 4 * Q16, max_speed: 0, loco: None, ..engine(true) }
}

/// An engine and `n` wagons, with another engine facing back if `both`.
pub fn consist(n: usize, both: bool) -> Vec<Carriage> {
    let mut v = vec![engine(true)];
    v.extend((0..n).map(|_| wagon()));
    if both {
        v.push(engine(false));
    }
    v
}

pub fn name(n: u32) -> NameId {
    NameId(n)
}

pub fn hash(r: &Rail) -> u64 {
    let mut h = Hasher64::default();
    r.state_hash(&mut h);
    h.finish()
}

pub fn reload(r: &Rail) -> Rail {
    let mut w = Writer::default();
    r.save(&mut w);
    let mut rd = Reader::new(&w.buf);
    let back = Rail::load(&mut rd).expect("snapshot loads");
    assert!(rd.is_done());
    back
}

/// A layout drawn as joints at tile positions. Track runs from side 1 of one
/// joint to side 0 of the next, so "forward" is the direction it is drawn in.
pub struct Yard {
    pub rail: Rail,
    pub at: Vec<Pos>,
}

impl Yard {
    pub fn new() -> Yard {
        Yard { rail: Rail::new(Tuning { signal_repath_ticks: 300, ..Tuning::default() }), at: Vec::new() }
    }

    pub fn joint(&mut self, x: i32, y: i32) -> usize {
        self.at.push(Pos::from_tile(x, y));
        self.at.len() - 1
    }

    fn end(&self, j: usize, side: u8) -> End {
        End { joint: j as u64 * 7 + 3, side, pos: self.at[j] }
    }

    pub fn chord(&self, a: usize, b: usize) -> u32 {
        let (p, q) = (self.at[a], self.at[b]);
        let (dx, dy) = ((p.x - q.x) as i64, (p.y - q.y) as i64);
        let d2 = (dx * dx + dy * dy) as u64;
        let d = d2.isqrt();
        (d + (d * d < d2) as u64).max(1) as u32
    }

    pub fn piece(&mut self, a: (usize, u8), b: (usize, u8), extra: u32) -> PieceId {
        let len = self.chord(a.0, b.0) + extra;
        let ends = [self.end(a.0, a.1), self.end(b.0, b.1)];
        self.rail.add_piece(len, ends).unwrap()
    }

    pub fn track(&mut self, a: usize, b: usize) -> PieceId {
        self.piece((a, 1), (b, 0), 0)
    }

    /// Straight pieces through all the joints.
    pub fn line(&mut self, joints: &[usize]) -> Vec<PieceId> {
        joints.windows(2).map(|w| self.track(w[0], w[1])).collect()
    }

    pub fn stop(&mut self, piece: PieceId, dir: u8, n: u32, limit: u32) -> StopId {
        let len = self.rail_len(piece);
        let at = TrackPos { piece, dir, offset: len };
        self.rail.add_stop(StopSpec { at, name: name(n), limit, priority: 50, enabled: true }).unwrap()
    }

    fn rail_len(&self, piece: PieceId) -> u32 {
        self.rail.piece_length(piece)
    }
}

pub fn timed(names: &[u32], ticks: u32) -> Schedule {
    let records = names.iter().map(|&n| Record::stop(name(n), &[Wait::and(Cond::Time(ticks))])).collect();
    Schedule { records, interrupts: Vec::new() }
}

pub fn pick<T: Copy>(rng: &mut Rng, v: &[T]) -> T {
    v[rng.below(v.len() as u32) as usize]
}
