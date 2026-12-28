//! Cross-reference checks over a whole bundle, and the summary of a read.

use crate::bundle::*;
use crate::de::Counts;
use crate::model::*;
use crate::names::*;
use std::collections::{BTreeMap, BTreeSet};
use std::fmt;
use tp_base::*;

/// Examples kept per kind of finding.
const EXAMPLES: usize = 3;

#[derive(Clone, Default, Debug)]
pub struct Finding {
    pub count: u64,
    pub examples: Vec<String>,
}
#[derive(Clone, Default, Debug)]
pub struct Findings(pub BTreeMap<String, Finding>);
impl Findings {
    pub(crate) fn add(&mut self, what: impl Into<String>, example: impl FnOnce() -> String) {
        let f = self.0.entry(what.into()).or_default();
        f.count += 1;
        if f.examples.len() < EXAMPLES {
            f.examples.push(example());
        }
    }
    pub fn count(&self, what: &str) -> u64 {
        self.0.get(what).map_or(0, |f| f.count)
    }
}

/// Everything worth knowing about a bundle before trusting it.
#[derive(Default, Debug)]
pub struct Report {
    pub log: ReadLog,
    /// Records by kind; entities by prototype category.
    pub records: BTreeMap<String, u64>,
    /// Things that contradict the format or each other.
    pub anomalies: Findings,
    /// Things that look odd but are genuine game state.
    pub notes: Findings,
    pub references: u64,
}
impl Report {
    /// Nothing was skipped, unknown or contradictory.
    pub fn is_clean(&self) -> bool {
        self.log.bad_line_count == 0 && self.log.drift.is_empty() && self.anomalies.0.is_empty()
    }
}
impl fmt::Display for Report {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        writeln!(f, "records read: {} ({} MB)", self.log.records, self.log.bytes / 1_000_000)?;
        for (kind, n) in &self.records {
            writeln!(f, "  {n:>9}  {kind}")?;
        }
        writeln!(f, "references checked: {}", self.references)?;
        writeln!(f, "lines skipped: {}", self.log.bad_line_count)?;
        for (file, line, message) in &self.log.bad_lines {
            writeln!(f, "  {}:{line}: {message}", file.display())?;
        }
        let d = &self.log.drift;
        let drift: [(&str, &Counts); 4] = [
            ("unresolved names", &d.unresolved),
            ("unknown fields", &d.unknown_fields),
            ("unknown values", &d.unknown_values),
            ("fields without a place in the record", &d.uncarried),
        ];
        for (title, counts) in drift {
            writeln!(f, "{title}: {}", counts.values().sum::<u64>())?;
            for ((place, what), n) in counts {
                writeln!(f, "  {n:>9}  {place}: {what}")?;
            }
        }
        for (title, found) in [("anomalies", &self.anomalies), ("notes", &self.notes)] {
            writeln!(f, "{title}: {}", found.0.values().map(|x| x.count).sum::<u64>())?;
            for (what, x) in &found.0 {
                writeln!(f, "  {:>9}  {what}", x.count)?;
                for e in &x.examples {
                    writeln!(f, "             e.g. {e}")?;
                }
            }
        }
        writeln!(f, "{}", if self.is_clean() { "bundle is clean" } else { "bundle has findings" })
    }
}

/// One entity with a unit number, for resolving references at the end.
struct Known {
    id: u64,
    lines: u8,
    surface: u16,
    train: Option<u64>,
}
/// Prototype category standing on each tile of a chunk.
type Ground = Box<[TypeId; CHUNK_TILES]>;

/// Visitor that gathers a [`Report`].
pub struct Checker<'b> {
    names: &'b Names,
    report: Report,
    by_type: Vec<u64>,
    known: Vec<Known>,
    /// Target unit, line (0 for the entity itself), kind of reference, and the
    /// surface it was made on.
    refs: Vec<(u64, u8, &'static str, u16)>,
    // the surface being read
    surface: u16,
    last_id: u64,
    seen_unnumbered: bool,
    chunks: BTreeSet<(i32, i32)>,
    ground: BTreeMap<(i32, i32), Ground>,
    pools_used: BTreeSet<u64>,
    pools: BTreeSet<u64>,
    /// Pieces that say they are in each segment.
    rail_segments: BTreeMap<u64, u64>,
    // whole bundle
    electric_used: BTreeSet<u64>,
    electric: BTreeSet<u64>,
    trains: BTreeMap<u64, Vec<u64>>,
    // --- since format 3 ---
    /// Creatures by the group they say they are in, and the groups there are.
    in_group: BTreeMap<u64, Vec<u64>>,
    groups: BTreeMap<u64, Vec<u64>>,
    /// Surface index to unit groups and pollution read.
    enemies: BTreeMap<u32, (u64, f64)>,
}

