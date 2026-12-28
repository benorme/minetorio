//! Rail facts the game's API does not state directly; `exporter/railgeom.py`.
//!
//! The API gives each piece's two ends (position, direction, layer) and its
//! length, but not the line between them. That line is rebuilt here as the
//! arc-like cubic fixed by both ends and their directions, and used for two
//! things: where pieces cross, and how far along a piece a carriage's joints
//! are. Every sum is done in Python's order, or the last digit would differ.

use super::json::{Json, Object};
use std::cmp::Ordering;
use std::collections::{HashMap, HashSet};
use std::f64::consts::PI;

/// Rise and run of an odd direction: straight track runs at slope 1:2, and
/// curves pass through that joint a little steeper, at 5:12.
const STRAIGHT: (f64, f64) = (1.0, 2.0);
const CURVED: (f64, f64) = (5.0, 12.0);
const STEPS: usize = 32;
/// Edge of the squares in which pieces are looked for that may cross.
const CELL: f64 = 2048.0;

/// Unit vector of one of the 16 directions.
fn heading((a, b): (f64, f64), dir: usize) -> (f64, f64) {
    let table = [
        (0.0, -1.0), (a, -b), (1.0, -1.0), (b, -a), (1.0, 0.0), (b, a), (1.0, 1.0), (a, b),
        (0.0, 1.0), (-a, b), (-1.0, 1.0), (-b, a), (-1.0, 0.0), (-b, -a), (-1.0, -1.0), (-a, -b),
    ];
    let (x, y) = table[dir];
    (x / hypot(x, y), y / hypot(x, y))
}

/// `math.hypot` of Python 3.10 and later for two numbers. It is closer than the
/// system's own, and the difference shows where a rounded sum is on the edge.
pub fn hypot(x: f64, y: f64) -> f64 {
    let max = x.abs().max(y.abs());
    if max == 0.0 || !max.is_finite() {
        return max;
    }
    // The power of two above `max`: 2^-1000 and 2^1000 are far beyond any map.
    let power = ((max.to_bits() >> 52) as i32) - 1022;
    if !(-1000..=1000).contains(&power) {
        return x.hypot(y);
    }
    let scale = 2f64.powi(-power);
    // Each number in two halves, so that the products are exact.
    let halves = |x: f64| {
        let t = x * 134217729.0;
        let hi = t - (t - x);
        (hi, x - hi)
    };
    let (mut sum, mut frac1, mut frac2, mut frac3) = (1.0f64, 0.0, 0.0, 0.0);
    let mut add = |x: f64, frac: &mut f64| {
        let old = sum;
        sum += x;
        *frac += (old - sum) + x;
        sum
    };
    for v in [x.abs(), y.abs()] {
        let (hi, lo) = halves(v * scale);
        add(hi * hi, &mut frac1);
        add(2.0 * hi * lo, &mut frac2);
        frac3 += lo * lo;
    }
    let h = (add(0.0, &mut 0.0) - 1.0 + (frac1 + frac2 + frac3)).sqrt();
    let (hi, lo) = halves(h);
    add(-hi * hi, &mut frac1);
    add(-2.0 * hi * lo, &mut frac2);
    let sum = add(-lo * lo, &mut frac3);
    let rest = sum - 1.0 + (frac1 + frac2 + frac3);
    (h + rest / (2.0 * h)) / scale
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
struct Layer(i64);

#[derive(Clone, Copy, Debug)]
struct End {
    x: f64,
    y: f64,
    layer: Layer,
}

/// A piece of track.
#[derive(Clone, Debug)]
pub struct Piece {
    pub id: i64,
    ends: [End; 2],
    /// `(x, y, distance from the front end)`, distances scaled to the piece's length.
    line: Vec<(f64, f64, f64)>,
}

impl Piece {
    /// From an entity's record that has `rail_ends`.
    pub fn new(id: i64, kind: &str, record: &Object) -> Result<Piece, String> {
        let number = |v: Option<&Json>| v.and_then(Json::number).map(|n| n.float());
        let length = number(record.get("length")).ok_or("a rail without a length")?;
        let read = |end: &Json| -> Option<(End, usize)> {
            let [x, y, dir, layer] = end.list() else { return None };
            let whole = |v: &Json| v.number().and_then(|n| n.whole());
            let dir = usize::try_from(whole(dir)?).ok().filter(|d| *d < 16)?;
            Some((End { x: number(Some(x))?, y: number(Some(y))?, layer: Layer(whole(layer)?) }, dir))
        };
        let ends = match record.get("rail_ends").map(Json::list) {
            Some([front, back]) => read(front).zip(read(back)),
            _ => None,
        };
        let ((front, dir0), (back, dir1)) = ends.ok_or("rail_ends are not two of [x, y, direction, layer]")?;

        let slope = if kind.contains("curved") { CURVED } else { STRAIGHT };
        let (out0, out1) = (heading(slope, dir0), heading(slope, dir1));
        let (x0, y0, x1, y1) = (front.x, front.y, back.x, back.y);
        let chord = hypot(x1 - x0, y1 - y0);
        let turn = (-(out0.0 * out1.0 + out0.1 * out1.1)).clamp(-1.0, 1.0).acos();
        let mut points = Vec::with_capacity(STEPS + 1);
        if turn < 1e-9 {
            points.extend([(x0, y0), (x1, y1)]);
        } else {
            let handle = 4.0 / 3.0 * (turn / 4.0).tan() * chord / (2.0 * (turn / 2.0).sin());
            let (ax, ay) = (x0 - out0.0 * handle, y0 - out0.1 * handle);
            let (bx, by) = (x1 - out1.0 * handle, y1 - out1.1 * handle);
            for i in 0..=STEPS {
                let t = i as f64 / STEPS as f64;
                let u = 1.0 - t;
                let (p, q, r, s) = (u * u * u, 3.0 * u * u * t, 3.0 * u * t * t, t * t * t);
                points.push((p * x0 + q * ax + r * bx + s * x1, p * y0 + q * ay + r * by + s * y1));
            }
        }
        let mut total = 0.0;
        let mut line = Vec::with_capacity(points.len());
        line.push((points[0].0, points[0].1, 0.0));
        for w in points.windows(2) {
            total += hypot(w[0].0 - w[1].0, w[0].1 - w[1].1);
            line.push((w[1].0, w[1].1, total));
        }
        if total == 0.0 {
            return Err("a rail whose two ends are in one place".into());
        }
        for p in &mut line {
            p.2 = p.2 * length / total;
        }
        Ok(Piece { id, ends: [front, back], line })
    }

    /// Distance off the track, and distance from the front end, of the closest point.
    fn nearest(&self, x: f64, y: f64) -> (f64, f64) {
        let mut best = (f64::INFINITY, 0.0);
        for w in self.line.windows(2) {
            let ((ax, ay, da), (bx, by, db)) = (w[0], w[1]);
            let (dx, dy) = (bx - ax, by - ay);
            let t = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy);
            let t = 0f64.max(1f64.min(t));
            let found = (hypot(ax + t * dx - x, ay + t * dy - y), da + t * (db - da));
            if found < best {
                best = found;
            }
        }
        best
    }

    fn shares_an_end(&self, other: &Piece) -> bool {
        self.ends.iter().any(|a| other.ends.iter().any(|b| (a.x, a.y, a.layer) == (b.x, b.y, b.layer)))
    }

    /// Corners of a box around the line.
    fn bounds(&self) -> [f64; 4] {
        self.line.iter().fold([f64::INFINITY, f64::INFINITY, f64::NEG_INFINITY, f64::NEG_INFINITY], |b, (x, y, _)| {
            [b[0].min(*x), b[1].min(*y), b[2].max(*x), b[3].max(*y)]
        })
    }
}

