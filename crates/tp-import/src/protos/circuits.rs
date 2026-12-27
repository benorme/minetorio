//! Circuits: devices, and signals with their display order.

use super::*;
use tp_sim::control::device;
use tp_sim::signals::{special, SignalKind, VirtualProto};

/// Data of an entity that is only a circuit device.
pub(super) fn device(c: &Ctx<'_>, kind: &str, v: &Value) -> Res<Option<EntityData>> {
    let kind = match kind {
        "constant-combinator" => device::CONSTANT,
        "arithmetic-combinator" => device::ARITHMETIC,
        "decider-combinator" => device::DECIDER,
        "selector-combinator" => device::SELECTOR,
        "lamp" => device::LAMP,
        "power-switch" => device::SWITCH,
        "programmable-speaker" => device::SPEAKER,
        "display-panel" => device::PANEL,
        _ => return Ok(None),
    };
    let usage = energy(v, "active_energy_usage")?.max(energy(v, "energy_usage_per_tick")?);
    let reach = units(num(v, "circuit_wire_max_distance", num(v, "wire_max_distance", 0.0)));
    // Their stated usage is all they draw.
    Ok(Some(EntityData::Device { kind, usage, source: c.source(&v["energy_source"], 0)?, reach }))
}

/// `0xRRGGBB` of three shares of one, listed or named.
fn colour(v: &Value) -> u32 {
    let part = |i: usize, key: &str| v[i].as_f64().or(v[key].as_f64()).unwrap_or(0.0);
    [part(0, "r"), part(1, "g"), part(2, "b")].iter().fold(0, |c, p| c << 8 | scaled(*p, 255.0).clamp(0, 255) as u32)
}

pub(super) fn fill(p: &mut Prototypes, root: &Value) -> Res<()> {
    let colours: BTreeMap<&str, u32> = category(root, "lamp")
        .flat_map(|(_, v)| list(&v["signal_to_color_mapping"]))
        .filter(|m| m["type"].as_str() == Some("virtual"))
        .filter_map(|m| Some((m["name"].as_str()?, colour(&m["color"]))))
        .collect();
    let rows = category(root, "virtual-signal").map(|(name, _)| {
        let special = match name.as_str() {
            "signal-each" => special::EACH,
            "signal-anything" => special::ANYTHING,
            "signal-everything" => special::EVERYTHING,
            _ => special::NONE,
        };
        let hue = colours.get(name.as_str());
        (name.clone(), VirtualProto { special, is_colour: hue.is_some(), colour: hue.copied().unwrap_or(0) })
    });
    p.signals.virtuals = Table::new(rows.collect())?;

    // Within a kind, signals are shown by group, subgroup, own order, name.
    let place = |v: &Value| {
        let sub = &root["item-subgroup"][v["subgroup"].as_str().unwrap_or("other")];
        let group = &root["item-group"][sub["group"].as_str().unwrap_or("")];
        [group, sub, v].map(|x| (x["order"].as_str().unwrap_or("").to_string(), x["name"].as_str().unwrap_or("").to_string()))
    };
    let mut order = |kind: SignalKind, rows: &mut dyn Iterator<Item = (Option<usize>, &Value)>| {
        let mut all: Vec<_> = rows.filter_map(|(i, v)| Some((place(v), i? as u16))).collect();
        all.sort();
        p.signals.order.extend(all.into_iter().map(|(_, i)| (kind as u8, i)));
    };
    let mut virtuals = category(root, "virtual-signal").map(|(n, v)| (p.virtual_signals.find(n), v));
    order(SignalKind::Virtual, &mut virtuals);
    let stacks = root.as_object().into_iter().flatten().filter_map(|c| c.1.as_object()).flatten();
    let mut items = stacks.filter(|(_, v)| !v["stack_size"].is_null()).map(|(n, v)| (p.items.find(n), v));
    order(SignalKind::Item, &mut items);
    let mut fluids = category(root, "fluid").map(|(n, v)| (p.fluids.find(n), v));
    order(SignalKind::Fluid, &mut fluids);
    Ok(())
}
