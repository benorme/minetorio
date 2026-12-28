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

/// Whether the middle of a piece lies on tiles of odd number, across and down: all track keeps to one grid of two tiles, so that
/// what is begun in two places can meet, and no piece lies half in another. `None` if there is no such piece.
///
/// Measured on the 28,000 pieces of a real layout, elevated ones too: none lies elsewhere.
pub fn grid(kind: u8, dir: Dir) -> Option<[bool; 2]> {
    shape(kind, false, dir)?;
    Some(match kind {
        track::STRAIGHT => [dir.is_cardinal(); 2],
        track::CURVE_A | track::RAMP => [dir.0 & 4 == 0, dir.0 & 4 != 0],
        _ => [true; 2],
    })
}

/// Whether something lies on that grid.
pub fn on_grid(pos: Pos, odd: [bool; 2]) -> bool {
    let fits = |v: i32, odd: bool| v.rem_euclid(2 * FX) == if odd { FX } else { 0 };
    fits(pos.x, odd[0]) && fits(pos.y, odd[1])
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

/// How much higher elevated track lies, in tiles: what is shown, no more.
pub const RAISED: i32 = 3;
/// Steps of the tables below, even in distance.
const STEPS: usize = 40;
type Line = [(i32, i32, i32); STEPS + 1];

/// The approved line of track, from `art/field/track.json` (a test compares
/// them), in sixteenths of a unit from the first end: x, y and heading of a curve
/// that comes in northwards and bends west; height, y and 0 of a ramp that climbs north.
#[rustfmt::skip]
const CURVE_A_LINE: Line = [
    (0, 0, 0), (0, -527, -20), (-2, -1055, -56), (-6, -1582, -105), (-13, -2110, -164), (-23, -2637, -233),
    (-37, -3164, -310), (-55, -3692, -394), (-77, -4218, -485), (-104, -4745, -582), (-136, -5272, -683),
    (-173, -5798, -790), (-216, -6324, -901), (-264, -6849, -1015), (-318, -7373, -1134), (-378, -7897, -1256),
    (-445, -8421, -1380), (-518, -8943, -1508), (-597, -9465, -1638), (-683, -9985, -1771),
    (-775, -10504, -1906), (-874, -11022, -2043), (-980, -11539, -2182), (-1093, -12054, -2323),
    (-1213, -12568, -2465), (-1340, -13080, -2608), (-1475, -13590, -2753), (-1616, -14098, -2899),
    (-1764, -14604, -3046), (-1919, -15108, -3194), (-2082, -15610, -3343), (-2252, -16109, -3492),
    (-2429, -16606, -3641), (-2613, -17101, -3791), (-2804, -17592, -3940), (-3002, -18081, -4090),
    (-3207, -18567, -4240), (-3419, -19050, -4390), (-3638, -19530, -4539), (-3863, -20007, -4688),
    (-4096, -20480, -4836),
];
#[rustfmt::skip]
const CURVE_B_LINE: Line = [
    (0, 0, -4836), (-232, -459, -4933), (-469, -916, -5031), (-710, -1371, -5129), (-955, -1823, -5228),
    (-1204, -2273, -5326), (-1457, -2721, -5425), (-1715, -3166, -5524), (-1977, -3609, -5622),
    (-2243, -4049, -5721), (-2514, -4487, -5820), (-2788, -4922, -5919), (-3067, -5354, -6017),
    (-3349, -5784, -6115), (-3636, -6211, -6213), (-3927, -6636, -6311), (-4221, -7058, -6408),
    (-4520, -7477, -6504), (-4822, -7893, -6600), (-5128, -8306, -6695), (-5438, -8717, -6790),
    (-5752, -9125, -6883), (-6069, -9530, -6976), (-6390, -9932, -7067), (-6714, -10332, -7157),
    (-7042, -10728, -7245), (-7373, -11122, -7332), (-7707, -11513, -7417), (-8044, -11902, -7500),
    (-8384, -12288, -7580), (-8728, -12671, -7658), (-9074, -13052, -7733), (-9423, -13430, -7805),
    (-9774, -13806, -7873), (-10127, -14179, -7937), (-10483, -14551, -7996), (-10841, -14921, -8050),
    (-11201, -15288, -8098), (-11562, -15655, -8138), (-11925, -16020, -8170), (-12288, -16384, -8192),
];
#[rustfmt::skip]
const RAMP_LINE: Line = [
    (0, 0, 0), (7, -1672, 0), (28, -3343, 0), (64, -5011, 0), (113, -6677, 0), (177, -8338, 0), (254, -9994, 0),
    (345, -11644, 0), (449, -13286, 0), (566, -14921, 0), (696, -16547, 0), (831, -18169, 0), (967, -19791, 0),
    (1102, -21413, 0), (1237, -23035, 0), (1372, -24657, 0), (1507, -26279, 0), (1642, -27902, 0),
    (1778, -29524, 0), (1913, -31146, 0), (2048, -32768, 0), (2183, -34390, 0), (2318, -36012, 0),
    (2454, -37634, 0), (2589, -39257, 0), (2724, -40879, 0), (2859, -42501, 0), (2994, -44123, 0),
    (3129, -45745, 0), (3265, -47367, 0), (3400, -48989, 0), (3530, -50615, 0), (3647, -52250, 0),
    (3751, -53892, 0), (3842, -55542, 0), (3919, -57198, 0), (3983, -58859, 0), (4032, -60525, 0),
    (4068, -62193, 0), (4089, -63864, 0), (4096, -65536, 0),
];

/// Headings of the first four of the sixteen directions: odd ones run at 1:2.
const HEADINGS: [u16; 4] = [0, 4836, 8192, 11548];

/// Where a point `offset` units from the first end is *shown*: on the line the
/// track is drawn along, by share of the distance. Straight track is the same
/// line as [`point_on`]; curves differ by up to 18 units beside it. Nothing of
/// the state may come from here: which tiles a wagon or a curve covers, what
/// couples and what crosses all follow `point_on`.
pub fn shown_on(ends: &[RailEnd; 2], len: u32, offset: u32) -> Spot {
    let [a, b] = ends;
    let (len, offset) = (len.max(1) as i64, offset.min(len) as i64);
    // Rounded with halves away from zero, so that turned and mirrored track is exactly that.
    let mix = |p: i32, q: i32, part: i64, unit: i64| {
        let (v, one) = (p as i64 * len + (q - p) as i64 * part, unit * len);
        ((v.abs() + one / 2) / one * v.signum()) as i32
    };
    // How far it bends, in sixteenths clockwise.
    let bend = (b.dir.0.wrapping_sub(a.dir.0) + 8) & 15;
    let (table, base) = match (bend, a.dir.0 & 1) {
        (0, _) if a.layer != b.layer => (&RAMP_LINE, 8),
        (1 | 15, 0) => (&CURVE_A_LINE, 8),
        (15, _) => (&CURVE_B_LINE, 7),
        (1, _) => (&CURVE_B_LINE, 9),
        _ => {
            return Spot {
                pos: Pos::new(a.pos.x + mix(0, b.pos.x - a.pos.x, offset, 1), a.pos.y + mix(0, b.pos.y - a.pos.y, offset, 1)),
                heading: HEADINGS[b.dir.0 as usize & 3].wrapping_add((b.dir.0 as u16 >> 2) << 14),
                height: a.layer as u16 * 256,
            }
        }
    };
    let along = offset * STEPS as i64;
    let (k, part) = ((along / len) as usize, along % len);
    let (p, q) = (table[k], table[(k + 1).min(STEPS)]);
    let (x, y, turn) = (mix(p.0, q.0, part, 16), mix(p.1, q.1, part, 16), mix(p.2, q.2, part, 1));
    let level = a.layer as i32 * 256;
    let (x, height, turn) = match bend {
        0 => (0, x, turn),
        1 => (-x, level, -turn),
        _ => (x, level, turn),
    };
    let quarter = Dir(a.dir.0.wrapping_sub(base) & 12);
    let by = turned(Pos::new(x, y), quarter);
    Spot {
        pos: Pos::new(a.pos.x + by.x, a.pos.y + by.y),
        heading: (turn as u16).wrapping_add((quarter.0 as u16) << 12),
        height: height as u16,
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

    /// Every number after `key` in `s`, up to the end of that line.
    fn numbers(s: &str, key: &str) -> Vec<f64> {
        let from = s.find(key).unwrap_or_else(|| panic!("no {key}")) + key.len();
        let line = s[from..].lines().next().unwrap();
        line.split(|c: char| !matches!(c, '0'..='9' | '.' | '-' | 'e')).filter_map(|w| w.parse().ok()).collect()
    }

    #[test]
    fn trains_are_shown_on_the_approved_line() {
        let export = include_str!("../../../art/field/track.json");
        let (mut rows, mut worst) = (0, 0.0f64);
        for row in export.split_once("\"pieces\":").unwrap().1.split("\"name\":").skip(1) {
            let kind = match row.split('"').nth(1).unwrap() {
                "straight" | "diagonal" => track::STRAIGHT,
                "half-diagonal" => track::HALF_DIAGONAL,
                "curve-a" => track::CURVE_A,
                "curve-b" => track::CURVE_B,
                "ramp" => track::RAMP,
                other => panic!("{other}"),
            };
            let dir = numbers(row, "\"direction\":")[0] as u8;
            // x, height, y, heading, grade; 32 to a tile.
            let line = numbers(row, "\"line\":");
            assert_eq!(line.len(), 5 * (STEPS + 1));
            rows += 1;
            for quarter in [0, 4, 8, 12] {
                let Some((ends, len)) = shape(kind, false, Dir(dir + quarter)) else { panic!("{kind} {dir}") };
                let turn = |x: f64, y: f64| [(x, y), (-y, x), (-x, -y), (y, -x)][quarter as usize / 4];
                let from = turn(line[0], line[2]);
                let flip = (from.0 * 8.0 - ends[0].pos.x as f64).abs() + (from.1 * 8.0 - ends[0].pos.y as f64).abs() > 1.0;
                assert!(!flip || kind == track::STRAIGHT, "{kind} {dir}: the export begins at the other end");
                for offset in 0..=len {
                    let at = offset as f64 / len as f64 * STEPS as f64;
                    let at = if flip { STEPS as f64 - at } else { at };
                    let k = (at as usize).min(STEPS - 1);
                    let v = |i: usize| line[5 * k + i] + (line[5 * k + 5 + i] - line[5 * k + i]) * (at - k as f64);
                    let ((x, y), up) = (turn(v(0), v(2)), v(1) * 8.0 / 3.0);
                    let Spot { pos, height, heading } = shown_on(&ends, len, offset);
                    let off = [x * 8.0 - pos.x as f64, y * 8.0 - pos.y as f64, up - height as f64];
                    worst = off.iter().fold(worst, |w, d| w.max(d.abs()));
                    assert!(worst < 1.2, "{kind} {dir}+{quarter} at {offset}: {off:?}");
                    // Headings in the export pass through 360.
                    let h = |i: usize| line[5 * (k + i) + 3];
                    let h = h(0) + ((h(1) - h(0) + 540.0) % 360.0 - 180.0) * (at - k as f64) + if flip { 180.0 } else { 0.0 };
                    let want = (h / 360.0 * 65536.0) as i64 as u16;
                    let far = want.wrapping_add((quarter as u16) << 12).wrapping_sub(heading) as i16;
                    assert!(far.abs() < 8, "{kind} {dir}+{quarter} at {offset}: heading {far} off");
                    // Never far from where the state has it, and it meets its ends.
                    let state = point_on(&ends, len, offset);
                    assert!((state.pos.x - pos.x).abs().max((state.pos.y - pos.y).abs()) <= 18);
                    assert!((state.height as i32 - height as i32).abs() <= 6);
                }
                let at = [0, len].map(|o| shown_on(&ends, len, o));
                assert_eq!(at.map(|a| (a.pos, a.height)), ends.map(|e| (e.pos, e.layer as u16 * 256)));
            }
        }
        assert_eq!(rows, SHAPES.len());
        assert_eq!((numbers(export, "\"raised\":")[0], numbers(export, "\"pixels_per_tile\":")[0]), (RAISED as f64 * 32.0, 32.0));
        println!("at most {worst:.2} units from the export");
    }

    #[test]
    fn a_carriage_is_shown_going_as_far_as_it_goes() {
        for kind in track::STRAIGHT..=track::RAMP {
            for dir in 0..16 {
                let Some((ends, len)) = shape(kind, false, Dir(dir)) else { continue };
                let plan = if kind == track::RAMP { 4096.0 / len as f64 } else { 1.0 };
                for i in 0..len / 64 {
                    let (a, b) = (shown_on(&ends, len, i * 64).pos, shown_on(&ends, len, i * 64 + 64).pos);
                    let went = (((a.x - b.x) as f64).powi(2) + ((a.y - b.y) as f64).powi(2)).sqrt();
                    assert!((went - 64.0 * plan).abs() < 3.0, "{kind} {dir} at {i}: {went}");
                }
            }
        }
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
