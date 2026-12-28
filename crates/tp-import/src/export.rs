//! Turns the raw output of the exporter mod (`exporter/mod`) into the bundle
//! that [`crate::Bundle`] reads.
//!
//! The same work as `exporter/assemble.py`, for a player's computer, where
//! there is no Python. The script is the reference: from the same raw files
//! both write the same bytes. What the files hold is in `exporter/FORMAT.md`.
//!
//! Large files are cut into parts at line ends. Workers read, tidy and digest
//! the parts; the calling thread puts the results together in order, so the
//! number of threads changes nothing but the time.

mod census;
mod digest;
mod json;
mod pool;
mod rail;

use json::{Form, Json, Number, Object};
use rail::{Piece, Track};
use std::cmp::Ordering;
use std::collections::{HashMap, HashSet};
use std::fmt;
use std::fs::File;
use std::io::{BufWriter, Read, Seek, SeekFrom, Write};
use std::path::{Component, Path, PathBuf};
use std::sync::atomic::{AtomicU32, AtomicU64, Ordering::Relaxed};

/// How the caller follows the work and ends it early.
pub struct Watch<'a> {
    /// Share done, in thousandths, 0 to 1000.
    pub done: &'a AtomicU32,
    /// Not zero: give up. Looked at many times a second.
    pub stop: &'a AtomicU32,
}

#[derive(Debug)]
pub enum ExportError {
    /// `Watch::stop` was set.
    Stopped,
    /// A file could not be read or written; a full disk is `ErrorKind::StorageFull`.
    Io { file: PathBuf, error: std::io::Error },
    /// A line, or a whole document (line 0), that is not what the mod writes.
    Bad { file: PathBuf, line: u64, message: String },
}
impl fmt::Display for ExportError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            ExportError::Stopped => f.write_str("stopped"),
            ExportError::Io { file, error } => write!(f, "{}: {error}", file.display()),
            ExportError::Bad { file, line: 0, message } => write!(f, "{}: {message}", file.display()),
            ExportError::Bad { file, line, message } => write!(f, "{}:{line}: {message}", file.display()),
        }
    }
}
impl std::error::Error for ExportError {}

type Res<T> = Result<T, ExportError>;

fn io(file: &Path) -> impl Fn(std::io::Error) -> ExportError + '_ {
    move |error| ExportError::Io { file: file.into(), error }
}
fn bad(file: &Path, line: u64, message: impl Into<String>) -> ExportError {
    ExportError::Bad { file: file.into(), line, message: message.into() }
}

/// Bytes of a large file that one worker takes at a time.
const PART: u64 = 1 << 20;

/// Threads for the workers. With the calling thread two of the computer's are
/// left alone, for the game that shows how far this is.
fn workers() -> usize {
    std::thread::available_parallelism().map_or(1, |n| n.get()).saturating_sub(3).max(1)
}

/// What is done with a file.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum How {
    /// The game's own data dump: digested, and kept as it is.
    Dump,
    /// One JSON document.
    Document,
    /// One record per line, in the order they come.
    Lines,
    /// Entities of the surface with this place in the manifest: sorted, with
    /// what other files need gathered on the way.
    Entities(usize),
    /// Trains, whose carriages are put on the track.
    Trains,
}

struct Source {
    from: PathBuf,
    to: PathBuf,
    how: How,
    size: u64,
}

/// Bytes `from..to` of a source: the lines that begin there.
struct Part {
    source: usize,
    from: u64,
    to: u64,
}

struct Surface {
    index: Json<'static>,
    folder: PathBuf,
}

/// What the trains need: all track, and every `joint_distance` by name.
type Rails<'r> = (&'r Track, &'r HashMap<String, f64>);

/// What a worker makes of a part.
#[derive(Default)]
struct Made {
    text: Vec<u8>,
    rows: Vec<Row>,
    /// Names of the entities that have no number, each once.
    names: Vec<String>,
    pods: Vec<u8>,
    requests: Vec<u8>,
    pieces: Vec<Piece>,
    /// `combat.json`, `space.json` and every `joint_distance`.
    digest: Option<(Vec<u8>, Vec<u8>, HashMap<String, f64>)>,
}

/// One entity in a part's text, with what it is sorted by.
struct Row {
    key: Key,
    start: usize,
    end: usize,
}

