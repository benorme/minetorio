//! Every circuit setting in the player's own export, turned into builder input
//! with nothing left over, and the networks compared with the exported ones.
//! Set `TP_BUNDLE`, or keep a bundle under `local/export/` of this checkout or
//! of one this worktree sits in. Skipped without one; prints counts only.

use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use tp_base::*;
use tp_circuit::*;
use tp_sim::control::*;
use tp_sim::proto::*;
use tp_sim::signals::*;
use tp_sim::testing_circuits as c;
use tp_sim::{Day, EntityInfo};

/// Just enough JSON for well-formed files. The sim crates take no serde.
#[derive(Clone, Debug, PartialEq)]
enum J {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    List(Vec<J>),
    Map(BTreeMap<String, J>),
}
struct P<'a>(&'a [u8], usize);
impl P<'_> {
    fn peek(&mut self) -> u8 {
        while self.0[self.1].is_ascii_whitespace() {
            self.1 += 1;
        }
        self.0[self.1]
    }
    fn eat(&mut self, c: u8) -> bool {
        let hit = self.peek() == c;
        self.1 += hit as usize;
        hit
    }
    fn string(&mut self) -> String {
        assert!(self.eat(b'"'));
        let mut out = vec![];
        loop {
            let c = self.0[self.1];
            self.1 += 1;
            match c {
                b'"' => return String::from_utf8(out).unwrap(),
                b'\\' => {
                    let e = self.0[self.1];
                    self.1 += 1;
                    if e == b'u' {
                        let hex = std::str::from_utf8(&self.0[self.1..self.1 + 4]).unwrap();
                        let ch = char::from_u32(u32::from_str_radix(hex, 16).unwrap()).unwrap_or('?');
                        out.extend(ch.to_string().bytes());
                        self.1 += 4;
                    } else {
                        out.push(match e { b'n' => b'\n', b't' => b'\t', e => e });
                    }
                }
                c => out.push(c),
            }
        }
    }
    fn value(&mut self) -> J {
        match self.peek() {
            b'{' => {
                self.1 += 1;
                let mut m = BTreeMap::new();
                while !self.eat(b'}') {
                    let k = self.string();
                    assert!(self.eat(b':'));
                    m.insert(k, self.value());
                    self.eat(b',');
                }
                J::Map(m)
            }
            b'[' => {
                self.1 += 1;
                let mut v = vec![];
                while !self.eat(b']') {
                    v.push(self.value());
                    self.eat(b',');
                }
                J::List(v)
            }
            b'"' => J::Str(self.string()),
            _ => {
                let rest = &self.0[self.1..];
                let n = rest.iter().position(|c| b",]} \n\r".contains(c)).unwrap_or(rest.len());
                self.1 += n;
                match std::str::from_utf8(&rest[..n]).unwrap() {
                    "true" => J::Bool(true),
                    "false" => J::Bool(false),
                    "null" => J::Null,
                    n => J::Num(n.parse().unwrap()),
                }
            }
        }
    }
}
fn parse(line: &str) -> Obj {
    match P(line.as_bytes(), 0).value() {
        J::Map(m) => Obj(m),
        x => panic!("{x:?}"),
    }
}

/// An object whose fields are taken out one by one; what stays was not
/// understood.
#[derive(Clone, Debug)]
struct Obj(BTreeMap<String, J>);
impl Obj {
    fn flag(&mut self, k: &str) -> bool {
        matches!(self.0.remove(k), Some(J::Bool(true)))
    }
    fn num(&mut self, k: &str) -> i64 {
        match self.0.remove(k) {
            Some(J::Num(n)) => n as i64,
            None => 0,
            x => panic!("{k}: {x:?}"),
        }
    }
    fn text(&mut self, k: &str) -> Option<String> {
        match self.0.remove(k) {
            Some(J::Str(s)) => Some(s),
            None => None,
            x => panic!("{k}: {x:?}"),
        }
    }
    fn obj(&mut self, k: &str) -> Option<Obj> {
        match self.0.remove(k) {
            Some(J::Map(m)) => Some(Obj(m)),
            None => None,
            x => panic!("{k}: {x:?}"),
        }
    }
    fn list(&mut self, k: &str) -> Vec<J> {
        match self.0.remove(k) {
            Some(J::List(v)) => v,
            None => vec![],
            // An empty list and an empty object look the same to the game.
            Some(J::Map(m)) if m.is_empty() => vec![],
            x => panic!("{k}: {x:?}"),
        }
    }
    fn done(self, what: &str) {
        assert!(self.0.is_empty(), "{what} cannot be represented: {:?}", self.0);
    }
}
fn obj(j: J) -> Obj {
    match j {
        J::Map(m) => Obj(m),
        x => panic!("{x:?}"),
    }
}

