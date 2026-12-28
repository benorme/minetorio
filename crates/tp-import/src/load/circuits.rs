//! Wires, combinators, devices and circuit settings, onto the builder.

use super::*;
use crate::de::{self, record, Cx, Str};
use tp_circuit::{
    Cmp, Condition as Test, DeciderCondition, DeciderOutput as Output, Join as Joined, Op, Operand, Params, QualitySource, Sel,
    Selector, SignalId as Sig, Wire,
};
use tp_sim::control::{colour_mode, read, set, Control, DeviceSettings, PanelMessage};
use tp_sim::signals::SignalKind;

/// A wire between two units, each with the side of its connector.
type Link = ((u64, u8), (u64, u8));

#[derive(Default)]
pub(super) struct Wires {
    signal: Vec<(Link, Wire)>,
    /// Copper with a power switch at an end.
    copper: Vec<Link>,
    /// Markers of things to be built. Their wires join nothing yet. Ascending.
    pub(super) markers: Vec<u64>,
}

/// Side and colour of a signal connector; colour `None` is copper.
fn socket(c: Connector) -> Option<(u8, Option<Wire>)> {
    Some(match c {
        Connector::CircuitRed | Connector::InputRed => (0, Some(Wire::Red)),
        Connector::CircuitGreen | Connector::InputGreen => (0, Some(Wire::Green)),
        Connector::OutputRed => (1, Some(Wire::Red)),
        Connector::OutputGreen => (1, Some(Wire::Green)),
        Connector::PoleCopper | Connector::LeftCopper => (0, None),
        Connector::RightCopper => (1, None),
        Connector::Other => return None,
    })
}

record! {
    pub struct SpeakerSound {
        instrument_id: u32, note_id: u32, signal_value_is_pitch: bool, stop_playing_sounds: bool,
    }
}
record! {
    pub struct SpeakerPlayback<'a> {
        playback_volume: Option<f64>, playback_mode: Option<Str<'a>>, allow_polyphony: bool,
        volume_controlled_by_signal: bool, volume_signal_id: Option<Signal>,
    }
}
record! {
    pub struct SpeakerAlert<'a> {
        show_alert: bool, show_on_map: bool, icon_signal_id: Option<Signal>, alert_message: Option<Str<'a>>,
    }
}
record! {
    pub struct PanelText<'a> { text: Option<Str<'a>>, icon: Option<Signal>, condition: Option<Condition> }
}

fn sel(n: &Option<Networks>) -> Sel {
    n.as_ref().map_or(Sel::BOTH, |n| Sel::new(n.red, n.green))
}
fn small(v: i64) -> i32 {
    v.clamp(i32::MIN as i64, i32::MAX as i64) as i32
}
fn cmp(c: Option<Comparator>) -> Cmp {
    match c {
        Some(Comparator::Gt) => Cmp::Gt,
        Some(Comparator::Eq) => Cmp::Eq,
        Some(Comparator::Ge) => Cmp::Ge,
        Some(Comparator::Le) => Cmp::Le,
        Some(Comparator::Ne) => Cmp::Ne,
        Some(Comparator::Lt | Comparator::Other) | None => Cmp::Lt,
    }
}

/// The world's number for a signal; blank for none.
pub(crate) fn signal(names: &Names, s: &Signal) -> Sig {
    let t = &names.protos.signals;
    let (kind, i) = match s.id {
        SignalId::None => return Sig::NONE,
        SignalId::Virtual(i) => return t.virtual_id(i.idx()),
        SignalId::Item(i) => (SignalKind::Item, i.idx()),
        SignalId::Fluid(i) => (SignalKind::Fluid, i.idx()),
        SignalId::Recipe(i) => (SignalKind::Recipe, i.idx()),
        SignalId::Entity(i) => (SignalKind::Entity, i.idx()),
        SignalId::Quality(i) => (SignalKind::Quality, i.idx()),
        SignalId::Location(i) => (SignalKind::Location, i.idx()),
        SignalId::AsteroidChunk(i) => (SignalKind::Chunk, i.idx()),
    };
    t.id(kind, i, s.quality.unwrap_or(t.plain()))
}