#[derive(Clone, Copy)]
enum Key {
    Id(Number),
    /// Entities without a unit number (trees, rocks) go last, by place: y, x,
    /// and the name's place in `Made::names`.
    At(Number, Number, usize),
}

struct Job<'a> {
    raw: &'a Path,
    watch: &'a Watch<'a>,
    sources: Vec<Source>,
    surfaces: Vec<Surface>,
    /// Names of the entities that are in the save.
    in_use: HashSet<String>,
    destinations: Vec<(Number, String)>,
    read: AtomicU64,
    total: u64,
}

/// Writes the bundle of the raw folder `raw`, with the game's dumps in
/// `script_output`, into the folder `bundle`. A bundle that is not finished
/// stays behind on an error or a stop; the caller deletes it.
pub fn assemble(raw: &Path, script_output: &Path, bundle: &Path, watch: &Watch) -> Res<()> {
    watch.done.store(0, Relaxed);
    std::fs::create_dir_all(bundle).map_err(io(bundle))?;
    let manifest_file = raw.join("manifest.json");
    let manifest = tidied(&manifest_file, &bundle.join("manifest.json"), watch)?;
    let manifest = parse(&manifest, &manifest_file, watch)?;
    let mode = manifest.get("mode").and_then(Json::as_str);
    if mode != Some("export") {
        return Err(bad(&manifest_file, 0, format!("mode {} is not an export", mode.unwrap_or("(none)"))));
    }
    let job = Job::new(raw, script_output, bundle, &manifest, watch)?;

    // Only this function's own folder is cleared.
    let _ = std::fs::remove_dir_all(bundle.join("surfaces"));
    for s in &job.surfaces {
        let folder = bundle.join("surfaces").join(&s.folder);
        std::fs::create_dir_all(&folder).map_err(io(&folder))?;
    }

    // The trains wait for all track.
    let trains: Vec<Part> = job.parts(|how| how == How::Trains);
    let others: Vec<Part> = job.parts(|how| how != How::Trains);
    let mut gathered = Gathered::default();
    let threads = workers();
    let mut out: Option<BufWriter<File>> = None;
    let work = |part: &Part| job.work(part, None);
    let take = |part: &Part, made: Made| job.take(part, made, &mut out, &mut gathered);
    pool::in_order(&others, threads, threads * 4, watch.stop, work, take)?;

    let Gathered { track, of_surface, joint_distance, pods, requests, .. } = gathered;
    save(&bundle.join("pods.jsonl"), &pods)?;
    save(&bundle.join("requests.jsonl"), &requests)?;
    let ranges: Vec<_> = of_surface.iter().enumerate().collect();
    let stopped = || watch.stop.load(Relaxed) != 0;
    let crossings = |(_, range): &(usize, &std::ops::Range<usize>)| {
        let rows = rail::crossings(&track.pieces[(*range).clone()], stopped).ok_or(ExportError::Stopped)?;
        Ok(lines(&rows, Form::Plain))
    };
    pool::in_order(&ranges, threads, usize::MAX, watch.stop, crossings, |(surface, _), text| {
        save(&bundle.join("surfaces").join(&job.surfaces[*surface].folder).join("rail_crossings.jsonl"), &text)
    })?;
    let work = |part: &Part| job.work(part, Some((&track, &joint_distance)));
    let mut none = Gathered::default();
    let take = |part: &Part, made: Made| job.take(part, made, &mut out, &mut none);
    pool::in_order(&trains, threads, threads * 4, watch.stop, work, take)?;

    let file = bundle.join("locale.json");
    save(&file, &census::locale(script_output, watch)?)?;
    let file = bundle.join("forces.jsonl");
    let forces = read_text(&file)?;
    let forces = forces.lines().zip(1..).map(|(l, n)| parse_line(l, &file, n, watch)).collect::<Res<Vec<_>>>()?;
    let text = census::census(&manifest, &forces).map_err(|e| bad(&manifest_file, 0, e))?;
    save(&bundle.join("census.json"), &text)?;
    if stopped() {
        return Err(ExportError::Stopped);
    }
    watch.done.store(1000, Relaxed);
    Ok(())
}

// --- the plan ----------------------------------------------------------------------------------

const PER_SURFACE: [&str; 5] = ["tiles", "resources", "fluids", "rail_segments", "unit_groups"];
const GLOBAL: [&str; 6] = ["forces", "platforms", "circuits", "electric", "logistics", "players"];
/// Not every exporter writes it: the land each force has seen.
const CHARTED: &str = "charted.jsonl";