/// Names by signal kind, as they turn up.
type Names = BTreeMap<u8, BTreeSet<String>>;

fn kind(t: Option<&str>) -> SignalKind {
    match t {
        None | Some("item") => SignalKind::Item,
        Some("fluid") => SignalKind::Fluid,
        Some("virtual") => SignalKind::Virtual,
        Some("recipe") => SignalKind::Recipe,
        Some("entity") => SignalKind::Entity,
        Some("space-location") => SignalKind::Location,
        Some("asteroid-chunk") => SignalKind::Chunk,
        Some("quality") => SignalKind::Quality,
        Some(t) => panic!("signal type {t}"),
    }
}

/// Collects names without `protos`, resolves them with.
struct Cx {
    names: Names,
    protos: Option<Arc<Prototypes>>,
}
impl Cx {
    fn signal(&mut self, o: Option<Obj>) -> SignalId {
        let Some(mut o) = o else { return SignalId::NONE };
        let k = kind(o.text("type").as_deref());
        let name = o.text("name").expect("a signal has a name");
        let q = o.text("quality");
        o.done("signal");
        self.names.entry(SignalKind::Quality as u8).or_default().extend(q.clone());
        self.names.entry(k as u8).or_default().insert(name.clone());
        let Some(p) = &self.protos else { return SignalId::NONE };
        let quality = q.map_or(p.signals.plain(), |q| p.quality(&q).unwrap());
        let find = |i: Option<usize>| p.signals.id(k, i.unwrap(), quality);
        let id = match k {
            SignalKind::Virtual => p.signals.named(&name),
            SignalKind::Item => find(p.items.find(&name)),
            SignalKind::Fluid => find(p.fluids.find(&name)),
            k => panic!("{k:?} signals are not in the export this was written for"),
        };
        assert!(id.is_some(), "{name}");
        id
    }
    fn nets(o: Option<Obj>) -> Sel {
        let Some(mut o) = o else { return Sel::BOTH };
        let s = Sel::new(o.flag("red"), o.flag("green"));
        o.done("networks");
        s
    }
    /// The condition and whether it held.
    fn condition(&mut self, o: Option<Obj>) -> (Condition, bool) {
        let Some(mut o) = o else { return Default::default() };
        let held = o.flag("fulfilled");
        let first = Operand::signal(self.signal(o.obj("first_signal"))).on(Cx::nets(o.obj("first_signal_networks")));
        let second = Operand {
            signal: self.signal(o.obj("second_signal")),
            constant: o.num("constant") as i32,
            nets: Cx::nets(o.obj("second_signal_networks")),
        };
        let cmp = match o.text("comparator").as_deref() {
            None | Some("<") => Cmp::Lt,
            Some(">") => Cmp::Gt,
            Some("=") => Cmp::Eq,
            Some("≥") => Cmp::Ge,
            Some("≤") => Cmp::Le,
            Some("≠") => Cmp::Ne,
            Some(x) => panic!("comparator {x}"),
        };
        o.done("condition");
        (Condition { first, cmp, second }, held)
    }
    fn decider(&mut self, mut o: Obj) -> Params {
        let mut p = o.obj("parameters").unwrap_or(Obj(BTreeMap::new()));
        let conditions = p.list("conditions").into_iter().map(|c| {
            let mut c = obj(c);
            let join = if c.text("compare_type").as_deref() == Some("and") { Join::And } else { Join::Or };
            DeciderCondition { join, test: self.condition(Some(c)).0 }
        });
        let conditions = conditions.collect();
        let mut outputs = |k: &str| -> Vec<DeciderOutput> {
            let one = |x| {
                let mut x = obj(x);
                // The one flag whose absence means true.
                let copy = x.0.remove("copy_count_from_input") != Some(J::Bool(false));
                let constant = if x.0.contains_key("constant") { x.num("constant") as i32 } else { 1 };
                let r = DeciderOutput { signal: self.signal(x.obj("signal")), copy, constant, nets: Cx::nets(x.obj("networks")) };
                x.done("decider output");
                r
            };
            p.list(k).into_iter().map(one).collect()
        };
        let (outputs, else_outputs) = (outputs("outputs"), outputs("else_outputs"));
        p.done("decider parameters");
        o.list("signals_last_tick");
        assert_eq!(o.text("type").as_deref(), Some("decider_combinator"));
        o.done("decider");
        Params::Decider { conditions, outputs, else_outputs }
    }
    /// Settings, what a speaker adds to them, and whether it was enabled.
    fn control(&mut self, class: &str, mut o: Obj, e: &mut Obj) -> (Control, Option<DeviceSettings>, bool) {
        let (when, held) = self.condition(o.obj("circuit_condition"));
        let mut k = Control { when, ..Default::default() };
        k.input = Cx::nets(o.obj("input_networks"));
        k.output = Cx::nets(o.obj("output_networks"));
        k.gated = o.flag("circuit_enable_disable");
        let disabled = o.flag("disabled");
        // Not connected to robots, so the condition there is the blank one.
        let (robots, _) = self.condition(o.obj("logistic_condition"));
        assert!(robots.first.signal.is_none() && !o.flag("connect_to_logistic_network"));
        let mut extra = None;
        let bit = |o: &mut Obj, name: &str, b: u32| if o.flag(name) { b } else { 0 };
        match class {
            "storage-tank" => {
                assert_eq!(o.text("circuit_exclusive_mode_of_operation").as_deref(), Some("send_contents"));
                k.reads |= read::CONTENTS;
                k.reads |= bit(&mut o, "read_temperature", read::TEMPERATURE);
                k.signals[0] = self.signal(o.obj("temperature_signal"));
            }
            "assembling-machine" => {
                k.reads |= bit(&mut o, "include_in_crafting", read::IN_CRAFTING);
                k.reads |= bit(&mut o, "circuit_read_contents", read::CONTENTS);
            }
            "logistic-container" => {
                k.reads |= bit(&mut o, "read_contents", read::CONTENTS);
                k.reads |= bit(&mut o, "read_empty_slots", read::EMPTY_SLOTS);
                k.signals[0] = self.signal(o.obj("empty_slots_signal"));
            }
            "transport-belt" => {
                k.reads |= bit(&mut o, "read_contents", read::CONTENTS);
                k.reads |= match o.text("read_contents_mode").as_deref() {
                    Some("entire_belt_hold") => read::WHOLE_BELT,
                    Some("pulse") => read::PULSE,
                    _ => 0,
                };
            }
            "inserter" => {
                k.reads |= bit(&mut o, "circuit_read_hand_contents", read::CONTENTS);
                k.reads |= if o.text("circuit_hand_read_mode").as_deref() == Some("pulse") { read::PULSE } else { 0 };
                k.sets |= if o.flag("circuit_set_filters") { set::FILTERS } else { 0 };
                k.sets |= if o.flag("circuit_set_stack_size") { set::HAND_SIZE } else { 0 };
                k.signals[0] = self.signal(o.obj("circuit_stack_control_signal"));
            }
            "splitter" => {
                for side in ["input_left_condition", "input_right_condition", "output_left_condition", "output_right_condition"] {
                    k.sides.push(self.condition(o.obj(side)).0);
                }
                k.sets |= if o.flag("set_input_side") { set::IN_SIDE } else { 0 };
                k.sets |= if o.flag("set_output_side") { set::OUT_SIDE } else { 0 };
            }
            "programmable-speaker" => {
                k.gated = true;
                let mut p = o.obj("circuit_parameters").unwrap();
                let mut s = e.obj("parameters").unwrap();
                let mut a = e.obj("alert_parameters").unwrap();
                let volume = match s.0.remove("playback_volume") {
                    Some(J::Num(v)) => f2i(v * BP as f64 + 0.5) as u16,
                    _ => 0,
                };
                let from = self.signal(s.obj("volume_signal"));
                assert!(!s.flag("volume_controlled_by_signal") || from.is_some());
                extra = Some(DeviceSettings::Speaker {
                    instrument: p.num("instrument_id") as u16,
                    note: p.num("note_id") as u16,
                    pitched: p.flag("signal_value_is_pitch"),
                    stop: p.flag("stop_playing_sounds"),
                    polyphony: s.flag("allow_polyphony"),
                    volume,
                    volume_from: from,
                    reach: ["local", "surface", "global"].iter().position(|m| s.0.get("playback_mode") == Some(&J::Str(m.to_string()))).unwrap() as u8,
                    alert: a.flag("show_alert"),
                    on_map: a.flag("show_on_map"),
                    icon: self.signal(a.obj("icon_signal_id")),
                    text: a.text("alert_message").unwrap_or_default(),
                });
                s.text("playback_mode");
                p.done("speaker sound");
                s.done("speaker playback");
                a.done("speaker alert");
            }
            c => panic!("circuit settings of a {c}"),
        }
        o.text("type");
        o.done(class);
        (k, extra, if class == "programmable-speaker" { held } else { !disabled })
    }
}