/// Lines a belt piece has.
fn line_count(kind: &str) -> usize {
    match kind {
        "underground-belt" | "lane-splitter" => 4,
        "splitter" => 8,
        _ => 2,
    }
}

impl<'b> Checker<'b> {
    pub fn new(names: &'b Names) -> Self {
        Checker {
            names,
            report: Report::default(),
            by_type: vec![0; names.types.len()],
            known: Vec::new(),
            refs: Vec::new(),
            surface: 0,
            last_id: 0,
            seen_unnumbered: false,
            chunks: BTreeSet::new(),
            ground: BTreeMap::new(),
            pools_used: BTreeSet::new(),
            pools: BTreeSet::new(),
            rail_segments: BTreeMap::new(),
            electric_used: BTreeSet::new(),
            electric: BTreeSet::new(),
            trains: BTreeMap::new(),
            in_group: BTreeMap::new(),
            groups: BTreeMap::new(),
            enemies: BTreeMap::new(),
        }
    }

    fn count(&mut self, kind: &str) {
        match self.report.records.get_mut(kind) {
            Some(n) => *n += 1,
            None => drop(self.report.records.insert(kind.into(), 1)),
        }
    }
    fn refer(&mut self, kind: &'static str, r: Ref) {
        if let Ref::Unit(u) = r {
            self.refs.push((u, 0, kind, self.surface));
        }
    }

    /// Checks that need the whole surface, run when the next one starts.
    fn end_surface(&mut self) {
        for id in self.pools_used.difference(&self.pools) {
            self.report.anomalies.add("fluid pool does not exist", || format!("pool {id}"));
        }
        for id in self.rail_segments.keys() {
            self.report.anomalies.add("rail segment does not exist", || format!("segment {id}"));
        }
        self.rail_segments.clear();
        // A group also lists the members of groups inside it.
        for (id, units) in std::mem::take(&mut self.in_group) {
            let listed = self.groups.get(&id);
            if !units.iter().all(|u| listed.is_some_and(|l| l.binary_search(u).is_ok())) {
                self.report.anomalies.add("creatures and their group disagree", || format!("group {id}"));
            }
        }
        self.groups.clear();
        self.pools.clear();
        self.pools_used.clear();
        self.chunks.clear();
        self.ground.clear();
        self.last_id = 0;
        self.seen_unnumbered = false;
    }

