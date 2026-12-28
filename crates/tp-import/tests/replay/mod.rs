//! Runs a recorded box of the real game (exporter/FORMAT.md, "Trace output")
//! through the world and compares machines tick by tick.
//!
//! The first frame becomes a world with only the box's belts, arms, machines,
//! chests and labs. Belts are the recording's: after every tick each lane is
//! put right where it differs, so what is compared is what arms, machines,
//! drills and labs do with the same belts. Entities at the edge, whose
//! neighbours were not recorded, are overwritten every tick and not compared.
#![allow(dead_code)]

use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet};
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use tp_base::*;
use tp_belt::{SPACING, BeltNet, LineDesc, LineId, Payload};
use tp_import::load::{build, Imported};
use tp_import::Bundle;
use tp_sim::action::role;
use tp_sim::{ArmState, CrafterState};

pub fn exports() -> Option<PathBuf> {
    let has = |p: &PathBuf| p.join("huel-v2/prototypes.json").is_file();
    Path::new(env!("CARGO_MANIFEST_DIR")).ancestors().map(|a| a.join("local/export")).find(has)
}

type Frame = BTreeMap<u64, Value>;

const KEPT: [&str; 10] = [
    "inserter", "assembling-machine", "furnace", "mining-drill", "lab", "container", "logistic-container",
    "transport-belt", "underground-belt", "splitter",
];

pub struct Trace {
    pub name: String,
    pub bundle: Bundle,
    dir: PathBuf,
    raw: Vec<Vec<String>>,
    pub frames: Vec<Frame>,
    /// Compared; everything else is overwritten.
    closed: BTreeSet<u64>,
    /// Arms that hand over on bare ground. What feeds the first of them is not
    /// in the recording, so only single steps can be compared.
    handing: BTreeSet<u64>,
}

fn int(v: &Value) -> i64 {
    v.as_i64().unwrap_or(0)
}
fn text<'a>(v: &'a Value, k: &str) -> &'a str {
    v[k].as_str().unwrap_or("")
}
fn is_belt(v: &Value) -> bool {
    matches!(text(v, "type"), "transport-belt" | "underground-belt" | "splitter")
}

impl Drop for Trace {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.dir);
    }
}

fn tile(at: (i64, i64)) -> (i64, i64) {
    (at.0.div_euclid(256), at.1.div_euclid(256))
}
fn tiles(b: &Value) -> Vec<(i64, i64)> {
    let b: Vec<i64> = b.as_array().map_or(vec![], |b| b.iter().map(int).collect());
    // Those that do not stand square have their angle behind.
    let [x0, y0, x1, y1, ..] = b[..] else { return vec![] };
    let (lo, hi) = (tile((x0, y0)), tile((x1 - 1, y1 - 1)));
    (lo.0..=hi.0).flat_map(|x| (lo.1..=hi.1).map(move |y| (x, y))).collect()
}

/// Tiles of a recording on which an item could lie: shown, and nothing there.
struct Dry { area: Vec<i64>, taken: BTreeSet<(i64, i64)> }
impl Dry {
    fn has(&self, (x, y): (i64, i64)) -> bool {
        let b = &self.area;
        (b[0]..b[2]).contains(&x) && (b[1]..b[3]).contains(&y) && !self.taken.contains(&(x, y))
    }
    /// The same as tiles of a bundle, with water under everything the replay
    /// leaves out and all around. `ours` is where its entities stand.
    fn ground(&self, ours: &BTreeSet<(i64, i64)>) -> String {
        let mut out = String::new();
        let b = &self.area;
        for cy in b[1].div_euclid(32) - 1..=b[3].div_euclid(32) + 1 {
            for cx in b[0].div_euclid(32) - 1..=b[2].div_euclid(32) + 1 {
                let at = |i: i64| (cx * 32 + i % 32, cy * 32 + i / 32);
                let row: Vec<u8> = (0..1024).map(|i| (!self.has(at(i)) && !ours.contains(&at(i))) as u8).collect();
                out += &json!({ "cx": cx, "cy": cy, "palette": ["grass-1", "water"], "tiles": row }).to_string();
                out.push('\n');
            }
        }
        out
    }
}