fn bundle() -> Option<PathBuf> {
    let is_bundle = |p: &PathBuf| p.join("circuits.jsonl").is_file();
    let found = match std::env::var_os("TP_BUNDLE") {
        Some(p) => Some(PathBuf::from(p)).filter(is_bundle),
        None => Path::new(env!("CARGO_MANIFEST_DIR"))
            .ancestors()
            .filter_map(|a| std::fs::read_dir(a.join("local/export")).ok())
            .flat_map(|dir| dir.flatten().map(|e| e.path()))
            .find(is_bundle),
    };
    if found.is_none() {
        eprintln!("skipped: no bundle");
    }
    found
}

/// Entities that have circuit settings or signal wires.
fn records(root: &Path) -> Vec<Obj> {
    let mut dirs: Vec<_> = std::fs::read_dir(root.join("surfaces")).unwrap().flatten().map(|d| d.path()).collect();
    dirs.sort();
    let mut v = vec![];
    for d in dirs {
        let text = std::fs::read_to_string(d.join("entities.jsonl")).unwrap();
        let hit = |l: &&str| ["\"control_behavior\"", "\"circuit_", "\"combinator_", "\"power_switch_"].iter().any(|k| l.contains(k));
        v.extend(text.lines().filter(hit).map(parse));
    }
    v
}

