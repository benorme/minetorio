//! The shape of track: where each kind of piece ends, and where a point along
//! it lies. The rail crate knows only joints and lengths; this file is the one
//! place that knows geometry.

use crate::inserter::{polar, turned};
use tp_base::*;
use tp_rail::End;

/// Values of `EntityData::Track::kind`.
pub mod track {
    pub const STRAIGHT: u8 = 0;
    /// The short straight at a slope of one in two.
    pub const HALF_DIAGONAL: u8 = 1;
    /// From an axis to a slope of one in two.
    pub const CURVE_A: u8 = 2;
    /// From a slope of one in two to a diagonal.
    pub const CURVE_B: u8 = 3;
    /// Between the ground and the elevated layer.
    pub const RAMP: u8 = 4;
    /// Has no entry in the table: its ends must be given when it is placed.
    pub const OTHER: u8 = 5;
}

state_struct! {
    /// One end of a piece of track.
    #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
    pub struct RailEnd {
        /// In the world, or relative to the piece's centre in the table.
        pub pos: Pos,
        /// Out of the piece, in sixteenths of a turn.
        pub dir: Dir,
        /// 0 on the ground, 1 elevated.
        pub layer: u8,
    }
}

/// Both ends and the arc length, 256 per tile.
pub type Shape = ([RailEnd; 2], u32);

const fn end(x: i32, y: i32, dir: u8, layer: u8) -> RailEnd {
    RailEnd { pos: Pos { x, y }, dir: Dir(dir), layer }
}

/// `(kind, direction, front end, back end, length)`; other directions follow by
/// quarter turns.
///
/// Measured: every one of the 28,000 pieces of a real layout has these ends and
/// this length (`tests/rail_bundle.rs`). VERIFY: straights at directions 8 to
/// 14 and elevated half diagonals did not occur there; they follow by symmetry.
const SHAPES: [(u8, u8, RailEnd, RailEnd, u32); 9] = [
    (track::STRAIGHT, 0, end(0, -256, 0, 0), end(0, 256, 8, 0), 512),
    (track::STRAIGHT, 2, end(-256, 256, 10, 0), end(256, -256, 2, 0), 725),
    (track::HALF_DIAGONAL, 0, end(256, 512, 7, 0), end(-256, -512, 15, 0), 1145),
    (track::HALF_DIAGONAL, 2, end(-256, 512, 9, 0), end(256, -512, 1, 0), 1145),
    (track::CURVE_A, 0, end(0, 512, 8, 0), end(-256, -768, 15, 0), 1314),
    (track::CURVE_A, 2, end(0, 512, 8, 0), end(256, -768, 1, 0), 1314),
    (track::CURVE_B, 0, end(256, 512, 7, 0), end(-512, -512, 14, 0), 1300),
    (track::CURVE_B, 2, end(-256, 512, 9, 0), end(512, -512, 2, 0), 1300),
    (track::RAMP, 0, end(0, 2048, 8, 0), end(0, -2048, 0, 1), 4292),
];

impl RailEnd {
    fn turned(self, quarter: Dir) -> RailEnd {
        RailEnd { pos: turned(self.pos, quarter), dir: Dir((self.dir.0 + quarter.0) & 15), ..self }
    }
    pub(crate) fn moved(self, by: Pos) -> RailEnd {
        RailEnd { pos: Pos::new(self.pos.x + by.x, self.pos.y + by.y), ..self }
    }
    /// The joint for the rail crate. Ends meet if they are at one place and
    /// height and on one line; their side is the way they point along it.
    /// `None` off the half-tile grid.
    pub(crate) fn joint(self) -> Option<End> {
        let half = FX / 2;
        if self.pos.x % half != 0 || self.pos.y % half != 0 || self.dir.0 > 15 {
            return None;
        }
        let part = |v: i32| (v / half) as u32 as u64 & 0xFF_FFFF;
        let key = part(self.pos.x) << 40 | part(self.pos.y) << 16 | (self.layer as u64) << 8 | (self.dir.0 & 7) as u64;
        Some(End { joint: key, side: self.dir.0 >> 3, pos: self.pos })
    }
}

/// Ends relative to the centre, front first, and length of a kind of piece.
/// `None` if there is no such piece in that direction.
pub fn shape(kind: u8, elevated: bool, dir: Dir) -> Option<Shape> {
    if dir.0 > 15 {
        return None;
    }
    let row = SHAPES.iter().find(|s| s.0 == kind && s.1 == dir.0 & 3)?;
    let up = |e: RailEnd| RailEnd { layer: e.layer | elevated as u8, ..e }.turned(Dir(dir.0 & 12));
    Some(([up(row.2), up(row.3)], row.4))
}

/// Joints a signal of this direction can belong to, relative to its centre, in
/// order of preference, and the way trains it is for are going. Measured on all
/// 1,183 connected signals. VERIFY: one place only was seen for directions 1, 5,
/// 9 and 13.
pub(crate) fn signal_joints(dir: Dir) -> ([Option<Pos>; 2], Dir) {
    let at = |x, y| Some(turned(Pos::new(x, y), Dir(dir.0 & 12)));
    let spots = match dir.0 & 3 {
        0 => [at(384, -128), at(384, 128)],
        1 => [at(128, 384), None],
        2 => [at(128, 384), at(384, 128)],
        _ => [at(384, 128), at(-128, 384)],
    };
    (spots, Dir((dir.0 + 8) & 15))
}