impl<'a> Job<'a> {
    fn new(raw: &'a Path, script_output: &Path, bundle: &Path, manifest: &Json, watch: &'a Watch<'a>) -> Res<Job<'a>> {
        let manifest_file = raw.join("manifest.json");
        let bad = |message: &str| bad(&manifest_file, 0, message);
        let mut surfaces = Vec::new();
        let mut in_use = HashSet::new();
        for s in manifest.get("surfaces").map_or(&[][..], Json::list) {
            let index = s.get("index").and_then(Json::number).ok_or_else(|| bad("a surface without its index"))?;
            let folder = s.get("folder").and_then(Json::as_str).ok_or_else(|| bad("a surface without its folder"))?;
            let folder = PathBuf::from(folder);
            // One plain name: nothing is written outside the bundle.
            let mut parts = folder.components();
            if !matches!((parts.next(), parts.next()), (Some(Component::Normal(_)), None)) {
                return Err(bad("a surface's folder is not a plain name"));
            }
            surfaces.push(Surface { index: Json::Number(index), folder });
            in_use.extend(s.get("by_name").into_iter().flat_map(|n| n.object().iter()).map(|(k, _)| k.to_string()));
        }

        let defines_file = raw.join("defines.json");
        let defines = read_text(&defines_file)?;
        let defines = parse(&defines, &defines_file, watch)?;
        let kinds = defines.get("cargo_destination").and_then(Json::as_object);
        let kinds = kinds.ok_or_else(|| self::bad(&defines_file, 0, "no cargo_destination"))?;
        let destinations = kinds.iter().filter_map(|(name, n)| Some((n.number()?, name.to_string()))).collect();

        let mut sources = Vec::new();
        let mut add = |from: PathBuf, to: PathBuf, how: How| -> Res<()> {
            let size = std::fs::metadata(&from).map_err(io(&from))?.len();
            sources.push(Source { from, to, how, size });
            Ok(())
        };
        add(script_output.join("data-raw-dump.json"), bundle.join("prototypes.json"), How::Dump)?;
        for (i, s) in surfaces.iter().enumerate() {
            let (from, to) = (raw.join("surfaces").join(&s.folder), bundle.join("surfaces").join(&s.folder));
            add(from.join("surface.json"), to.join("surface.json"), How::Document)?;
            for name in PER_SURFACE.map(|n| format!("{n}.jsonl")) {
                add(from.join(&name), to.join(&name), How::Lines)?;
            }
            add(from.join("entities.jsonl"), to.join("entities.jsonl"), How::Entities(i))?;
        }
        for name in ["defines.json", "footprints.json"] {
            add(raw.join(name), bundle.join(name), How::Document)?;
        }
        add(raw.join("trains.jsonl"), bundle.join("trains.jsonl"), How::Trains)?;
        for name in GLOBAL.map(|n| format!("{n}.jsonl")) {
            add(raw.join(&name), bundle.join(&name), How::Lines)?;
        }
        if raw.join(CHARTED).is_file() {
            add(raw.join(CHARTED), bundle.join(CHARTED), How::Lines)?;
        }
        let total = sources.iter().map(|s| s.size).sum();
        Ok(Job { raw, watch, sources, surfaces, in_use, destinations, read: AtomicU64::new(0), total })
    }

    /// Every source has at least one part, so that an empty file is written too.
    fn parts(&self, which: impl Fn(How) -> bool) -> Vec<Part> {
        let mut parts = Vec::new();
        for (source, s) in self.sources.iter().enumerate().filter(|(_, s)| which(s.how)) {
            let mut from = 0;
            loop {
                let whole = matches!(s.how, How::Dump | How::Document);
                let to = if whole { s.size } else { s.size.min(from + PART) };
                parts.push(Part { source, from, to });
                from = to;
                if from >= s.size {
                    break;
                }
            }
        }
        parts
    }

    /// Counts bytes as read. The last thousandth is kept for the end.
    fn progress(&self, bytes: u64) {
        let read = self.read.fetch_add(bytes, Relaxed) + bytes;
        self.watch.done.fetch_max((read * 1000 / self.total.max(1)).min(999) as u32, Relaxed);
    }

    // --- in a worker ---

    fn work(&self, part: &Part, rails: Option<Rails>) -> Res<Made> {
        let source = &self.sources[part.source];
        let mut made = Made::default();
        match source.how {
            How::Dump => {
                let text = read_text(&source.from)?;
                save(&source.to, text.as_bytes())?;
                self.progress(source.size / 2);
                made.digest = Some(self.digest(&text, &source.from)?);
                self.progress(source.size - source.size / 2);
                return Ok(made);
            }
            How::Document => {
                tidied(&source.from, &source.to, self.watch)?;
                self.progress(source.size);
                return Ok(made);
            }
            _ => {}
        }
        let (bytes, begin) = read_part(source, part).map_err(io(&source.from))?;
        let bytes = &bytes[begin..];
        // Only an error needs the number of the line, so it is counted then.
        let failed = |at: usize, message: String| {
            let before = count_lines(&source.from, part.from.saturating_sub(1), begin as u64 + at as u64);
            before.map_or_else(|e| e, |n| bad(&source.from, n + 1, message))
        };
        let text = std::str::from_utf8(bytes).map_err(|e| failed(e.valid_up_to(), "not UTF-8".into()))?;
        made.text.reserve(text.len());
        let mut start = 0;
        for line in text.split_inclusive('\n') {
            if self.watch.stop.load(Relaxed) != 0 {
                return Err(ExportError::Stopped);
            }
            self.line(line.trim_end_matches('\n'), source.how, rails, &mut made).map_err(|e| match e {
                Some(message) => failed(start, message),
                None => ExportError::Stopped,
            })?;
            start += line.len();
        }
        if matches!(source.how, How::Entities(_)) {
            let Made { rows, names, text, .. } = &mut made;
            let from = |r: &Row| (&text[r.start..r.end], &names[..]);
            rows.sort_by(|a, b| order(a, from(a), b, from(b)));
        }
        self.progress(part.to - part.from);
        Ok(made)
    }

    /// `Err(None)` is a stop.
    fn line(
        &self,
        line: &str,
        how: How,
        rails: Option<Rails>,
        made: &mut Made,
    ) -> Result<(), Option<String>> {
        let mut record = json::parse(line, self.watch.stop).map_err(|f| {
            let column = line[..f.at].chars().count() + 1;
            (f.what != json::STOPPED).then(|| format!("{} at column {column}", f.what))
        })?;
        let start = made.text.len();
        if let How::Entities(surface) = how {
            self.collect(&record, surface, made)?;
        }
        if let (How::Trains, Some((track, joints)), Json::Object(train)) = (how, rails, &mut record) {
            rail::carriage_track(train, track, joints)?;
        }
        json::write(&record, Form::Tidy, &mut made.text);
        made.text.push(b'\n');
        if let How::Entities(_) = how {
            let key = key(record.object(), &mut made.names)?;
            made.rows.push(Row { key, start, end: made.text.len() });
        }
        Ok(())
    }

    /// What other files need of an entity.
    fn collect(&self, record: &Json, surface: usize, made: &mut Made) -> Result<(), String> {
        let record = record.object();
        let kind = record.get("type").and_then(Json::as_str).ok_or("an entity without its type")?;
        let surface = &self.surfaces[surface].index;
        match kind {
            "cargo-pod" => {
                json::write(&digest::pod(record, surface, &self.destinations), Form::Tidy, &mut made.pods);
                made.pods.push(b'\n');
            }
            "cargo-landing-pad" | "space-platform-hub" => {
                if let Some(row) = digest::requests(record, surface)? {
                    json::write(&row, Form::Tidy, &mut made.requests);
                    made.requests.push(b'\n');
                }
            }
            _ => {}
        }
        if record.get("rail_ends").is_some() {
            let id = record.get("id").and_then(Json::number).and_then(Number::whole);
            made.pieces.push(Piece::new(id.ok_or("a rail without a number")?, kind, record)?);
        }
        Ok(())
    }

    fn digest(&self, dump: &str, file: &Path) -> Res<(Vec<u8>, Vec<u8>, HashMap<String, f64>)> {
        let dump = parse(dump, file, self.watch)?;
        let runtime_file = self.raw.join("destructibles.json");
        let runtime = read_text(&runtime_file)?;
        let runtime = parse(&runtime, &runtime_file, self.watch)?;
        let in_use = self.in_use.iter().map(String::as_str).collect();
        let combat = digest::combat(&dump, &runtime, &in_use).map_err(|e| bad(file, 0, e))?;
        let text = |v: &Json| lines(std::slice::from_ref(v), Form::Tidy);
        Ok((text(&combat), text(&digest::space(&dump)), digest::joint_distances(&dump)))
    }

    // --- in the calling thread ---

    /// Puts a part's result where it belongs. The parts of a file come in order.
    fn take(&self, part: &Part, mut made: Made, out: &mut Option<BufWriter<File>>, all: &mut Gathered) -> Res<()> {
        let source = &self.sources[part.source];
        if let Some((combat, space, joint_distance)) = made.digest {
            save(&source.to.with_file_name("combat.json"), &combat)?;
            save(&source.to.with_file_name("space.json"), &space)?;
            all.joint_distance = joint_distance;
            return Ok(());
        }
        let first = part.from == 0;
        let last = part.to == source.size;
        let io = io(&source.to);
        match source.how {
            How::Dump | How::Document => {}
            How::Lines | How::Trains => {
                if first {
                    *out = Some(BufWriter::new(File::create(&source.to).map_err(&io)?));
                }
                if let Some(file) = out {
                    file.write_all(&made.text).map_err(&io)?;
                }
                if last {
                    out.take().map_or(Ok(()), |mut f| f.flush()).map_err(&io)?;
                }
            }
            How::Entities(_) => {
                all.pods.extend(&made.pods);
                all.requests.extend(&made.requests);
                let begin = all.track.pieces.len();
                if first {
                    all.of_surface.push(begin..begin);
                }
                for piece in std::mem::take(&mut made.pieces) {
                    all.track.by_id.insert(piece.id, all.track.pieces.len());
                    all.track.pieces.push(piece);
                }
                if let Some(range) = all.of_surface.last_mut() {
                    range.end = all.track.pieces.len();
                }
                all.entities.push(made);
                if last {
                    let parts = std::mem::take(&mut all.entities);
                    write_entities(&source.to, &parts, self.watch)?;
                }
            }
        }
        Ok(())
    }
}

/// What the calling thread puts together from all parts.
#[derive(Default)]
struct Gathered {
    /// Parts of the surface being read.
    entities: Vec<Made>,
    pods: Vec<u8>,
    requests: Vec<u8>,
    track: Track,
    /// Which pieces are on which surface.
    of_surface: Vec<std::ops::Range<usize>>,
    joint_distance: HashMap<String, f64>,
}

fn key(record: &Object, names: &mut Vec<String>) -> Result<Key, String> {
    let number = |k: &str| record.get(k).map(|v| v.number().ok_or_else(|| format!("{k} is not a number")));
    if let Some(id) = number("id") {
        return id.map(Key::Id);
    }
    let missing = || "an entity with neither a number nor a place".to_string();
    let (y, x) = (number("y").ok_or_else(missing)??, number("x").ok_or_else(missing)??);
    let name = record.get("name").and_then(Json::as_str).ok_or("an entity without its name")?;
    // Scenery of one kind stands together, so the search ends early.
    let known = names.iter().rposition(|n| n == name);
    let known = known.unwrap_or_else(|| {
        names.push(name.into());
        names.len() - 1
    });
    Ok(Key::At(y, x, known))
}

/// Order of the entities: by unit number, the others behind by y, x and name,
/// and what is equal in all that by its text.
fn order(a: &Row, (a_text, a_names): (&[u8], &[String]), b: &Row, (b_text, b_names): (&[u8], &[String])) -> Ordering {
    let by_key = match (a.key, b.key) {
        (Key::Id(a), Key::Id(b)) => a.order(b),
        (Key::Id(_), Key::At(..)) => Ordering::Less,
        (Key::At(..), Key::Id(_)) => Ordering::Greater,
        (Key::At(ay, ax, an), Key::At(by, bx, bn)) => {
            ay.order(by).then_with(|| ax.order(bx)).then_with(|| a_names[an].cmp(&b_names[bn]))
        }
    };
    by_key.then_with(|| a_text.cmp(b_text))
}

/// Merges the parts, each sorted already, into one file.
fn write_entities(to: &Path, parts: &[Made], watch: &Watch) -> Res<()> {
    let mut rows: Vec<(&Row, &Made)> = parts.iter().flat_map(|m| m.rows.iter().map(move |r| (r, m))).collect();
    rows.sort_by(|(a, am), (b, bm)| {
        order(a, (&am.text[a.start..a.end], &am.names), b, (&bm.text[b.start..b.end], &bm.names))
    });
    let mut out = BufWriter::with_capacity(1 << 20, File::create(to).map_err(io(to))?);
    for (i, (r, m)) in rows.iter().enumerate() {
        if i % 1024 == 0 && watch.stop.load(Relaxed) != 0 {
            return Err(ExportError::Stopped);
        }
        out.write_all(&m.text[r.start..r.end]).map_err(io(to))?;
    }
    out.flush().map_err(io(to))
}

// --- files -------------------------------------------------------------------------------------

fn save(file: &Path, bytes: &[u8]) -> Res<()> {
    std::fs::write(file, bytes).map_err(io(file))
}

fn read_text(file: &Path) -> Res<String> {
    let bytes = std::fs::read(file).map_err(io(file))?;
    String::from_utf8(bytes).map_err(|e| {
        let at = e.utf8_error().valid_up_to();
        bad(file, 1 + e.as_bytes()[..at].iter().filter(|b| **b == b'\n').count() as u64, "not UTF-8")
    })
}

/// A whole document.
fn parse<'t>(text: &'t str, file: &Path, watch: &Watch) -> Res<Json<'t>> {
    json::parse(text, watch.stop).map_err(|f| fault(&f, text, file, 1))
}
fn parse_line<'t>(line: &'t str, file: &Path, number: u64, watch: &Watch) -> Res<Json<'t>> {
    json::parse(line, watch.stop).map_err(|f| fault(&f, line, file, number))
}
fn fault(f: &json::Fault, text: &str, file: &Path, first_line: u64) -> ExportError {
    if f.what == json::STOPPED {
        return ExportError::Stopped;
    }
    let before = &text[..f.at];
    let line = first_line + before.bytes().filter(|b| *b == b'\n').count() as u64;
    let column = before.chars().rev().take_while(|c| *c != '\n').count() + 1;
    bad(file, line, format!("{} at column {column}", f.what))
}