    fn entity(&mut self, at: &At<'_>, e: &Entity<'_>) {
        let names = self.names;
        let kind = names.types.name(e.kind.0);
        let place = || format!("{} {}, line {}", names.entities.name(e.proto.0), e.id.unwrap_or(0), at.line);
        let bad = &mut self.report.anomalies;
        if let Some(n) = self.by_type.get_mut(e.kind.idx()) {
            *n += 1;
        }
        if e.proto.is_some() && names.type_of(e.proto) != e.kind {
            bad.add("type differs from the prototype's", place);
        }
        let (cx, cy) = e.pos.chunk();
        let solid = e.proto.is_some() && names.protos.entities[e.proto.idx()].solid;
        if !self.chunks.contains(&(cx, cy)) {
            // Creatures and scenery at the rim do reach past it.
            let to = if solid { &mut *bad } else { &mut self.report.notes };
            to.add(format!("{kind} outside the generated chunks"), place);
        }
        match e.id {
            Some(id) => {
                if id <= self.last_id || self.seen_unnumbered {
                    bad.add("unit number out of order", place);
                }
                self.last_id = id;
                let lines = if let Class::Belt(b) = &e.class { b.lines.len() as u8 } else { 0 };
                let train = if let Class::RollingStock(s) = &e.class { s.train } else { None };
                self.known.push(Known { id, lines, surface: self.surface, train });
            }
            None => self.seen_unnumbered = true,
        }
        if let Some(b) = &e.body {
            for inv in &b.inventories {
                for row in &inv.slots {
                    if row.lead < 1 || row.lead as u32 > inv.size {
                        bad.add("stack outside its inventory", place);
                    }
                    if row.count == 0 {
                        bad.add("empty stack", place);
                    }
                }
            }
            for f in &b.fluids {
                self.pools_used.extend(f.segment);
                if f.amount < 0.0 || (f.segment.is_none() && f.amount > f.capacity * 1.001) {
                    bad.add("more fluid than fits", place);
                }
            }
            self.electric_used.extend(&b.electric_networks);
        }
        if let (Some(id), Class::Creature(Creature { creature: Some(c), .. })) = (e.id, &e.class) {
            if let Some(g) = c.group {
                self.in_group.entry(g).or_default().push(id);
            }
        }
        if let Class::Rail(Rail { rail_segment: Some(s), .. }) = &e.class {
            *self.rail_segments.entry(*s).or_default() += 1;
        }
        if let Class::Belt(b) = &e.class {
            if line_count(kind) != b.lines.len() {
                bad.add(format!("{kind} with {} lines", b.lines.len()), place);
            }
            let buried_exit = b.belt_to_ground_type == Some(Flow::Output);
            for (i, line) in b.lines.iter().enumerate() {
                let mut last = i32::MIN;
                for row in &line.items {
                    if row.lead < 0 || row.lead > line.len {
                        bad.add("item beyond the end of its line", || format!("{} of {}, {}", row.lead, line.len, place()));
                    }
                    if row.lead < last {
                        bad.add("items out of order on a line", place);
                    } else if last != i32::MIN && row.lead - last < 64 {
                        self.report.notes.add("neighbouring belt items closer than 64", || {
                            format!("{} apart, line {} of {}", row.lead - last, i + 1, place())
                        });
                    }
                    last = row.lead;
                }
                if buried_exit && i >= 2 && !line.items.is_empty() {
                    bad.add("items on the buried run of an exit piece", place);
                }
                for l in line.input_lines.iter().chain(&line.output_lines) {
                    self.refs.push((l.unit, l.line.max(1), "belt line", self.surface));
                }
            }
        }
        if solid {
            self.stand(e, kind, &place);
        }
        let (refs, on) = (&mut self.refs, self.surface);
        e.for_each_ref(&mut |field, r| {
            if let Ref::Unit(u) = r {
                refs.push((u, 0, field, on));
            }
        });
    }

    /// Claims the tiles of a building and reports any already taken.
    fn stand(&mut self, e: &Entity<'_>, kind: &str, place: &dyn Fn() -> String) {
        // As the building stands, already turned.
        let Some((w, h)) = e.body.as_ref().and_then(|b| b.tiles.as_ref()).map(|t| (t.a, t.b)) else { return };
        let table = self.names.protos.entities[e.proto.idx()].size(e.dir);
        if table != (w, h) {
            let sizes = || format!("{w}x{h}, table {}x{}: {}", table.0, table.1, place());
            self.report.anomalies.add(format!("{kind} footprint differs from the prototype table"), sizes);
        }
        let corner = |at: i32, size: i32| (at - size * FX / 2 + FX / 2).div_euclid(FX);
        let (x0, y0) = (corner(e.pos.x, w), corner(e.pos.y, h));
        let mut other = None;
        for y in y0..y0 + h {
            for x in x0..x0 + w {
                let chunk = (x.div_euclid(CHUNK), y.div_euclid(CHUNK));
                let ground = self.ground.entry(chunk).or_insert_with(|| Box::new([TypeId::NONE; CHUNK_TILES]));
                let tile = &mut ground[(y.rem_euclid(CHUNK) * CHUNK + x.rem_euclid(CHUNK)) as usize];
                if tile.is_some() {
                    other = Some(*tile);
                }
                *tile = e.kind;
            }
        }
        if let Some(o) = other {
            let first = self.names.types.name(o.0);
            self.report.anomalies.add(format!("{kind} on the same tile as {first}"), place);
        }
    }