/// The end of its rail at which a stop of this direction holds trains, relative
/// to the stop's centre.
pub(crate) fn stop_joint(dir: Dir) -> Pos {
    turned(Pos::new(-2 * FX, -FX), Dir(dir.0 & 12))
}

/// Unit vector of a direction in sixteenths. Odd ones are not even steps:
/// straight track runs at 1:2 there, and curves meet at 5:12.
fn unit(d: Dir, curve: bool) -> (f64, f64) {
    let (x, y) = match (d.0 & 3, curve) {
        (0, _) => (0.0, -1.0),
        (1, false) => (1.0, -2.0),
        (1, true) => (5.0, -12.0),
        (2, _) => (1.0, -1.0),
        (_, false) => (2.0, -1.0),
        (_, true) => (12.0, -5.0),
    };
    let len = f64::sqrt(x * x + y * y);
    let (x, y) = (x / len, y / len);
    match d.0 >> 2 & 3 {
        0 => (x, y),
        1 => (-y, x),
        2 => (-x, -y),
        _ => (y, -x),
    }
}

/// A point on the track.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Spot {
    pub pos: Pos,
    /// Towards the second end, 65536 per turn, north zero.
    pub heading: u16,
    /// 0 on the ground, 256 elevated.
    pub height: u16,
}

pub(crate) fn nearest(v: f64) -> i32 {
    f2i(if v < 0.0 { v - 0.5 } else { v + 0.5 }) as i32
}

/// The point `offset` units from the first end. A cubic that leaves both ends
/// in their directions; basic arithmetic only, so all peers agree.
pub fn point_on(ends: &[RailEnd; 2], len: u32, offset: u32) -> Spot {
    let l = len.max(1) as f64;
    let t = offset.min(len) as f64 / l;
    let curve = (ends[0].dir.0 ^ ends[1].dir.0) != 8;
    let ((ax, ay), (bx, by)) = (unit(ends[0].dir, curve), unit(ends[1].dir, curve));
    let (p, q) = (ends[0].pos, ends[1].pos);
    let (dx, dy) = ((q.x - p.x) as f64, (q.y - p.y) as f64);
    // Tangents: into the piece at the first end, out of it at the second.
    let along = |d: f64, a: f64, b: f64| {
        let (m, n) = (-a * l, b * l);
        let (c, k) = (3.0 * d - 2.0 * m - n, m + n - 2.0 * d);
        (t * (m + t * (c + t * k)), m + t * (2.0 * c + 3.0 * t * k))
    };
    let ((x, vx), (y, vy)) = (along(dx, ax, bx), along(dy, ay, by));
    let rise = (ends[1].layer as f64 - ends[0].layer as f64) * 256.0;
    // Smooth at both ends of a ramp.
    let height = ends[0].layer as f64 * 256.0 + rise * t * t * (3.0 - 2.0 * t);
    Spot {
        pos: Pos::new(p.x + nearest(x), p.y + nearest(y)),
        heading: polar(Pos::new(nearest(vx * 64.0), nearest(vy * 64.0))).0,
        height: nearest(height) as u16,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_shape_is_as_long_as_it_says_and_meets_its_ends() {
        for kind in track::STRAIGHT..=track::RAMP {
            for dir in 0..16 {
                let Some((ends, len)) = shape(kind, false, Dir(dir)) else { continue };
                assert!(ends.iter().all(|e| e.joint().is_some()));
                let at = |o| point_on(&ends, len, o);
                assert_eq!((at(0).pos, at(len).pos), (ends[0].pos, ends[1].pos), "{kind} {dir}");
                let mut run = 0.0;
                for i in 0..64 {
                    let (a, b) = (at(len * i / 64).pos, at(len * (i + 1) / 64).pos);
                    run += (((a.x - b.x) as f64).powi(2) + ((a.y - b.y) as f64).powi(2)).sqrt();
                }
                // A ramp is longer than its plan.
                let want = if kind == track::RAMP { 4096.0 } else { len as f64 };
                assert!((run - want).abs() < want * 0.01, "{kind} {dir}: {run} for {want}");
                // Pointing out of the second end, at most 1/50 turn off.
                let (x, y) = unit(ends[1].dir, ends[0].dir.0 ^ ends[1].dir.0 != 8);
                let out = polar(Pos::new(nearest(x * 4096.0), nearest(y * 4096.0))).0;
                assert!((at(len).heading.wrapping_sub(out) as i16).abs() < 40, "{kind} {dir}");
            }
        }
        assert_eq!(shape(track::STRAIGHT, false, Dir(1)), None);
        assert_eq!(shape(track::RAMP, false, Dir(2)), None);
    }

    #[test]
    fn joints_tell_place_line_and_height_apart() {
        let e = end(-256, 512, 3, 0);
        let j = e.joint().unwrap();
        let back = RailEnd { dir: Dir(11), ..e }.joint().unwrap();
        assert_eq!((j.joint, j.side, back.side), (back.joint, 0, 1));
        for o in [end(-256, 512, 4, 0), end(-256, 512, 3, 1), end(256, 512, 3, 0), end(-256, -512, 3, 0)] {
            assert_ne!(o.joint().unwrap().joint, j.joint);
        }
        assert_eq!(end(5, 0, 0, 0).joint(), None);
    }
}