/// Where two lines meet: x, y, distance on p, distance on q.
fn meet(p: &Piece, q: &Piece) -> Option<[f64; 4]> {
    for a in p.line.windows(2) {
        for c in q.line.windows(2) {
            let ((ax, ay, da), (bx, by, db)) = (a[0], a[1]);
            let ((cx, cy, dc), (ex, ey, de)) = (c[0], c[1]);
            let (rx, ry, sx, sy) = (bx - ax, by - ay, ex - cx, ey - cy);
            let det = rx * sy - ry * sx;
            if det.abs() < 1e-9 {
                continue;
            }
            let t = ((cx - ax) * sy - (cy - ay) * sx) / det;
            let u = ((cx - ax) * ry - (cy - ay) * rx) / det;
            if (0.0..=1.0).contains(&t) && (0.0..=1.0).contains(&u) {
                return Some([ax + t * rx, ay + t * ry, da + t * (db - da), dc + u * (de - dc)]);
            }
        }
    }
    None
}

/// Rows of `rail_crossings.jsonl`: pairs on one layer whose lines cross and
/// that share no end, by their numbers. `None` once `stopped` says so.
pub fn crossings(pieces: &[Piece], stopped: impl Fn() -> bool) -> Option<Vec<Json<'static>>> {
    let boxes: Vec<[f64; 4]> = pieces.iter().map(Piece::bounds).collect();
    let mut cells: HashMap<(Layer, i64, i64), Vec<usize>> = HashMap::new();
    for (i, p) in pieces.iter().enumerate() {
        let [x0, y0, x1, y1] = boxes[i].map(|v| (v / CELL).floor() as i64);
        let layers = [p.ends[0].layer, p.ends[1].layer];
        for layer in &layers[..if layers[0] == layers[1] { 1 } else { 2 }] {
            for cx in x0..=x1 {
                for cy in y0..=y1 {
                    cells.entry((*layer, cx, cy)).or_default().push(i);
                }
            }
        }
    }
    let mut seen = HashSet::new();
    let mut hits = Vec::new();
    for group in cells.values() {
        if stopped() {
            return None;
        }
        for (n, &i) in group.iter().enumerate() {
            for &j in &group[n + 1..] {
                // Lines whose boxes are apart do not meet.
                let (p, q) = (&boxes[i], &boxes[j]);
                if p[0] > q[2] + 1.0 || q[0] > p[2] + 1.0 || p[1] > q[3] + 1.0 || q[1] > p[3] + 1.0 {
                    continue;
                }
                let (a, b) = if pieces[i].id < pieces[j].id { (i, j) } else { (j, i) };
                let (a, b) = (&pieces[a], &pieces[b]);
                if a.shares_an_end(b) || !seen.insert((a.id, b.id)) {
                    continue;
                }
                if let Some(at) = meet(a, b) {
                    hits.push((a.id, b.id, at.map(|v| v.round_ties_even() as i64)));
                }
            }
        }
    }
    hits.sort_unstable();
    let row = |(a, b, [x, y, offset_a, offset_b]): (i64, i64, [i64; 4])| {
        let mut row = Object::default();
        for (key, v) in [("a", a), ("b", b), ("x", x), ("y", y), ("offset_a", offset_a), ("offset_b", offset_b)] {
            row.push(key, Json::int(v));
        }
        Json::Object(row)
    };
    Some(hits.into_iter().map(row).collect())
}