/// Arms that lay down where others pick up, and what lies there in every frame.
/// Recordings do not show items on the ground, but every hand in every tick: an
/// item more in one is an item less there. Puts the items into `raw`.
fn hand_overs(frames: &[Frame], raw: &mut [Vec<String>], dry: &Dry) -> BTreeSet<u64> {
    let arms = || frames[0].iter().filter(|(_, v)| text(v, "type") == "inserter");
    let mut handing = BTreeSet::new();
    for (giver, g) in arms().filter(|(_, v)| v["drop_target"].is_null() && dry.has(tile(xy(&v["drop_position"])))) {
        let at = &g["drop_position"];
        let takers: Vec<u64> = arms().filter(|(_, v)| tile(xy(&v["pickup_position"])) == tile(xy(at))).map(|(id, _)| *id).collect();
        if takers.is_empty() || frames.iter().all(|f| held(&f[giver]) == 0) {
            continue;
        }
        let change = |id: &u64, t: usize| held(&frames[t][id]) - held(&frames[t - 1][id]);
        let mut lies = (text(g, "status") == "waiting_for_space_in_destination") as i64;
        let mut name = g["held_stack"].clone();
        for t in 0..frames.len() {
            if t > 0 {
                lies += (-change(giver, t)).max(0) - takers.iter().map(|k| change(k, t).max(0)).sum::<i64>();
            }
            assert!((0..=1).contains(&lies), "arm {giver}, frame {t}: {lies} on the ground");
            let hand = &frames[t][giver]["held_stack"];
            if !hand.is_null() {
                name = hand.clone();
            }
            if lies == 1 {
                name["count"] = json!(1);
                raw[t].push(json!({ "name": "item-on-ground", "type": "item-entity", "x": at["x"], "y": at["y"], "stack": name }).to_string());
            }
        }
        // Where no hand ever changes, all of them wait and touch nothing.
        let still = |id: &u64| (1..frames.len()).all(|t| change(id, t) == 0);
        if !still(giver) || !takers.iter().all(still) {
            handing.insert(*giver);
            handing.extend(takers);
        }
    }
    handing
}

