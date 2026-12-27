//! Reads belt pieces and traces from a local export (exporter/FORMAT.md). The
//! data is never part of the repository; callers skip when it is absent.
#![allow(dead_code)]

use serde_json::Value;
use std::collections::BTreeMap;
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use tp_base::{Dir, EntityId, ItemId, QualityId, SurfaceId};
use tp_belt::*;

/// `$TP_EXPORT`, or the nearest `local/export` above this crate. A worktree
/// inside the main checkout finds the main one's.
pub fn root() -> Option<PathBuf> {
    if let Some(p) = std::env::var_os("TP_EXPORT") {
        return Some(PathBuf::from(p)).filter(|p| p.is_dir());
    }
    Path::new(env!("CARGO_MANIFEST_DIR")).ancestors().map(|a| a.join("local/export")).find(|p| p.is_dir())
}

/// Directory `name` of the export if it holds `file`, or the last one whose name
/// starts with it (`huel-v2` for `huel`). Says so when there is none.
pub fn find(name: &str, file: &str) -> Option<PathBuf> {
    let root = root()?;
    let mut all: Vec<PathBuf> = std::fs::read_dir(&root).ok()?.map(|d| d.unwrap().path()).collect();
    all.retain(|p| p.file_name().unwrap().to_string_lossy().starts_with(name) && p.join(file).exists());
    all.sort();
    let exact = root.join(name);
    let p = if all.contains(&exact) { Some(exact) } else { all.pop() };
    if p.is_none() {
        eprintln!("skipped: no export at {}/{name}*", root.display());
    }
    p
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum Kind {
    Belt,
    In,
    Out,
    Splitter,
}

#[derive(Clone, Debug)]
pub struct Rec {
    pub id: u32,
    pub kind: Kind,
    pub tier: u8,
    pub speed: u8,
    pub reach: u8,
    /// Centre, 1/256 tile.
    pub x: i32,
    pub y: i32,
    pub dir: Dir,
    pub shape: BeltShape,
    pub outs: Vec<u32>,
    pub ins: Vec<u32>,
    pub pair: Option<u32>,
    /// Length and items (distance from the exit end, payload), front first.
    pub lines: Vec<(u16, Vec<(u16, u32)>)>,
    pub seg_len: Vec<u32>,
    /// Merged segment's external targets, `(unit, 1-based line)`.
    pub seg_out: Vec<Vec<(u32, u8)>>,
    pub cfg: SplitterConfig,
}

#[derive(Default)]
pub struct Names(BTreeMap<String, u16>);

impl Names {
    pub fn id(&mut self, name: &str) -> ItemId {
        let n = self.0.len() as u16;
        ItemId(*self.0.entry(name.to_string()).or_insert(n))
    }
}

fn quality(name: &str) -> QualityId {
    let all = ["normal", "uncommon", "rare", "epic", "legendary"];
    QualityId(all.iter().position(|q| *q == name).unwrap_or(9) as u8)
}

fn int(v: &Value) -> i64 {
    v.as_i64().unwrap_or_else(|| panic!("integer expected: {v}"))
}

pub fn parse(line: &str, names: &mut Names) -> Option<(Rec, u64)> {
    // Most lines are not belts; look before parsing.
    if !line.contains("-belt\"") && !line.contains("splitter\"") && !line.contains("\"type\":\"loader") {
        return None;
    }
    let v: Value = serde_json::from_str(line).expect("valid JSON");
    let s = |k: &str| v[k].as_str().unwrap_or("");
    let kind = match (s("type"), s("belt_to_ground_type")) {
        ("transport-belt", _) => Kind::Belt,
        ("underground-belt", "input") => Kind::In,
        ("underground-belt", _) => Kind::Out,
        ("splitter", _) => Kind::Splitter,
        ("lane-splitter" | "loader" | "loader-1x1" | "linked-belt", _) => panic!("piece type {} is not supported", s("type")),
        _ => return None,
    };
    // Four tiers, 8 units per tick apart, two more tiles of reach each.
    let tier = match s("name").split('-').next().unwrap() {
        "fast" => 1,
        "express" => 2,
        "turbo" => 3,
        _ => 0,
    };
    // A splitter feeding another one square on is listed once per half.
    let refs = |v: &Value| -> Vec<u32> {
        let mut r: Vec<u32> = v.as_array().map_or(vec![], |a| a.iter().map(|x| int(x) as u32).collect());
        r.sort();
        r.dedup();
        r
    };
    let list = |v: &Value| v.as_array().cloned().unwrap_or_default();
    let lines = list(&v["lines"]);
    let side = |k: &str| match s(k) { "left" => Some(0), "right" => Some(1), _ => None };
    let filter = match &v["splitter_filter"] {
        Value::Null => None,
        f => {
            let name = f.as_str().unwrap_or_else(|| f["name"].as_str().expect("filter name"));
            let item = names.id(name).0 as u32;
            Some(match f["quality"].as_str() {
                Some(q) => (item | (quality(q).0 as u32) << 16, Payload::ITEM_QUALITY_MASK),
                None => (item, Payload::ITEM_MASK),
            })
        }
    };
    let items = lines.iter().map(|l| {
        let row = |r: &Value| {
            let p = Payload::new(names.id(r[1].as_str().unwrap()), quality(r[2].as_str().unwrap()), int(&r[3]) as u8);
            (int(&r[0]) as u16, p.0)
        };
        (int(&l["len"]) as u16, list(&l["items"]).iter().map(row).collect())
    }).collect();
    let links = |l: &Value| list(&l["output_lines"]).iter().map(|r| (int(&r[0]) as u32, int(&r[1]) as u8)).collect();
    let rec = Rec {
        id: int(&v["id"]) as u32,
        kind,
        tier,
        speed: 8 * (tier + 1),
        reach: 5 + 2 * tier,
        x: int(&v["x"]) as i32,
        y: int(&v["y"]) as i32,
        dir: Dir(v["dir"].as_i64().unwrap_or(0) as u8),
        shape: match s("belt_shape") { "left" => BeltShape::FromLeft, "right" => BeltShape::FromRight, _ => BeltShape::Straight },
        outs: refs(&v["belt_neighbours"]["outputs"]),
        ins: refs(&v["belt_neighbours"]["inputs"]),
        pair: v["underground_belt_neighbour"].as_i64().map(|x| x as u32),
        lines: items,
        seg_len: lines.iter().map(|l| int(&l["seg_len"]) as u32).collect(),
        seg_out: lines.iter().map(links).collect(),
        cfg: SplitterConfig { in_prio: side("splitter_input_priority"), out_prio: side("splitter_output_priority"), filter },
    };
    Some((rec, v["tick"].as_u64().unwrap_or(0)))
}

/// Every belt piece of every surface.
pub fn surfaces(dir: &Path) -> Vec<(String, Vec<Rec>)> {
    let mut names = Names::default();
    let mut dirs: Vec<PathBuf> = std::fs::read_dir(dir.join("surfaces")).unwrap().map(|d| d.unwrap().path()).filter(|p| p.is_dir()).collect();
    dirs.sort();
    dirs.into_iter().map(|d| {
        let f = BufReader::with_capacity(1 << 20, std::fs::File::open(d.join("entities.jsonl")).unwrap());
        let recs = f.lines().filter_map(|l| parse(&l.unwrap(), &mut names)).map(|r| r.0).collect();
        (d.file_name().unwrap().to_string_lossy().into_owned(), recs)
    }).collect()
}

/// A trace: the state of every belt piece at each sampled tick.
pub fn trace(dir: &Path) -> Vec<Vec<Rec>> {
    let mut names = Names::default();
    let mut by_tick: BTreeMap<u64, Vec<Rec>> = BTreeMap::new();
    let f = BufReader::with_capacity(1 << 20, std::fs::File::open(dir.join("trace.jsonl")).unwrap());
    for l in f.lines() {
        if let Some((r, t)) = parse(&l.unwrap(), &mut names) {
            by_tick.entry(t).or_default().push(r);
        }
    }
    by_tick.into_values().collect()
}

impl Rec {
    pub fn piece(&self, surface: u16) -> Piece {
        // A splitter's centre lies between its tiles: name the lower one.
        let half = |a: i32| (a - if a & 255 == 0 { 128 } else { 0 }).div_euclid(256);
        let (tier, reach) = (self.tier, self.reach);
        Piece {
            entity: EntityId(self.id),
            surface: SurfaceId(surface),
            tile: (half(self.x), half(self.y)),
            dir: self.dir,
            speed: self.speed,
            kind: match self.kind {
                Kind::Belt => PieceKind::Belt,
                Kind::In => PieceKind::UndergroundIn { tier, reach },
                Kind::Out => PieceKind::UndergroundOut { tier, reach },
                Kind::Splitter => PieceKind::Splitter,
            },
        }
    }
    /// Lines that carry items: the hidden part belongs to the entrance.
    pub fn line_count(&self) -> usize {
        if self.kind == Kind::Out { 2 } else { self.lines.len() }
    }
}

/// A factory loaded line by line with the game's own lengths and links.
pub struct Loaded {
    pub net: BeltNet,
    /// Per piece, the line ids in the game's order.
    pub lines: BTreeMap<u32, [LineId; 8]>,
    /// Splitter per piece.
    pub splitters: BTreeMap<u32, SplitterId>,
    /// Links to pieces that were not given.
    pub open: usize,
}

/// Where the lanes of `from`, leaving its half `h`, go on piece `to`: line
/// index and entry from the line's start. From directions and shapes only.
pub fn joint(from: &Rec, h: usize, to: &Rec) -> [Option<(usize, u16)>; 2] {
    let straight = [Some((0, 0)), Some((1, 0))];
    let turn = from.dir.0.wrapping_sub(to.dir.0) & 15;
    if to.kind == Kind::Splitter {
        // Sideways offset of the feeder from the splitter's centre.
        let (dx, dy) = to.dir.rotated(4).step();
        let own = if from.kind == Kind::Splitter { if h == 0 { -128 } else { 128 } } else { 0 };
        let off = (from.x - to.x) * dx + (from.y - to.y) * dy + own;
        return if off < 0 { straight } else { [Some((2, 0)), Some((3, 0))] };
    }
    if turn == 0 || to.shape != BeltShape::Straight {
        return straight;
    }
    let left = turn == 4;
    let side = !left as usize;
    let near = (to.kind != Kind::Out).then_some((side, geom::SIDE_ENTRY_NEAR));
    let far = match to.kind {
        Kind::In => None,
        Kind::Out => Some((side, geom::SIDE_ENTRY_FAR - geom::UNDERGROUND_OUT_LEN)),
        _ => Some((side, geom::SIDE_ENTRY_FAR)),
    };
    if left { [far, near] } else { [near, far] }
}

/// The output piece in front of half `h`.
pub fn ahead<'a>(r: &Rec, h: usize, by: &BTreeMap<u32, &'a Rec>) -> Option<&'a Rec> {
    let (dx, dy) = r.dir.step();
    let (sx, sy) = r.dir.rotated(4).step();
    let own = if r.kind == Kind::Splitter { [-128, 128][h] } else { 0 };
    let (x, y) = (r.x + dx * 256 + sx * own, r.y + dy * 256 + sy * own);
    r.outs.iter().filter_map(|o| by.get(o)).copied().find(|o| {
        let (w, t) = if o.kind == Kind::Splitter { (o.dir.rotated(4).step(), 128) } else { ((0, 0), 0) };
        (x - o.x).abs() == w.0.abs() * t && (y - o.y).abs() == w.1.abs() * t
    })
}