    /// Resolves what could only be resolved with everything read.
    pub fn finish(mut self, log: ReadLog) -> Report {
        self.end_surface();
        self.known.sort_unstable_by_key(|k| k.id);
        let bad = &mut self.report.anomalies;
        for w in self.known.windows(2).filter(|w| w[0].id == w[1].id) {
            bad.add("unit number used twice", || w[0].id.to_string());
        }
        for &(id, line, kind, surface) in &self.refs {
            match self.known.binary_search_by_key(&id, |k| k.id) {
                Err(_) => bad.add(format!("{kind} points at a missing entity"), || format!("unit {id}")),
                Ok(i) => {
                    let k = &self.known[i];
                    if line > k.lines {
                        bad.add(format!("{kind} points at a missing line"), || format!("line {line} of unit {id}"));
                    }
                    if k.surface != surface && surface != 0 {
                        bad.add(format!("{kind} points at another surface"), || format!("unit {id}"));
                    }
                }
            }
        }
        for id in self.electric_used.difference(&self.electric) {
            bad.add("electric network does not exist", || format!("network {id}"));
        }
        let mut stock: BTreeMap<u64, Vec<u64>> = BTreeMap::new();
        for k in &self.known {
            if let Some(t) = k.train {
                stock.entry(t).or_default().push(k.id);
            }
        }
        self.trains.values_mut().for_each(|c| c.sort_unstable());
        for id in stock.keys().chain(self.trains.keys()).collect::<BTreeSet<_>>() {
            if stock.get(id) != self.trains.get(id) {
                bad.add("train and its carriages disagree", || format!("train {id}"));
            }
        }
        for (i, n) in self.by_type.iter().enumerate().filter(|e| *e.1 > 0) {
            self.report.records.insert(format!("entity: {}", self.names.types.name(i as u16)), *n);
        }
        self.report.references = self.refs.len() as u64;
        self.report.log = log;
        self.report
    }
}