/// Values as lines of their own.
fn lines(rows: &[Json], form: Form) -> Vec<u8> {
    let mut out = Vec::new();
    for row in rows {
        json::write(row, form, &mut out);
        out.push(b'\n');
    }
    out
}

/// Writes one document in the bundle's form, and returns that text.
fn tidied(from: &Path, to: &Path, watch: &Watch) -> Res<String> {
    let text = read_text(from)?;
    let value = parse(&text, from, watch)?;
    let out = lines(&[value], Form::Tidy);
    save(to, &out)?;
    // Made of a text, so it is one.
    Ok(String::from_utf8(out).unwrap_or_default())
}

/// The bytes that hold the part's lines, and where the first of them begins.
fn read_part(source: &Source, part: &Part) -> std::io::Result<(Vec<u8>, usize)> {
    let mut file = File::open(&source.from)?;
    // One byte earlier, to see whether a line begins right at `from`.
    let start = part.from.saturating_sub(1);
    file.seek(SeekFrom::Start(start))?;
    let mut bytes = vec![0; (part.to - start) as usize];
    file.read_exact(&mut bytes)?;
    let begin = if part.from == 0 { 0 } else { bytes.iter().position(|b| *b == b'\n').map_or(bytes.len(), |i| i + 1) };
    if begin == bytes.len() {
        return Ok((bytes, begin));
    }
    // The last line may go on beyond the part.
    while bytes.last() != Some(&b'\n') {
        let old = bytes.len();
        bytes.resize(old + (1 << 14), 0);
        let n = file.read(&mut bytes[old..])?;
        let end = bytes[old..old + n].iter().position(|b| *b == b'\n').map_or(n, |i| i + 1);
        bytes.truncate(old + end);
        if n == 0 {
            break;
        }
    }
    Ok((bytes, begin))
}

/// Line ends in the first `start + more` bytes.
fn count_lines(file: &Path, start: u64, more: u64) -> Res<u64> {
    let mut reader = File::open(file).map_err(io(file))?.take(start + more);
    let (mut n, mut buf) = (0, vec![0; 1 << 16]);
    loop {
        let got = reader.read(&mut buf).map_err(io(file))?;
        if got == 0 {
            return Ok(n);
        }
        n += buf[..got].iter().filter(|b| **b == b'\n').count() as u64;
    }
}
