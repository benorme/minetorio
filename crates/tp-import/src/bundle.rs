//! Streaming reader of an export bundle (`exporter/FORMAT.md`).
//!
//! [`Bundle::open`] loads the name tables; [`Bundle::read`] then hands every
//! record to a [`Visitor`] in a fixed order: for each surface its properties,
//! ground, ore, entities (file order), fluid pools, rail segments, rail
//! crossings and unit groups, then forces, trains, logistic, circuit and electric
//! networks, platforms, players, cargo pods, requests per location, combat and
//! space data and the map rules. One line is in memory at a time.
//!
//! Unit groups, pods, requests, combat and space data exist since format 3 and
//! are left out of an older bundle.

use crate::de::{self, Cx, De, Drift};
use crate::model::*;
use crate::names::Names;
use serde_json::Value;
use std::fmt;
use std::fs::File;
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};

/// Oldest version of `FORMAT.md` this reads.
pub const FORMAT: i64 = 2;
/// Newest version this reads; later versions are supersets of `FORMAT`.
pub const FORMAT_NEWEST: i64 = 3;

#[derive(Debug)]
pub enum ImportError {
    Io { file: PathBuf, error: std::io::Error },
    /// A line, or a whole document (line 0), that does not follow the format.
    Bad { file: PathBuf, line: u64, message: String },
    /// The visitor asked to stop.
    Stopped { file: PathBuf, line: u64, message: String },
}
impl fmt::Display for ImportError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            ImportError::Io { file, error } => write!(f, "{}: {error}", file.display()),
            ImportError::Bad { file, line: 0, message } => write!(f, "{}: {message}", file.display()),
            ImportError::Bad { file, line, message } | ImportError::Stopped { file, line, message } => {
                write!(f, "{}:{line}: {message}", file.display())
            }
        }
    }
}
impl std::error::Error for ImportError {}

/// One surface as listed in `manifest.json`.
#[derive(Clone, Debug)]
pub struct SurfaceEntry {
    pub index: u32,
    pub name: String,
    pub folder: PathBuf,
}

pub struct Bundle {
    pub root: PathBuf,
    /// Version of `FORMAT.md` it was written in.
    pub format: i64,
    /// Tick the state was read at.
    pub tick: u64,
    pub manifest: Value,
    pub surfaces: Vec<SurfaceEntry>,
    pub names: Names,
}

/// Where a record came from.
#[derive(Clone, Copy, Debug)]
pub struct At<'a> {
    pub file: &'a Path,
    /// 1-based; 0 for a whole-file document.
    pub line: u64,
    /// The surface being read; `None` in the global files.
    pub surface: Option<&'a SurfaceEntry>,
}