pub fn load(recs: &[&Rec], items: bool) -> Loaded {
    let by: BTreeMap<u32, &Rec> = recs.iter().map(|r| (r.id, *r)).collect();
    let mut out = Loaded { net: BeltNet::new(), lines: BTreeMap::new(), splitters: BTreeMap::new(), open: 0 };
    let net = &mut out.net;
    for r in recs {
        let mut ids = [LineId::NONE; 8];
        for i in 0..r.line_count() {
            let d = LineDesc { owner: EntityId(r.id), index: i as u8, speed: r.speed, len: r.lines[i].0 };
            ids[i] = net.add_line(d).unwrap();
        }
        out.lines.insert(r.id, ids);
    }
    for r in recs {
        let l = out.lines[&r.id];
        let mut from = [(0, 0); 2];
        let mut halves = 1;
        match r.kind {
            Kind::Splitter => {
                let pair = |a: usize| [[l[a], l[a + 1]], [l[a + 2], l[a + 3]]];
                out.splitters.insert(r.id, net.add_splitter(pair(0), pair(4), r.cfg).unwrap());
                (from, halves) = ([(4, 5), (6, 7)], 2);
            }
            Kind::In => {
                let Some(p) = r.pair else { continue };
                net.link(l[0], Some((l[2], 0))).unwrap();
                net.link(l[1], Some((l[3], 0))).unwrap();
                match out.lines.get(&p) {
                    Some(o) => {
                        net.link(l[2], Some((o[0], 0))).unwrap();
                        net.link(l[3], Some((o[1], 0))).unwrap();
                    }
                    None => out.open += 1,
                }
                continue;
            }
            _ => from[0] = (0, 1),
        }
        out.open += r.outs.iter().filter(|o| !by.contains_key(o)).count();
        for h in 0..halves {
            let Some(o) = ahead(r, h, &by) else { continue };
            let to = joint(r, h, o);
            let t = out.lines[&o.id];
            for (a, to) in [from[h].0, from[h].1].into_iter().zip(to) {
                net.link(l[a], to.map(|(i, e)| (t[i], e))).unwrap();
            }
        }
    }
    if items {
        for r in recs {
            for i in 0..r.line_count() {
                for &(lead, p) in &r.lines[i].1 {
                    net.seed_item(out.lines[&r.id][i], r.lines[i].0 - lead, Payload(p)).unwrap();
                }
            }
        }
    }
    out
}