fn wire_end(name: &str) -> Option<(u8, Wire)> {
    Some(match name {
        "circuit_red" | "combinator_input_red" => (0, Wire::Red),
        "circuit_green" | "combinator_input_green" => (0, Wire::Green),
        "combinator_output_red" => (1, Wire::Red),
        "combinator_output_green" => (1, Wire::Green),
        "pole_copper" => return None,
        x => panic!("connector {x}"),
    })
}

#[test]
fn the_real_circuits_fit_and_match() {
    let Some(root) = bundle() else { return };
    let all = records(&root);
    let mut cx = Cx { names: Names::new(), protos: None };
    let settings = |cx: &mut Cx, e: &Obj| {
        let mut e = e.clone();
        let class = e.text("type").unwrap();
        let Some(o) = e.obj("control_behavior") else { return (class, None, None) };
        match class.as_str() {
            // A blueprint of an entity: no circuit runs through it.
            "entity-ghost" => (class, None, None),
            "decider-combinator" => {
                let p = cx.decider(o);
                (class, None, Some(p))
            }
            _ => {
                let k = cx.control(&class, o, &mut e);
                (class, Some(k), None)
            }
        }
    };
    all.iter().for_each(|e| {
        settings(&mut cx, e);
    });
    let networks: Vec<Obj> = std::fs::read_to_string(root.join("circuits.jsonl")).unwrap().lines().map(parse).collect();
    for n in &networks {
        n.clone().list("signals").into_iter().for_each(|s| {
            cx.signal(obj(s).obj("signal"));
        });
    }
    // Prototypes with just the names that are needed.
    let mut p = c::protos();
    let of = |k: SignalKind| cx.names.get(&(k as u8)).cloned().unwrap_or_default().into_iter();
    p.items = Table::new(of(SignalKind::Item).map(|n| (n, ItemProto { stack_size: 50, ..Default::default() })).collect()).unwrap();
    p.fluids = Table::new(of(SignalKind::Fluid).map(|n| (n, FluidProto::default())).collect()).unwrap();
    p.signals.virtuals = Table::new(of(SignalKind::Virtual).map(|n| (n, VirtualProto::default())).collect()).unwrap();
    (p.recipes, p.techs, p.resources) = Default::default();
    let rows = p.entities.iter().map(|(n, e)| (n.to_string(), EntityProto { mined: vec![], ..e.clone() }));
    let rows = rows.filter(|r| !matches!(r.1.data, EntityData::Lab { .. })).collect();
    p.entities = Table::new(rows).unwrap();
    p.index();
    let p = Arc::new(p);
    cx.protos = Some(p.clone());

    let mut b = tp_sim::testing::builder(p.clone(), 1);
    b.surface("", Pos::new(0, 0), Day::default());
    b.free_power(SurfaceId(0));
    let mut ids = BTreeMap::new();
    let mut expect = vec![];
    // What these say depends on belts that are not rebuilt here.
    let mut moving = BTreeSet::new();
    let mut ghosts = BTreeSet::new();
    let mut count = BTreeMap::<String, u32>::new();
    for (i, e) in all.iter().enumerate() {
        let (class, control, params) = settings(&mut cx, e);
        let mut e = e.clone();
        let name = match class.as_str() {
            "storage-tank" => "trough",
            "assembling-machine" => "bench-mid",
            "logistic-container" => "bin",
            "transport-belt" => "slatway",
            "splitter" => "slat-fork",
            "inserter" => "claw",
            "programmable-speaker" => "klaxon",
            "decider-combinator" => "judge",
            "electric-pole" => "mast",
            "entity-ghost" => "streamer",
            c => panic!("a wired {c}"),
        };
        let proto = p.entity(name).unwrap();
        let (x, y) = (i as i32 % 100 * 6, i as i32 / 100 * 6);
        let (w, h) = p.entities[proto.idx()].size(Dir::N);
        let pos = Pos::new(x * FX + w * FX / 2, y * FX + h * FX / 2);
        let info = EntityInfo { pos, proto, surface: SurfaceId(0), dir: Dir::N, quality: QualityId(0), force: tp_sim::testing::PLAYER };
        let id = b.entity(info).unwrap();
        *count.entry(class.clone()).or_default() += (control.is_some() || params.is_some()) as u32;
        if let Some((k, extra, on)) = control {
            if class == "assembling-machine" {
                expect.push((id, k.when, on));
            }
            b.control(id, k.clone(), Some(on));
            if let Some(s) = extra {
                b.device(id, s.clone());
                assert_eq!(b.world().device_settings(id), Some(&s));
            }
            assert_eq!(b.world().control(id), Some(&k));
        }
        if let Some(k) = params {
            b.combinator(id, k.clone(), &[]);
            assert_eq!(b.world().combinator(id), Some(&k));
        }
        if class == "storage-tank" {
            for f in e.list("fluids") {
                let mut f = obj(f);
                let Some(fluid) = f.text("name") else { continue };
                let amount = f.0.get("amount").map_or(0.0, |a| if let J::Num(n) = a { *n } else { 0.0 });
                b.tank_reading(id, FluidId(p.fluids.find(&fluid).unwrap() as u16), f2i(amount) as i32, 0);
            }
        }
        for inv in e.list("inventories").into_iter().filter(|_| class == "logistic-container") {
            for row in obj(inv).list("slots") {
                let J::List(row) = row else { panic!("{row:?}") };
                let [J::Num(at), J::Str(item), _, J::Num(n)] = &row[..] else { panic!("{row:?}") };
                let item = ItemId(p.items.find(item).unwrap() as u16);
                b.slot(id, 0, *at as u16 - 1, ItemStack { item, quality: p.signals.plain(), count: *n as u32 });
            }
        }
        if class == "entity-ghost" {
            ghosts.insert(id);
        }
        if matches!(class.as_str(), "transport-belt" | "decider-combinator") {
            moving.insert(id);
        }
        ids.insert(e.num("id"), id);
    }
    // A ghost keeps its wires for when it is built; no network counts it.
    let ghost = |id: EntityId| ghosts.contains(&id);
    let mut wires = 0;
    for e in &all {
        let mut e = e.clone();
        let a = ids[&e.num("id")];
        for w in e.list("wires") {
            let mut w = obj(w);
            let Some((side, colour)) = wire_end(&w.text("connector").unwrap()) else { continue };
            for to in w.list("connections") {
                let J::List(to) = to else { panic!("{to:?}") };
                let [J::Num(unit), J::Str(at)] = &to[..] else { panic!("{to:?}") };
                let to = ids[&(*unit as i64)];
                if !ghost(a) && !ghost(to) {
                    b.signal_wire((a, side), (to, wire_end(at).unwrap().0), colour);
                    wires += 1;
                }
            }
        }
    }
    assert_eq!(b.ignored, 0);
    let mut w = b.finish();
    w.tick();

    // Every exported network is one of ours, with the same members.
    let mut seen = BTreeSet::new();
    let (mut signals, mut flowing, mut unsure) = (0, 0, BTreeSet::new());
    for n in &networks {
        let mut n = n.clone();
        let mut net = None;
        let mut still = true;
        let members = n.list("members");
        for m in &members {
            let J::List(m) = m else { panic!("{m:?}") };
            let [J::Num(unit), J::Str(at)] = &m[..] else { panic!("{m:?}") };
            let (side, colour) = wire_end(at).unwrap();
            let here = w.signal_network((ids[&(*unit as i64)], side), colour).expect("wired");
            assert_eq!(*net.get_or_insert(here), here);
            still &= !moving.contains(&ids[&(*unit as i64)]);
        }
        let net = net.expect("has members");
        assert!(seen.insert(net), "two exported networks became one");
        assert_eq!(w.circuits().network_size(net), members.len());
        let want = n.list("signals").into_iter().map(|s| {
            let mut s = obj(s);
            (cx.signal(s.obj("signal")), s.num("count") as i32)
        });
        let mut want: Vec<Entry> = want.collect();
        want.sort_unstable();
        if still {
            let have = w.circuits().network_values(net);
            assert_eq!(have.len(), want.len());
            for (h, x) in have.iter().zip(&want) {
                let fluid = p.signals.decode(h.0).is_some_and(|r| r.kind == SignalKind::Fluid);
                // The export's networks show the tick before its tanks do, so
                // one that is filling is off by what flowed in a tick.
                assert!(h == x || fluid && h.0 == x.0 && (h.1 - x.1).abs() <= 16, "{h:?} {x:?}");
                flowing += (h != x) as u32;
            }
            signals += want.len();
        } else {
            unsure.insert(net);
        }
    }
    let (mut compared, mut differ) = (0, 0);
    for (id, when, on) in &expect {
        if [Wire::Red, Wire::Green].iter().all(|c| w.signal_network((*id, 0), *c).is_none_or(|n| !unsure.contains(&n))) {
            let value = w.signal_at((*id, 0), Sel::BOTH, when.first.signal);
            assert_eq!(w.circuit_enabled(*id), when.cmp.test(value, when.second.constant));
            compared += 1;
            differ += (w.circuit_enabled(*id) != *on) as u32;
        }
    }
    println!("{count:?}, {wires} wire ends, {} networks, {signals} signals compared ({flowing} a tick apart), {compared} machines checked, {differ} unlike the export", networks.len());
}