#[derive(Debug)]
pub enum Record<'a> {
    Surface(Surface<'a>),
    Tiles(TileChunk),
    Ore(OreChunk),
    Entity(Entity<'a>),
    FluidSegment(FluidSegment),
    RailSegment(RailSegment),
    RailCrossing(RailCrossing),
    Force(Force<'a>),
    Train(Train<'a>),
    LogisticNetwork(LogisticNetwork<'a>),
    CircuitNetwork(CircuitNetwork),
    ElectricNetwork(ElectricNetwork),
    Platform(Platform<'a>),
    Player(Player<'a>),
    /// Not in every bundle: see [`Bundle::has_charted`].
    Charted(Charted),
    // since format 3
    UnitGroup(UnitGroup),
    Pod(Pod<'a>),
    Requests(LocationRequests<'a>),
    Combat(Box<Combat<'a>>),
    Space(Box<SpaceMap<'a>>),
    Rules(Rules),
}

/// Receives the records. An `Err` stops the read.
pub trait Visitor {
    fn record(&mut self, at: &At<'_>, record: &Record<'_>) -> Result<(), String>;
}
impl<F: FnMut(&At<'_>, &Record<'_>) -> Result<(), String>> Visitor for F {
    fn record(&mut self, at: &At<'_>, record: &Record<'_>) -> Result<(), String> {
        self(at, record)
    }
}
/// Two visitors, one read.
impl<A: Visitor, B: Visitor> Visitor for (&mut A, &mut B) {
    fn record(&mut self, at: &At<'_>, record: &Record<'_>) -> Result<(), String> {
        self.0.record(at, record)?;
        self.1.record(at, record)
    }
}

/// The files that belong to no surface, in reading order.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Global {
    Forces,
    Trains,
    Logistics,
    Circuits,
    Electric,
    Platforms,
    Players,
    Charted,
    Pods,
    Requests,
    Combat,
    Space,
    /// `map_settings` of the manifest, when it has them.
    Rules,
}
impl Global {
    const ALL: [Global; 13] = [
        Global::Forces,
        Global::Trains,
        Global::Logistics,
        Global::Circuits,
        Global::Electric,
        Global::Platforms,
        Global::Players,
        Global::Charted,
        Global::Pods,
        Global::Requests,
        Global::Combat,
        Global::Space,
        Global::Rules,
    ];
    /// Format version that introduced the file.
    fn since(self) -> i64 {
        match self {
            Global::Pods | Global::Requests | Global::Combat | Global::Space => 3,
            _ => FORMAT,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum OnBadLine {
    Stop,
    /// Skip the line and go on; it is listed in [`ReadLog::bad_lines`].
    Continue,
}

/// Bad lines kept with their message; the rest are only counted.
const BAD_LINES_KEPT: usize = 100;

/// What one read went through.
#[derive(Clone, Default, Debug)]
pub struct ReadLog {
    pub records: u64,
    pub bytes: u64,
    pub drift: Drift,
    pub bad_lines: Vec<(PathBuf, u64, String)>,
    pub bad_line_count: u64,
}

fn read_text(path: &Path) -> Result<String, ImportError> {
    std::fs::read_to_string(path).map_err(|error| ImportError::Io { file: path.into(), error })
}
fn read_json(path: &Path) -> Result<Value, ImportError> {
    let bad = |e: serde_json::Error| ImportError::Bad { file: path.into(), line: e.line() as u64, message: e.to_string() };
    serde_json::from_str(&read_text(path)?).map_err(bad)
}

/// Calls `f` with each non-empty line and its number. Reuses one buffer.
fn lines(path: &Path, mut f: impl FnMut(u64, &[u8]) -> Result<(), ImportError>) -> Result<(), ImportError> {
    let io = |error| ImportError::Io { file: path.into(), error };
    let mut r = BufReader::with_capacity(1 << 18, File::open(path).map_err(io)?);
    let (mut buf, mut n) = (Vec::new(), 0);
    loop {
        buf.clear();
        if r.read_until(b'\n', &mut buf).map_err(io)? == 0 {
            return Ok(());
        }
        n += 1;
        let line = buf.trim_ascii_end();
        if !line.is_empty() {
            f(n, line)?;
        }
    }
}

struct Session<'b, 'v> {
    cx: Cx<'b>,
    on_bad: OnBadLine,
    log: ReadLog,
    visitor: &'v mut dyn Visitor,
}

impl Session<'_, '_> {
    /// Parse one text and hand it on. `R` is the shape on disk.
    fn one<'t, R: De<'t>>(
        &mut self,
        at: &At<'_>,
        text: &'t [u8],
        wrap: fn(R, &Cx) -> Result<Record<'t>, String>,
    ) -> Result<(), ImportError> {
        self.log.bytes += text.len() as u64 + 1;
        let parsed = std::str::from_utf8(text)
            .map_err(|e| e.to_string())
            .and_then(|s| de::from_str::<R>(s, &self.cx).map_err(|e| column_only(&e)))
            .and_then(|raw| wrap(raw, &self.cx));
        match parsed {
            Ok(record) => {
                self.log.records += 1;
                let stopped = |message| ImportError::Stopped { file: at.file.into(), line: at.line, message };
                self.visitor.record(at, &record).map_err(stopped)
            }
            Err(message) if self.on_bad == OnBadLine::Continue => {
                self.log.bad_line_count += 1;
                if self.log.bad_lines.len() < BAD_LINES_KEPT {
                    self.log.bad_lines.push((at.file.into(), at.line, message));
                }
                Ok(())
            }
            Err(message) => Err(ImportError::Bad { file: at.file.into(), line: at.line, message }),
        }
    }
}

/// The parser counts lines within the text it was given, which is always one
/// line; only the column means something.
fn column_only(e: &serde_json::Error) -> String {
    let text = e.to_string();
    match text.rfind(" at line ") {
        Some(i) => format!("{} at column {}", &text[..i], e.column()),
        None => text,
    }
}

/// Reads a `.jsonl` file whose lines are `R`, passed on through `wrap`.
macro_rules! stream {
    ($s:expr, $file:expr, $surface:expr, $wrap:expr) => {{
        let (file, surface, s) = ($file, $surface, &mut *$s);
        lines(&file, |line, text| s.one(&At { file: &file, line, surface }, text, $wrap))
    }};
}

/// Reads a file that is a single `R`.
macro_rules! document {
    ($s:expr, $file:expr, $surface:expr, $wrap:expr) => {{
        let file = $file;
        let text = read_text(&file)?;
        $s.one(&At { file: &file, line: 0, surface: $surface }, text.as_bytes(), $wrap)
    }};
}

impl Bundle {
    pub fn open(root: impl AsRef<Path>) -> Result<Bundle, ImportError> {
        let root = root.as_ref();
        let path = root.join("manifest.json");
        let manifest = read_json(&path)?;
        let bad = |message: String| ImportError::Bad { file: path.clone(), line: 0, message };
        // Format 3 only adds files and fields to format 2, so both are read.
        let format = manifest["format"].as_i64().filter(|f| (FORMAT..=FORMAT_NEWEST).contains(f));
        let format = format.ok_or_else(|| {
            bad(format!("format {} is not supported, expected {FORMAT} to {FORMAT_NEWEST}", manifest["format"]))
        })?;
        if manifest["mode"].as_str() != Some("export") {
            return Err(bad(format!("mode {} is not an export", manifest["mode"])));
        }
        let tick = manifest["tick"].as_u64().ok_or_else(|| bad("no tick".into()))?;
        let mut surfaces = Vec::new();
        for s in manifest["surfaces"].as_array().into_iter().flatten() {
            let entry = s["index"].as_u64().zip(s["name"].as_str()).zip(s["folder"].as_str());
            let ((index, name), folder) = entry.ok_or_else(|| bad("a surface lacks index, name or folder".into()))?;
            let folder = root.join("surfaces").join(folder);
            surfaces.push(SurfaceEntry { index: index as u32, name: name.into(), folder });
        }

        // Records refer to forces by name, so the list is needed up front.
        #[derive(serde::Deserialize)]
        struct Name {
            name: String,
        }
        let mut forces = Vec::new();
        let file = root.join("forces.jsonl");
        lines(&file, |line, text| {
            let bad = |e: serde_json::Error| ImportError::Bad { file: file.clone(), line, message: column_only(&e) };
            forces.push(serde_json::from_slice::<Name>(text).map_err(bad)?.name);
            Ok(())
        })?;
        if forces.len() >= u8::MAX as usize {
            return Err(ImportError::Bad { file, line: 0, message: "too many forces".into() });
        }

        let defines = read_json(&root.join("defines.json"))?;
        let file = root.join("prototypes.json");
        let footprints = read_json(&root.join("footprints.json"))?;
        // --- combat ---
        let combat = if format >= 3 { Some(read_json(&root.join("combat.json"))?) } else { None };
        let combat = combat.as_ref().map(|c| (c, &manifest["map_settings"]));
        let names = Names::new(&read_text(&file)?, &defines, &footprints, &forces, combat)
            .map_err(|message| ImportError::Bad { file, line: 0, message })?
            .lit(&manifest["daylight"]);
        Ok(Bundle { root: root.into(), format, tick, manifest, surfaces, names })
    }

    /// Whether it says what each force has seen of the map.
    pub fn has_charted(&self) -> bool {
        self.root.join("charted.jsonl").is_file()
    }

    /// Reads the whole bundle in order.
    pub fn read(&self, on_bad: OnBadLine, visitor: &mut dyn Visitor) -> Result<ReadLog, ImportError> {
        let mut s = Session { cx: Cx::new(&self.names), on_bad, log: ReadLog::default(), visitor };
        for surface in &self.surfaces {
            self.surface(surface, &mut s)?;
        }
        for part in Global::ALL {
            self.global(part, &mut s)?;
        }
        s.log.drift = s.cx.drift.into_inner();
        Ok(s.log)
    }

    /// Reads one of the global files alone, for what is needed ahead of its
    /// turn.
    pub fn read_global(&self, part: Global, visitor: &mut dyn Visitor) -> Result<(), ImportError> {
        let mut s = Session { cx: Cx::new(&self.names), on_bad: OnBadLine::Stop, log: ReadLog::default(), visitor };
        self.global(part, &mut s)
    }

    fn global(&self, part: Global, s: &mut Session<'_, '_>) -> Result<(), ImportError> {
        if part.since() > self.format {
            return Ok(());
        }
        let file = |n: &str| self.root.join(n);
        match part {
            Global::Forces => stream!(s, file("forces.jsonl"), None, |r, _| Ok(Record::Force(r))),
            Global::Trains => stream!(s, file("trains.jsonl"), None, |r, _| Ok(Record::Train(r))),
            Global::Logistics => stream!(s, file("logistics.jsonl"), None, |r, _| Ok(Record::LogisticNetwork(r))),
            Global::Circuits => stream!(s, file("circuits.jsonl"), None, |r, _| Ok(Record::CircuitNetwork(r))),
            Global::Electric => stream!(s, file("electric.jsonl"), None, |r, _| Ok(Record::ElectricNetwork(r))),
            Global::Platforms => stream!(s, file("platforms.jsonl"), None, |r, _| Ok(Record::Platform(r))),
            Global::Players => stream!(s, file("players.jsonl"), None, |r, _| Ok(Record::Player(r))),
            Global::Charted if !self.has_charted() => Ok(()),
            Global::Charted => stream!(s, file("charted.jsonl"), None, |r, _| Ok(Record::Charted(r))),
            Global::Pods => stream!(s, file("pods.jsonl"), None, |r, _| Ok(Record::Pod(r))),
            Global::Requests => stream!(s, file("requests.jsonl"), None, |r, _| Ok(Record::Requests(r))),
            Global::Combat => document!(s, file("combat.json"), None, |r, _| Ok(Record::Combat(r))),
            Global::Space => document!(s, file("space.json"), None, |r, _| Ok(Record::Space(r))),
            Global::Rules => match &self.manifest["map_settings"] {
                Value::Null => Ok(()),
                v => {
                    let at = At { file: &file("manifest.json"), line: 0, surface: None };
                    s.one(&at, v.to_string().as_bytes(), |r, _| Ok(Record::Rules(r)))
                }
            },
        }
    }

    fn surface(&self, entry: &SurfaceEntry, s: &mut Session<'_, '_>) -> Result<(), ImportError> {
        let (file, on) = (|n: &str| entry.folder.join(n), Some(entry));
        document!(s, file("surface.json"), on, |r, _| Ok(Record::Surface(r)))?;
        stream!(s, file("tiles.jsonl"), on, |r, _| TileChunk::from_raw(r).map(Record::Tiles))?;
        stream!(s, file("resources.jsonl"), on, |r, _| Ok(Record::Ore(r)))?;
        stream!(s, file("entities.jsonl"), on, |r, cx| Entity::from_raw(r, cx).map(Record::Entity))?;
        stream!(s, file("fluids.jsonl"), on, |r, _| Ok(Record::FluidSegment(r)))?;
        stream!(s, file("rail_segments.jsonl"), on, |r, _| Ok(Record::RailSegment(r)))?;
        stream!(s, file("rail_crossings.jsonl"), on, |r, _| Ok(Record::RailCrossing(r)))?;
        if self.format < 3 {
            return Ok(());
        }
        stream!(s, file("unit_groups.jsonl"), on, |r, _| Ok(Record::UnitGroup(r)))
    }
}