impl Trace {
    pub fn open(name: &str, most: usize) -> Option<Trace> {
        let root = exports()?;
        let file = root.join(name).join("trace.jsonl");
        if !file.is_file() {
            eprintln!("skipped: no recording {name}");
            return None;
        }
        let json_of = |p: PathBuf| -> Value { serde_json::from_str(&std::fs::read_to_string(p).unwrap()).unwrap() };
        let manifest = json_of(root.join(name).join("manifest.json"));
        let (mut raw, mut frames): (Vec<Vec<String>>, Vec<Frame>) = (vec![], vec![]);
        // Boxes of what the replay leaves out, such as track and poles.
        let mut left_out: Vec<Value> = vec![];
        let mut tick = 0;
        for l in BufReader::with_capacity(1 << 20, std::fs::File::open(file).unwrap()).lines() {
            let l = l.unwrap();
            let v: Value = serde_json::from_str(&l).unwrap();
            if v["tick"].as_u64() != Some(tick) {
                if frames.len() == most {
                    break;
                }
                tick = v["tick"].as_u64().unwrap();
                raw.push(vec![]);
                frames.push(Frame::new());
            }
            if KEPT.contains(&text(&v, "type")) {
                raw.last_mut().unwrap().push(l);
                frames.last_mut().unwrap().insert(v["id"].as_u64().unwrap(), v);
            } else if frames.len() == 1 {
                left_out.push(v["box"].clone());
            }
        }

        // A bundle of its own with this one surface; its entities follow.
        let full = root.join("huel-v2");
        let mut m = json_of(full.join("manifest.json"));
        let surface = m["surfaces"].as_array().unwrap().iter().find(|s| s["name"] == manifest["surface"]).unwrap().clone();
        // Its networks had power to spare. The box holds no source, so say that
        // nothing generates, and the importer lets machines run without.
        let mut bare = surface.clone();
        bare["by_type"] = json!({});
        m["surfaces"] = json!([bare]);
        let dir = std::env::temp_dir().join(format!("tp-replay-{}-{name}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let folder = dir.join("surfaces").join(text(&surface, "folder"));
        std::fs::create_dir_all(&folder).unwrap();
        std::fs::write(dir.join("manifest.json"), m.to_string()).unwrap();
        for f in ["prototypes.json", "defines.json", "footprints.json", "locale.json", "forces.jsonl"] {
            std::fs::copy(full.join(f), dir.join(f)).unwrap();
        }
        for f in ["trains", "logistics", "circuits", "electric", "platforms", "players"] {
            std::fs::write(dir.join(format!("{f}.jsonl")), "").unwrap();
        }
        for f in ["tiles", "fluids", "rail_segments", "rail_crossings", "entities"] {
            std::fs::write(folder.join(format!("{f}.jsonl")), "").unwrap();
        }
        let from = full.join("surfaces").join(text(&surface, "folder"));
        std::fs::copy(from.join("surface.json"), folder.join("surface.json")).unwrap();
        let bx: Vec<i64> = manifest["box"].as_array().unwrap().iter().map(|v| v.as_i64().unwrap()).collect();
        let first = &frames[0];
        let ours: BTreeSet<_> = first.values().flat_map(|v| tiles(&v["box"])).collect();
        let dry = Dry { area: bx.clone(), taken: left_out.iter().flat_map(tiles).chain(ours.iter().copied()).collect() };
        std::fs::write(folder.join("tiles.jsonl"), dry.ground(&ours)).unwrap();
        let handing = hand_overs(&frames, &mut raw, &dry);
        let mut ore = String::new();
        if first.values().any(|v| text(v, "type") == "mining-drill") {
            for l in std::fs::read_to_string(from.join("resources.jsonl")).unwrap().lines() {
                let v: Value = serde_json::from_str(l).unwrap();
                let (cx, cy) = (int(&v["cx"]) * 32, int(&v["cy"]) * 32);
                if cx + 40 > bx[0] && cx < bx[2] + 8 && cy + 40 > bx[1] && cy < bx[3] + 8 {
                    ore += l;
                    ore.push('\n');
                }
            }
        }
        std::fs::write(folder.join("resources.jsonl"), ore).unwrap();
        let bundle = Bundle::open(&dir).unwrap();

        // Which entities have all their neighbours in the recording. An arm that
        // is idle for good may not name what stands at its ends.
        let end = |a: &Value, k: &str| -> Value {
            if !a[k].is_null() {
                return a[k].clone();
            }
            let at = xy(&a[&k.replace("target", "position")]);
            let over = |v: &&Value| {
                let b: Vec<i64> = v["box"].as_array().map_or(vec![0; 4], |b| b.iter().map(int).collect());
                text(v, "type") != "inserter" && (b[0] - 60..b[2] + 60).contains(&at.0) && (b[1] - 60..b[3] + 60).contains(&at.1)
            };
            let inside = (bx[0] * 256..bx[2] * 256).contains(&at.0) && (bx[1] * 256..bx[3] * 256).contains(&at.1);
            match first.values().find(over) {
                Some(v) => v["id"].clone(),
                None if inside => Value::Null,
                None => json!("outside"),
            }
        };
        let known = |v: &Value| match v.as_u64().and_then(|u| first.get(&u)) {
            // What comes along a belt has to be seen coming.
            Some(b) if is_belt(b) => {
                let near = b["belt_neighbours"]["inputs"].as_array().into_iter().flatten().chain([&b["underground_belt_neighbour"]]);
                near.filter(|n| !n.is_null()).all(|n| n.as_u64().is_some_and(|u| first.contains_key(&u)))
            }
            found => found.is_some(),
        };
        let mut closed = BTreeSet::new();
        for (id, v) in first {
            let b: Vec<i64> = v["box"].as_array().map_or(vec![0; 4], |b| b.iter().map(int).collect());
            // Arms reach two tiles from where they stand.
            let inside = b[0] >= bx[0] * 256 + 512 && b[1] >= bx[1] * 256 + 512 && b[2] + 512 <= bx[2] * 256 && b[3] + 512 <= bx[3] * 256;
            let ok = match text(v, "type") {
                "inserter" => known(&end(v, "pickup_target")) && known(&end(v, "drop_target")) && v["control_behavior"].is_null(),
                // One whose belt or chest is unknown cannot deliver.
                "mining-drill" => known(&v["drop_target"]) || v["fluids"].is_array() && v["drop_target"].is_null(),
                "container" => inside,
                // Robots come and go.
                "logistic-container" => false,
                _ => !is_belt(v) && inside,
            };
            if ok {
                closed.insert(*id);
            }
        }
        // One open arm opens its machines, and an open machine its arms: who else
        // took or brought something is not known. Belts are as recorded.
        let fluid = |v: &Value| v["fluids"].as_array().is_some_and(|f| !f.is_empty());
        loop {
            let before = closed.len();
            for (id, a) in first.iter().filter(|(_, v)| text(v, "type") == "inserter") {
                for k in ["pickup_target", "drop_target"] {
                    let Some((unit, v)) = end(a, k).as_u64().and_then(|u| Some((u, first.get(&u)?))) else { continue };
                    if is_belt(v) {
                        continue;
                    }
                    // One with nothing at its other end does nothing, unless it
                    // hands over there.
                    let idle = !handing.contains(id) && (end(a, "pickup_target").is_null() || end(a, "drop_target").is_null());
                    if !closed.contains(id) && !idle {
                        closed.remove(&unit);
                    }
                    if !closed.contains(&unit) && !text(v, "type").contains("container") && text(v, "type") != "lab" || fluid(v) {
                        closed.remove(id);
                    }
                }
            }
            if closed.len() == before {
                break;
            }
        }
        Some(Trace { name: name.into(), bundle, dir, raw, frames, closed, handing })
    }

    /// The world as recorded at frame `t`.
    pub fn world(&self, t: usize) -> Imported {
        std::fs::write(self.bundle.surfaces[0].folder.join("entities.jsonl"), self.raw[t].join("\n")).unwrap();
        build(&self.bundle).unwrap()
    }

    fn stacks(&self, v: &Value, name: &str) -> Vec<ItemStack> {
        let invs = v["inventories"].as_array().into_iter().flatten();
        let rows = invs.filter(|i| text(i, "name") == name).flat_map(|i| i["slots"].as_array().into_iter().flatten());
        rows.map(|r| self.stack(r)).collect()
    }
    /// `[slot or position, item, quality, count]`
    fn stack(&self, row: &Value) -> ItemStack {
        let n = &self.bundle.names;
        ItemStack {
            item: ItemId(n.items.find(row[1].as_str().unwrap()).expect("item")),
            quality: QualityId(n.qualities.find(row[2].as_str().unwrap()).expect("quality") as u8),
            count: int(&row[3]) as u32,
        }
    }
    /// Lane contents by line: distance from the exit end and payload.
    fn lanes(&self, v: &Value) -> Vec<Vec<(u16, u32)>> {
        let own = if text(v, "belt_to_ground_type") == "output" { 2 } else { 8 };
        let row = |r: &Value| {
            let s = self.stack(r);
            (int(&r[0]) as u16, Payload::new(s.item, s.quality, s.count as u8).0)
        };
        let lines = v["lines"].as_array().unwrap().iter().take(own);
        lines.map(|l| l["items"].as_array().into_iter().flatten().map(row).collect()).collect()
    }
}

#[derive(Default, Debug, Clone)]
pub struct Tally {
    pub seen: usize,
    pub same: usize,
    /// First tick that differs.
    pub first: Option<usize>,
    pub notes: Vec<String>,
}
impl Tally {
    fn add(&mut self, t: usize, same: bool, note: impl FnOnce() -> String) {
        self.seen += 1;
        if same {
            self.same += 1;
        } else {
            self.first.get_or_insert(t);
            if self.notes.len() < 400 {
                self.notes.push(note());
            }
        }
    }
    pub fn share(&self) -> f64 {
        self.same as f64 / self.seen.max(1) as f64
    }
}

/// By kind of thing compared.
pub type Report = BTreeMap<String, Tally>;

/// A world following a recording.
pub struct Follow<'t> {
    pub t: &'t Trace,
    pub i: Imported,
    /// Stand-ins behind lines that lead out of the box.
    sinks: Vec<(u64, usize, LineId)>,
    /// Buried runs without their other end.
    cut_off: std::collections::BTreeSet<(u64, usize)>,
    /// Pieces fed from outside the box.
    open: std::collections::BTreeSet<u64>,
    /// How whole lanes compared, before they were put right.
    lanes: Report,
}

fn held(v: &Value) -> i64 {
    int(&v["held_stack"]["count"])
}
fn xy(v: &Value) -> (i64, i64) {
    (int(&v["x"]), int(&v["y"]))
}
fn offset(v: &Value) -> (i64, i64) {
    let (h, b) = (xy(&v["held_stack_position"]), xy(v));
    (h.0 - b.0, h.1 - b.1)
}

impl<'t> Follow<'t> {
    pub fn new(t: &'t Trace, at: usize) -> Follow<'t> {
        let mut f = Follow { t, i: t.world(at), sinks: vec![], cut_off: Default::default(), open: Default::default(), lanes: Report::new() };
        let first = &t.frames[at];
        let outside = |v: &Value| v.as_array().into_iter().flatten().any(|x| !x.as_u64().is_some_and(|u| first.contains_key(&u)));
        let mut open: Vec<(u64, usize)> = vec![];
        for (id, v) in first.iter().filter(|(_, v)| is_belt(v)) {
            let far = v["underground_belt_neighbour"].as_u64().is_some_and(|p| !first.contains_key(&p));
            if outside(&v["belt_neighbours"]["inputs"]) || far {
                f.open.insert(*id);
            }
            if far && text(v, "belt_to_ground_type") == "input" {
                f.cut_off.extend([(*id, 2), (*id, 3)]);
            }
            let out = outside(&v["belt_neighbours"]["outputs"]);
            match (text(v, "type"), text(v, "belt_to_ground_type")) {
                ("underground-belt", "input") => {
                    if v["underground_belt_neighbour"].as_u64().is_some_and(|p| !first.contains_key(&p)) {
                        // Its buried run is not built without the other end.
                        open.extend((0..4).map(|k| (*id, k)));
                    }
                }
                ("splitter", _) if out => open.extend((4..8).map(|k| (*id, k))),
                _ if out => open.extend([(*id, 0), (*id, 1)]),
                _ => {}
            }
        }
        let units: BTreeMap<u64, EntityId> = f.i.units.iter().copied().collect();
        let net = f.i.world.trace_belts(SurfaceId(0));
        for (id, k) in open {
            let Some(l) = net.line_of(units[&id], k as u8).filter(|l| net.line_target(*l).is_none()) else { continue };
            // Of the same owner and speed, so that it follows on like the next
            // lane, yet stays one of its own.
            let d = net.line_desc(l);
            let s = net.add_line(LineDesc { index: 8 + k as u8, len: 4096, ..d }).unwrap();
            if net.link(l, Some((s, 0))).is_ok() {
                f.sinks.push((id, k, s));
            }
        }
        net.commit();
        // How long a partly filled hand has been waiting is not in a frame, but
        // the frames before tell.
        for (unit, v) in first.iter().filter(|(_, v)| text(v, "type") == "inserter" && held(v) > 0) {
            let same = |k: &usize| t.frames[*k].get(unit).is_some_and(|w| held(w) == held(v));
            let since = (0..at).rev().take_while(same).count();
            f.i.world.trace_arm(units[unit], since as u64);
        }
        f
    }

    /// One tick, with lanes and edges put right afterwards.
    pub fn step(&mut self, t: usize) {
        let (old, new) = (&self.t.frames[t], &self.t.frames[t + 1]);
        let net = self.i.world.trace_belts(SurfaceId(0));
        for &(id, k, s) in &self.sinks {
            let mut stop = None;
            let front = |f: &Frame| f[&id]["lines"][k]["items"][0][0].as_i64();
            if let (Some(a), Some(b)) = (front(old), front(new)) {
                // It stayed on the line and fell short of a full step.
                let stuck = b <= a && b > (a - 32).max(0) || a < 32 && b == 0;
                if stuck && b < SPACING as i64 {
                    stop = Some((SPACING as i64 - b) as u16);
                }
            }
            // What went out is gone.
            let (at, len) = (net.locate(s, 0), net.line_desc(s).len as i32);
            while let Some(h) = net.peek(at.seg, at.pos + 512, at.pos + len) {
                net.take(at.seg, h.index);
            }
            // Something out there holds the front back, until it moves on by
            // itself.
            net.set_hold(s, stop.is_some()).unwrap();
            if let Some(p) = stop {
                let len = net.line_desc(s).len;
                if lane(net, s).last().map(|i| len - i.0) != Some(p) {
                    clear(net, s);
                    net.seed_item(s, p, Payload(1)).unwrap();
                }
            }
        }
        net.commit();
        self.i.world.tick();
        self.put_right(t + 1);
    }

    fn put_right(&mut self, t: usize) {
        let mut seeds = false;
        let shown = std::env::var("TP_LANES").unwrap_or_default();
        for (unit, v) in &self.t.frames[t] {
            let Some(id) = self.i.entity(*unit) else { continue };
            if is_belt(v) {
                let net = self.i.world.trace_belts(SurfaceId(0));
                for (k, want) in self.t.lanes(v).into_iter().enumerate() {
                    let Some(l) = net.line_of(id, k as u8) else { continue };
                    let got = lane(net, l);
                    let len = net.line_desc(l).len;
                    let kind = text(v, "type");
                    if self.cut_off.contains(&(*unit, k)) {
                        // Its far end is not here.
                    } else {
                        // An item that came in from outside is nobody's fault.
                        let new = self.open.contains(unit) && want.len() == got.len() + 1 && want[..got.len()] == got[..];
                        self.lanes.entry(kind.into()).or_default().add(t, got == want || new, || format!("{unit}/{k} t{t}"));
                    }
                    if got != want && (shown == unit.to_string() || shown == "all") {
                        let show = |v: &Vec<(u16, u32)>| v.iter().map(|x| x.0).collect::<Vec<_>>();
                        println!("lane {unit}/{k} t{t}: want {:?} got {:?}", show(&want), show(&got));
                    }
                    for (lead, p) in got.iter().filter(|x| !want.contains(x)) {
                        let at = net.locate(l, (len - lead) as i32);
                        let hit = net.items(at.seg, at.pos, at.pos).find(|i| i.payload.0 == *p).map(|i| i.index);
                        if let Some(index) = hit {
                            net.take(at.seg, index);
                        }
                    }
                    // One right on a joint belongs to the line before.
                    for (lead, p) in want.iter().filter(|x| x.0 < len && !got.contains(x)) {
                        let at = net.locate(l, (len - lead) as i32);
                        if !net.try_insert(at.seg, at.pos, Payload(*p)) {
                            net.seed_item(l, len - lead, Payload(*p)).unwrap();
                            seeds = true;
                        }
                    }
                }
            } else if !self.t.closed.contains(unit) {
                let fill: &[(&str, u8)] = match text(v, "type") {
                    "container" | "logistic-container" => &[("chest", role::MAIN)],
                    "assembling-machine" | "furnace" => &[("crafter_input", role::INPUT), ("crafter_output", role::OUTPUT)],
                    "lab" => &[("lab_input", role::INPUT)],
                    _ => &[],
                };
                for (name, r) in fill {
                    let stacks = self.t.stacks(v, name);
                    self.i.world.trace_fill(id, *r, &stacks);
                }
            }
        }
        if seeds {
            self.i.world.trace_belts(SurfaceId(0)).commit();
        }
    }

    /// The arms that hand over on bare ground, but for one that fetches more.
    pub fn compare_handing(&self, t: usize, out: &mut Report) {
        for unit in &self.t.handing {
            let (Some(v), Some(id)) = (self.t.frames[t].get(unit), self.i.entity(*unit)) else { continue };
            if !v["drop_target"].is_null() || held(&self.t.frames[t - 1][unit]) > 0 {
                self.arm(t, id, v, out);
            }
        }
    }
    pub fn compare(&self, t: usize, out: &mut Report) {
        for unit in &self.t.closed {
            let (Some(v), Some(id)) = (self.t.frames[t].get(unit), self.i.entity(*unit)) else { continue };
            match text(v, "type") {
                "inserter" => self.arm(t, id, v, out),
                "assembling-machine" | "furnace" => self.crafter(t, id, v, out),
                "mining-drill" => self.drill(t, id, v, out),
                "lab" => self.stocks(t, id, v, &[("lab_input", role::INPUT)], "lab: packs", out),
                _ => self.stocks(t, id, v, &[("chest", role::MAIN)], "chest: contents", out),
            }
        }
    }

    fn stocks(&self, t: usize, id: EntityId, v: &Value, invs: &[(&str, u8)], what: &str, out: &mut Report) {
        type Sum = BTreeMap<(u16, u8), u32>;
        let (mut want, mut got): (Sum, Sum) = Default::default();
        for (name, r) in invs {
            self.t.stacks(v, name).iter().for_each(|s| *want.entry((s.item.0, r * 16 + s.quality.0)).or_default() += s.count);
            let slots = self.i.world.slots(id, *r).unwrap_or(&[]).iter().filter(|s| s.count > 0);
            slots.for_each(|s| *got.entry((s.item.0, r * 16 + s.quality.0)).or_default() += s.count);
        }
        let show = |m: &Sum| m.iter().map(|(k, c)| format!("{}={c}", self.t.bundle.names.items.name(k.0))).collect::<Vec<_>>().join(" ");
        out.entry(what.into()).or_default().add(t, want == got, || {
            format!("t{t} {} {} want [{}] got [{}]", v["id"], text(v, "status"), show(&want), show(&got))
        });
    }

    fn arm(&self, t: usize, id: EntityId, v: &Value, out: &mut Report) {
        let first = &self.t.frames[0];
        let kind = |k: &str| match v[k].as_u64().and_then(|u| first.get(&u)) {
            None if v[k].is_null() && self.t.handing.contains(&v["id"].as_u64().unwrap()) => "ground",
            None => "none",
            Some(x) if is_belt(x) => "belt",
            Some(x) if text(x, "type").contains("container") => "chest",
            Some(x) if text(x, "type") == "lab" => "lab",
            _ => "machine",
        };
        let route = format!("{} {} to {}", text(v, "name"), kind("pickup_target"), kind("drop_target"));
        let pose = self.i.world.arm(id).unwrap();
        let same_item = held(v) == 0 || self.t.bundle.names.items.name(pose.held.item.0) == text(&v["held_stack"], "name");
        let hand = held(v) == pose.held.count as i64 && same_item;
        let note = |got: String| {
            let was = &self.t.frames[t - 1][&v["id"].as_u64().unwrap()];
            let (a, b) = (offset(was), offset(v));
            format!("t{t} {} {} was {} at {a:?}, want {} at {b:?}, got {got}", v["id"], text(v, "status"), held(was), held(v))
        };
        out.entry(format!("{route}: hand")).or_default().add(t, hand, || {
            let what = if pose.held.is_empty() { "" } else { self.t.bundle.names.items.name(pose.held.item.0) };
            note(format!("{} {what} {:?}", pose.held.count, pose.state))
        });

        // The game reports the hand where it is drawn, raised while it swings.
        let turn = pose.rotation as f64 / 65536.0 * std::f64::consts::TAU;
        let (x, y) = (pose.extension as f64 * turn.sin(), -(pose.extension as f64) * turn.cos());
        let h = offset(v);
        let rests = matches!(pose.state, ArmState::AtPickup | ArmState::AtDrop);
        // Half turns alternate sides; which was last is not exported.
        let (mut dx, mut dy) = (h.0 as f64 - x, h.1 as f64 - y);
        match int(&v["dir"]) {
            0 | 8 if !rests && h.0 as f64 * x < 0.0 => dx = h.0 as f64 + x,
            4 | 12 if !rests && (dy < -160.0 || dy > 4.0) => dy = h.1 as f64 + y,
            _ => {}
        }
        let ok = dx.abs() <= 4.0 && dy <= 4.0 && dy >= if rests { -30.0 } else { -160.0 };
        out.entry(format!("{route}: pose")).or_default().add(t, ok, || note(format!("off by {dx:.0} {dy:.0} {:?}", pose.state)));
    }

    fn crafter(&self, t: usize, id: EntityId, v: &Value, out: &mut Report) {
        let c = self.i.world.crafter_view(id).unwrap();
        let (unit, status) = (&v["id"], text(v, "status"));
        let sort = if text(v, "type") == "furnace" { "furnace" } else { "assembler" };
        let both = [("crafter_input", role::INPUT), ("crafter_output", role::OUTPUT)];
        self.stocks(t, id, v, &both, &format!("{sort}: stocks"), out);
        let on = v["is_crafting"].as_bool().unwrap_or(false);
        let p = v["crafting_progress"].as_f64().unwrap_or(0.0);
        let got = c.progress as f64 / 65536.0;
        let running = c.state == CrafterState::Crafting || c.progress > 0;
        let ok = on == running && (p - got).abs() < 2e-3;
        out.entry(format!("{sort}: progress")).or_default().add(t, ok, || format!("t{t} {unit} {status} want {p:.4} got {got:.4} {:?}", c.state));
        if v["productivity_bonus"].is_number() {
            let (b, got) = (v["bonus_progress"].as_f64().unwrap_or(0.0), c.bonus_progress as f64 / 10_000.0);
            out.entry(format!("{sort}: bonus")).or_default().add(t, (b - got).abs() < 2e-3, || format!("t{t} {unit} want {b:.4} got {got:.4}"));
        }
    }

    fn drill(&self, t: usize, id: EntityId, v: &Value, out: &mut Report) {
        let d = self.i.world.drill_view(id).unwrap();
        let Some(whole) = v["mining_time"].as_f64() else { return };
        for (what, want, got) in [
            ("progress", v["mining_progress"].as_f64().unwrap_or(0.0) / whole, d.progress as f64 / 65536.0),
            ("bonus", v["bonus_mining_progress"].as_f64().unwrap_or(0.0) / whole, d.bonus_progress as f64 / 10_000.0),
        ] {
            let note = || format!("t{t} {} {} want {want:.4} got {got:.4} {:?}", v["id"], text(v, "status"), d.state);
            out.entry(format!("drill: {what}")).or_default().add(t, (want - got).abs() < 2e-3, note);
        }
    }
}

fn lane(net: &BeltNet, l: LineId) -> Vec<(u16, u32)> {
    let (at, len) = (net.locate(l, 0), net.line_desc(l).len as i32);
    let lo = at.pos + (at.pos > 0) as i32;
    net.items(at.seg, lo, at.pos + len).map(|i| ((at.pos + len - i.pos) as u16, i.payload.0)).collect()
}
fn clear(net: &mut BeltNet, l: LineId) {
    let (at, len) = (net.locate(l, 0), net.line_desc(l).len as i32);
    let lo = at.pos + (at.pos > 0) as i32;
    while let Some(h) = net.peek(at.seg, lo, at.pos + len) {
        net.take(at.seg, h.index);
    }
}

/// Frames that only serve to tell what went before.
const WARM: usize = 40;

/// Never put back to the recording: how long it stays with it.
pub fn free(t: &Trace) -> Report {
    let (mut f, mut r) = (Follow::new(t, WARM), Report::new());
    for k in WARM..t.frames.len() - 1 {
        f.step(k);
        f.compare(k + 1, &mut r);
    }
    for (k, v) in f.lanes {
        r.insert(format!("lanes of {k}"), v);
    }
    r
}

/// A new world from every `every`-th frame, run for one tick.
pub fn stepwise(t: &Trace, every: usize) -> Report {
    let mut r = Report::new();
    for k in (WARM..t.frames.len() - 1).step_by(every) {
        let mut f = Follow::new(t, k);
        f.step(k);
        f.compare(k + 1, &mut r);
        f.compare_handing(k + 1, &mut r);
    }
    r
}

pub fn show(title: &str, r: &Report, notes: usize) {
    println!("== {title}");
    for (k, v) in r {
        println!("  {k:<48} {:>7} seen {:>8.3}% same, first off at {:?}", v.seen, 100.0 * v.share(), v.first);
        v.notes.iter().take(notes).for_each(|n| println!("      {n}"));
    }
}