impl Visitor for Checker<'_> {
    fn record(&mut self, at: &At<'_>, record: &Record<'_>) -> Result<(), String> {
        match record {
            Record::Surface(s) => {
                self.end_surface();
                // 0 marks the global files.
                self.surface = s.index as u16;
                self.count("surface");
            }
            Record::Tiles(t) => {
                if !self.chunks.insert((t.cx, t.cy)) {
                    self.report.anomalies.add("chunk listed twice", || format!("{}, {}", t.cx, t.cy));
                }
                self.count("tile chunk");
                self.enemies.entry(self.surface as u32).or_default().1 += t.pollution;
            }
            Record::Ore(o) => {
                self.count("ore chunk");
                for ore in o.resources.iter().flat_map(|r| &r.1) {
                    if Pos::new(ore.x, ore.y).chunk() != (o.cx, o.cy) {
                        self.report.anomalies.add("ore outside its chunk", || format!("line {}", at.line));
                    }
                }
            }
            Record::Entity(e) => self.entity(at, e),
            Record::FluidSegment(f) => {
                self.count("fluid pool");
                self.pools.insert(f.id);
                if f.amount > f.capacity * 1.001 {
                    self.report.anomalies.add("more fluid than its pool holds", || format!("pool {}", f.id));
                }
            }
            Record::RailSegment(r) => {
                self.count("rail segment");
                r.rails.iter().for_each(|x| self.refer("rail segment", *x));
                for e in &r.ends {
                    [e.rail, e.in_signal, e.out_signal, e.stop].into_iter().flatten().for_each(|x| self.refer("rail segment end", x));
                }
                if self.rail_segments.remove(&r.id) != Some(r.rails.len() as u64) {
                    self.report.anomalies.add("rail segment and its pieces disagree", || format!("segment {}", r.id));
                }
            }
            Record::RailCrossing(r) => {
                self.count("rail crossing");
                self.refer("rail crossing", Ref::Unit(r.a));
                self.refer("rail crossing", Ref::Unit(r.b));
            }
            Record::UnitGroup(g) => {
                self.count("unit group");
                self.enemies.entry(self.surface as u32).or_default().0 += 1;
                g.members.iter().for_each(|r| self.refer("unit group", *r));
                let mut members: Vec<u64> = g.members.iter().filter_map(|r| r.unit()).collect();
                members.sort_unstable();
                self.groups.insert(g.id, members);
            }
            Record::Force(f) => {
                self.surface = 0;
                self.count("force");
                for (index, s) in f.surfaces.iter() {
                    let sum = s.evolution_by_time + s.evolution_by_pollution + s.evolution_by_killing_spawners;
                    // All 0 in format 2, which does not have them.
                    if sum > 0.0 && (sum / (1.0 + sum) - s.evolution).abs() > 1e-5 {
                        self.report.anomalies.add("evolution does not follow from its parts", || format!("surface {index}"));
                    }
                }
            }
            Record::Train(t) => {
                self.count("train");
                self.trains.insert(t.id, t.carriages.iter().filter_map(|r| r.unit()).collect());
                let ends = [&t.front_end, &t.back_end].into_iter().flatten().filter_map(|e| e.rail);
                let one = [t.station, t.signal, t.path_end_stop].into_iter().flatten();
                let joints = t.carriage_track.iter().flat_map(|c| [c.front.rail, c.back.rail]);
                for r in ends.chain(one).chain(joints).chain(t.rails.iter().copied()).chain(t.path.iter().flat_map(|p| p.rails.iter().copied())) {
                    self.refer("train", r);
                }
            }
            Record::LogisticNetwork(n) => {
                self.count("logistic network");
                n.cells.iter().for_each(|r| self.refer("logistic cell", *r));
            }
            Record::CircuitNetwork(n) => {
                self.count("circuit network");
                n.members.iter().for_each(|m| self.refer("circuit member", m.entity));
            }
            Record::ElectricNetwork(n) => {
                self.count("electric network");
                self.electric.insert(n.id);
            }
            Record::Platform(p) => {
                self.count("platform");
                p.hub.iter().for_each(|r| self.refer("platform hub", *r));
            }
            Record::Player(_) => self.count("player"),
            Record::Charted(_) => self.count("charted surface"),
            Record::Pod(p) => {
                self.count("cargo pod");
                self.refer("cargo pod", Ref::Unit(p.id));
                p.origin.iter().for_each(|r| self.refer("cargo pod origin", *r));
            }
            Record::Requests(r) => {
                self.count("requests by location");
                self.refer("requests by location", Ref::Unit(r.id));
            }
            Record::Combat(c) => {
                self.count("combat data");
                let names = self.names;
                for (proto, e) in c.entities.iter().filter(|e| e.0.is_some()) {
                    if names.type_of(*proto) != e.kind {
                        self.report.anomalies.add("combat type differs from the prototype's", || names.entities.name(proto.0).into());
                    }
                    // A share here; 100 would be the other file's percent.
                    if e.resistances.iter().any(|r| r.1.percent > 1.0) {
                        self.report.anomalies.add("resistance above 1", || names.entities.name(proto.0).into());
                    }
                }
            }
            Record::Space(m) => {
                self.count("space data");
                for (route, c) in m.connections.iter() {
                    let ends = [c.from, c.to];
                    if c.length <= 0.0 || !ends.iter().all(|e| m.locations.iter().any(|l| l.0 == *e)) {
                        let name = || self.names.routes.name(route.0 as u16).to_string();
                        self.report.anomalies.add("space connection without two ends or length", name);
                    }
                }
            }
            Record::Rules(_) => self.count("map rules"),
        }
        Ok(())
    }
}

/// Read a bundle and check everything about it.
pub fn check(bundle: &Bundle, on_bad: OnBadLine) -> Result<Report, ImportError> {
    let mut c = Checker::new(&bundle.names);
    let log = bundle.read(on_bad, &mut c)?;
    // The game's own totals, since format 3.
    for s in bundle.manifest["surfaces"].as_array().into_iter().flatten() {
        let (groups, pollution) = c.enemies.get(&(s["index"].as_u64().unwrap_or(0) as u32)).copied().unwrap_or_default();
        let name = || s["name"].to_string();
        if s["unit_groups"].as_u64().is_some_and(|n| n != groups) {
            c.report.anomalies.add("unit groups differ from the manifest's count", name);
        }
        // Summed there in another order.
        if s["pollution"].as_f64().is_some_and(|p| (p - pollution).abs() > 1e-6 * p.max(1.0)) {
            c.report.anomalies.add("pollution differs from the manifest's total", name);
        }
    }
    Ok(c.finish(log))
}