impl Builder<'_> {
    fn sig(&self, s: &Option<Signal>) -> Sig {
        s.as_ref().map_or(Sig::NONE, |s| signal(self.names, s))
    }
    fn operand(&self, s: &Option<Signal>, constant: Option<i64>, nets: &Option<Networks>) -> Operand {
        Operand { signal: self.sig(s), constant: small(constant.unwrap_or(0)), nets: sel(nets) }
    }
    pub(super) fn test(&self, c: &Condition) -> Test {
        Test {
            first: self.operand(&c.first_signal, None, &c.first_signal_networks),
            cmp: cmp(c.comparator),
            second: self.operand(&c.second_signal, c.constant, &c.second_signal_networks),
        }
    }

    pub(super) fn add_wire(&mut self, from: WireEnd, to: WireEnd) -> Take {
        let ends = (from.entity.unit().zip(socket(from.connector)), to.entity.unit().zip(socket(to.connector)));
        let (Some((a, (side_a, wire))), Some((b, (side_b, other)))) = ends else {
            self.summary.wait("ends of wires to nothing known");
            return Ok(());
        };
        // Each arrives from both ends.
        if wire != other || (a, side_a) > (b, side_b) {
            return Ok(());
        }
        let poles = from.connector == Connector::PoleCopper && to.connector == Connector::PoleCopper;
        let link = ((a, side_a), (b, side_b));
        match wire {
            Some(w) => self.circuit_wires.signal.push((link, w)),
            None if poles => self.wires.push((a, b)),
            None => self.circuit_wires.copper.push(link),
        }
        Ok(())
    }

    /// Once every entity has its id.
    pub(super) fn finish_circuits(&mut self) {
        let wires = std::mem::take(&mut self.circuit_wires);
        let ends = |units: &[(u64, EntityId)], (a, b): Link| Some(((find(units, a.0)?, a.1), (find(units, b.0)?, b.1)));
        let marked = |(a, b): &Link| [a, b].iter().any(|e| wires.markers.contains(&e.0));
        let mut lost = 0;
        for (link, w) in wires.signal.iter().copied() {
            if marked(&link) {
                self.summary.wait("circuit wires of markers");
                continue;
            }
            match ends(&self.units, link) {
                Some((a, b)) => self.b.signal_wire(a, b, w),
                None => lost += 1,
            }
        }
        for link in wires.copper.iter().copied().filter(|l| !marked(l)) {
            match ends(&self.units, link) {
                Some((a, b)) => self.b.copper_wire(a, b),
                None => lost += 1,
            }
        }
        (0..lost).for_each(|_| self.summary.wait("wires to something that was not placed"));
    }

    // --- combinators ------------------------------------------------------------

    pub(super) fn set_combinator(&mut self, p: Option<&CombinatorParams<'_>>, b: Option<&ControlBehavior<'_>>) -> Take {
        let Some(id) = self.cur.id else { return Ok(()) };
        let params = match (self.kind(), p) {
            ("constant-combinator", _) => Some(self.constants(b)),
            ("arithmetic-combinator", Some(p)) => self.arithmetic(p),
            ("decider-combinator", Some(p)) => Some(self.decider(p)),
            ("selector-combinator", Some(p)) => self.selector(p),
            _ => None,
        };
        let Some(params) = params else {
            let what = format!("settings: {}", self.kind());
            self.summary.wait(what);
            return Ok(());
        };
        let shown = b.map_or(&[][..], |b| &b.signals_last_tick);
        let mut last: Vec<_> = shown.iter().map(|s| (signal(self.names, &s.signal), small(s.count))).collect();
        last.retain(|e| e.0.is_plain() && e.1 != 0);
        last.sort_unstable();
        self.b.combinator(id, params, &last);
        Ok(())
    }

    fn constants(&self, b: Option<&ControlBehavior<'_>>) -> Params {
        let section = |s: &Section<'_>| {
            let entry = |f: &SectionFilter<'_>| {
                let sig = self.sig(&f.value);
                // A multiplier can make it a fraction; signals are whole.
                let n = f2i(f.min.unwrap_or(0) as f64 * s.multiplier);
                sig.is_plain().then_some((sig, small(n)))
            };
            tp_circuit::Section { active: s.active, values: s.filters.iter().filter_map(entry).collect() }
        };
        Params::Constant {
            enabled: b.is_none_or(|b| b.enabled),
            sections: b.map_or(vec![], |b| b.sections.iter().map(section).collect()),
        }
    }
    fn arithmetic(&self, p: &CombinatorParams<'_>) -> Option<Params> {
        let op = match p.operation.as_deref().unwrap_or("*") {
            "*" => Op::Mul,
            "/" => Op::Div,
            "+" => Op::Add,
            "-" => Op::Sub,
            "%" => Op::Mod,
            "^" => Op::Pow,
            "<<" => Op::Shl,
            ">>" => Op::Shr,
            "AND" => Op::And,
            "OR" => Op::Or,
            "XOR" => Op::Xor,
            _ => return None,
        };
        Some(Params::Arithmetic {
            first: self.operand(&p.first_signal, p.first_constant, &p.first_signal_networks),
            op,
            second: self.operand(&p.second_signal, p.second_constant, &p.second_signal_networks),
            output: self.sig(&p.output_signal),
        })
    }
    fn decider(&self, p: &CombinatorParams<'_>) -> Params {
        let join = |c: &Condition| if c.compare_type == Some(Join::And) { Joined::And } else { Joined::Or };
        let conditions = p.conditions.iter().map(|c| DeciderCondition { join: join(c), test: self.test(c) }).collect();
        let output = |o: &DeciderOutput| Output {
            signal: self.sig(&o.signal),
            copy: o.copy_count_from_input,
            constant: small(o.constant.unwrap_or(1)),
            nets: sel(&o.networks),
        };
        Params::Decider { conditions, outputs: p.outputs.iter().map(output).collect(), else_outputs: vec![] }
    }
    fn selector(&self, p: &CombinatorParams<'_>) -> Option<Params> {
        let plain = self.names.normal;
        Some(Params::Selector(match p.operation.as_deref().unwrap_or("select") {
            "select" => Selector::Select {
                max: p.select_max,
                index: self.operand(&p.index_signal, p.index_constant, &None),
                cmp: Cmp::Eq,
            },
            "count" => Selector::Count { output: self.sig(&p.count_signal) },
            "random" => Selector::Random { interval: p.random_update_interval.unwrap_or(1).clamp(1, u32::MAX as i64) as u32 },
            "stack-size" => Selector::StackSize,
            "rocket-capacity" => Selector::RocketCapacity,
            "quality-filter" => {
                let f = p.quality_filter.as_ref();
                let quality = f.and_then(|f| f.quality).unwrap_or(QualityId::NONE);
                Selector::QualityFilter { cmp: f.map_or(Cmp::Eq, |f| cmp(f.comparator)), quality }
            }
            "quality-transfer" if !p.select_quality_from_signal => {
                let text = p.quality_source_static.map(|q| q.0.get());
                let cx = Cx::new(self.names);
                let quality = text.and_then(|t| de::from_str::<QualityId>(t, &cx).ok()).unwrap_or(plain);
                let target = self.sig(&p.quality_destination_signal);
                Selector::QualityTransfer { source: QualitySource::Static(quality), target }
            }
            _ => return None,
        }))
    }

    // --- settings of other entities -----------------------------------------------

    pub(super) fn set_control(&mut self, b: &ControlBehavior<'_>) -> Take {
        let kind = self.kind().to_string();
        let ghost = matches!(kind.as_str(), "entity-ghost" | "tile-ghost");
        let Some(id) = self.cur.id.filter(|_| !ghost && !kind.ends_with("-combinator")) else {
            if ghost {
                self.summary.wait("circuit settings of markers");
            }
            return Ok(());
        };
        if b.connect_to_logistic_network {
            self.summary.wait("conditions on a robot network");
        }
        let when = b.circuit_condition.as_ref().map(|c| self.test(c)).unwrap_or_default();
        // A speaker has no switch for its condition: it always counts.
        let gated = b.circuit_enable_disable || b.circuit_condition_enabled || kind == "programmable-speaker";
        let mut c = Control { gated, when, input: sel(&b.input_networks), output: sel(&b.output_networks), ..Default::default() };
        let mut reads = |on: bool, bits: u32| c.reads |= if on { bits } else { 0 };
        reads(b.read_contents || b.read_content || b.circuit_read_contents, read::CONTENTS);
        reads(b.read_empty_slots, read::EMPTY_SLOTS);
        reads(b.read_temperature, read::TEMPERATURE);
        reads(b.read_fuel, read::FUEL);
        reads(b.circuit_read_ingredients, read::INGREDIENTS);
        reads(b.circuit_read_recipe_finished, read::FINISHED);
        reads(b.circuit_read_working, read::WORKING);
        reads(b.circuit_read_resources, read::RESOURCES);
        reads(b.resource_read_mode.as_deref() == Some("entire_patch"), read::PATCH);
        reads(b.circuit_read_contents && b.include_in_crafting, read::IN_CRAFTING);
        reads(b.read_charge || b.circuit_read_hand_contents, read::CONTENTS);
        reads(b.circuit_read_hand_contents && b.circuit_hand_read_mode.as_deref() == Some("pulse"), read::PULSE);
        reads(b.read_contents && b.read_contents_mode.as_deref() == Some("pulse"), read::PULSE);
        reads(b.read_contents && b.read_contents_mode.as_deref() == Some("entire_belt_hold"), read::WHOLE_BELT);
        match b.circuit_exclusive_mode_of_operation.as_deref() {
            Some("send_contents") => reads(true, read::CONTENTS),
            None | Some("none") => {}
            Some(_) => self.summary.wait("tanks that report their whole pool"),
        }
        for (on, bit) in [
            (b.circuit_set_filters, set::FILTERS),
            (b.circuit_set_stack_size, set::HAND_SIZE),
            (b.set_input_side, set::IN_SIDE),
            (b.set_output_side, set::OUT_SIDE),
            (b.circuit_set_recipe, set::RECIPE),
            (b.set_requests, set::REQUESTS),
        ] {
            c.sets |= if on { bit } else { 0 };
        }
        let own = match kind.as_str() {
            "lamp" => [&b.red_signal, &b.green_signal, &b.blue_signal, &b.rgb_signal],
            "accumulator" => [&b.output_signal, &None, &None, &None],
            "storage-tank" => [&b.temperature_signal, &None, &None, &None],
            "inserter" => [&b.circuit_stack_control_signal, &None, &None, &None],
            "assembling-machine" | "furnace" | "rocket-silo" => {
                [&b.circuit_recipe_finished_signal, &b.circuit_working_signal, &None, &None]
            }
            _ => [&b.empty_slots_signal, &None, &None, &None],
        };
        c.signals = own.map(|s| self.sig(s));
        let sides = [&b.input_left_condition, &b.input_right_condition, &b.output_left_condition, &b.output_right_condition];
        if sides.iter().any(|s| s.is_some()) {
            c.sides = sides.map(|s| s.as_ref().map(|s| self.test(s)).unwrap_or_default()).to_vec();
        }
        self.b.control(id, c, gated.then_some(!b.disabled));
        self.summary.placed_controls += 1;
        Ok(())
    }

    /// Lamps, speakers, switches and panels.
    pub(super) fn set_device(&mut self, e: &Entity<'_>, d: &Circuit<'_>) -> Take {
        let Some(id) = self.cur.id.filter(|_| self.cur.class == Live::Device) else {
            self.summary.wait(format!("state: {}", self.kind()));
            return Ok(());
        };
        let body = e.body.as_deref();
        let behavior = body.and_then(|b| b.control_behavior.as_deref());
        let cx = Cx::new(self.names);
        let settings = match self.kind() {
            "lamp" => DeviceSettings::Lamp {
                always_on: d.always_on,
                coloured: behavior.is_some_and(|b| b.use_colors),
                mode: match behavior.and_then(|b| b.color_mode.as_deref()) {
                    Some("components") => colour_mode::PARTS,
                    Some("packed_rgb") => colour_mode::PACKED,
                    _ => colour_mode::NAMED,
                },
                colour: body.and_then(|b| b.color.as_deref()).map_or(0xFF_FFFF, |c| {
                    [c.r, c.g, c.b].iter().fold(0, |all, v| all << 8 | f2i(v * 255.0 + 0.5).clamp(0, 255) as u32)
                }),
            },
            "power-switch" => DeviceSettings::Switch { closed: d.power_switch_state },
            "programmable-speaker" => {
                fn part<'t, T: de::De<'t> + Default>(j: Option<crate::de::Json<'t>>, cx: &Cx) -> Result<T, String> {
                    j.map_or(Ok(T::default()), |j| de::from_str(j.0.get(), cx).map_err(|e| e.to_string()))
                }
                let sound: SpeakerSound = part(behavior.and_then(|b| b.circuit_parameters), &cx)?;
                let play: SpeakerPlayback = part(d.parameters, &cx)?;
                let alert: SpeakerAlert = part(d.alert_parameters, &cx)?;
                DeviceSettings::Speaker {
                    instrument: sound.instrument_id.min(u16::MAX as u32) as u16,
                    note: sound.note_id.min(u16::MAX as u32) as u16,
                    pitched: sound.signal_value_is_pitch,
                    stop: sound.stop_playing_sounds,
                    polyphony: play.allow_polyphony,
                    volume: f2i(play.playback_volume.unwrap_or(1.0) * BP as f64 + 0.5).clamp(0, u16::MAX as i64) as u16,
                    volume_from: if play.volume_controlled_by_signal { self.sig(&play.volume_signal_id) } else { Sig::NONE },
                    reach: match play.playback_mode.as_deref() {
                        Some("surface") => 1,
                        Some("global") => 2,
                        _ => 0,
                    },
                    alert: alert.show_alert,
                    on_map: alert.show_on_map,
                    icon: self.sig(&alert.icon_signal_id),
                    text: alert.alert_message.as_deref().unwrap_or("").into(),
                }
            }
            "display-panel" => {
                let listed = behavior.and_then(|b| b.parameters);
                let mut texts: Vec<PanelText> = match listed {
                    Some(j) => de::from_str(j.0.get(), &cx).map_err(|e| e.to_string())?,
                    None => vec![],
                };
                if texts.is_empty() {
                    let text = match d.display_panel_text {
                        Some(j) => de::from_str::<Str>(j.0.get(), &cx).ok(),
                        None => None,
                    };
                    if text.is_some() || d.display_panel_icon.is_some() {
                        texts.push(PanelText { text, icon: d.display_panel_icon, condition: None });
                    }
                }
                let message = |t: &PanelText| PanelMessage {
                    when: t.condition.as_ref().map(|c| self.test(c)).unwrap_or_default(),
                    icon: self.sig(&t.icon),
                    text: t.text.as_deref().unwrap_or("").into(),
                };
                DeviceSettings::Panel {
                    always_show: d.display_panel_always_show,
                    on_map: d.display_panel_show_in_chart,
                    messages: texts.iter().map(message).collect(),
                }
            }
            _ => return Ok(()),
        };
        if !cx.drift.borrow().is_empty() {
            self.summary.wait("device settings with unknown parts");
        }
        self.b.device(id, settings);
        Ok(())
    }
}