/// Every piece of the save by its number.
#[derive(Default)]
pub struct Track {
    pub pieces: Vec<Piece>,
    pub by_id: HashMap<i64, usize>,
}

/// Front and back joint of every carriage on the train's own rails, from the
/// train's `stock`, which it replaces.
pub fn carriage_track(train: &mut Object, track: &Track, joint_distance: &HashMap<String, f64>) -> Result<(), String> {
    let stock = train.get("stock").ok_or("a train without its stock")?;
    let rails = train.get("rails").map_or(&[][..], Json::list);
    let ids = rails.iter().filter_map(|r| r.number()?.whole());
    let under: Vec<&Piece> = ids.filter_map(|id| track.by_id.get(&id)).map(|i| &track.pieces[*i]).collect();
    let mut rows = Vec::new();
    for carriage in stock.list() {
        let [id, name, x, y, orientation, faces_front] = carriage.list() else {
            return Err("a carriage in stock is not [id, name, x, y, orientation, faces front]".into());
        };
        let number = |v: &Json| v.number().map(|n| n.float()).ok_or("a carriage without its place");
        let (id, x, y) = (id.number().ok_or("a carriage without a number")?, number(x)?, number(y)?);
        let name = name.as_str().unwrap_or_default();
        let joints = joint_distance.get(name).ok_or_else(|| format!("no joint_distance for the carriage {name:?}"))?;
        let angle = number(orientation)? * 2.0 * PI;
        let half = joints * 128.0;
        let (mut hx, mut hy) = (angle.sin() * half, -angle.cos() * half);
        if !faces_front.is_true() {
            (hx, hy) = (-hx, -hy);
        }
        let mut row = Object::default();
        row.push("id", Json::Number(id));
        let mut worst = 0f64;
        for (side, px, py) in [("front", x + hx, y + hy), ("back", x - hx, y - hy)] {
            let found = under.iter().map(|p| (p.nearest(px, py), p.id));
            let closest = found.min_by(|a, b| a.partial_cmp(b).unwrap_or(Ordering::Equal));
            if let Some(((off, along), rail)) = closest {
                worst = worst.max(off);
                row.push(side, Json::List(vec![Json::int(rail), Json::int(along.round_ties_even() as i64)]));
            }
        }
        row.push("off_track", Json::Number(super::json::Number::Float(one_decimal(worst))));
        rows.push(Json::Object(row));
    }
    train.set("carriage_track", Json::List(rows));
    train.remove("stock");
    Ok(())
}

/// Python's `round(v, 1)`: by the exact value, and to even in the middle.
fn one_decimal(v: f64) -> f64 {
    format!("{v:.1}").parse().unwrap_or(v)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rounds_to_one_decimal_as_python_does() {
        for (v, want) in [(0.25, 0.2), (0.75, 0.8), (0.35, 0.3), (0.05, 0.1), (2.45, 2.5), (7.0, 7.0), (0.0, 0.0)] {
            assert_eq!(one_decimal(v), want, "{v}");
        }
    }

    /// Python 3.11's results, where the plain root of the squares has another last digit.
    #[test]
    fn hypot_is_pythons() {
        assert_eq!(hypot(3.0, -4.0), 5.0);
        assert_eq!(hypot(0.0, 0.0), 0.0);
        let pairs = [
            (-20.726, -2051.39, 2051.494698793053),
            (15.7, -414.717, 415.01407215780046),
            (-24.022, 1807.664, 1807.8236068211966),
            (0.599, 483.414, 483.4143711113686),
            (-8.874, 2547.026, 2547.0414587422797),
            (-18.669, 1985.348, 1985.4357739964796),
        ];
        for (x, y, want) in pairs {
            assert_eq!(hypot(x, y), want, "{x} {y}");
        }
    }
}
