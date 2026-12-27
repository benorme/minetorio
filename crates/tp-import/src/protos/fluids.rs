//! Fluids and heat: what `Prototypes::plumbing` and the fluid side of ores want
//! to know beyond the entity prototypes.

use super::*;
use tp_sim::plumbing::HeatProto;

/// Heat buffers sit in their own field, or for machines that heat drives in the
/// energy source.
fn heat_buffer(v: &Value) -> Option<&Value> {
    let source = &v["energy_source"];
    [&v["heat_buffer"], source].into_iter().find(|b| b["specific_heat"].is_string())
}

fn heat(b: &Value) -> Res<HeatProto> {
    let least = num(b, "default_temperature", 15.0);
    Ok(HeatProto {
        per_degree: energy(b, "specific_heat")?,
        max_transfer: energy(b, "max_transfer")?,
        max_temp: num(b, "max_temperature", 0.0),
        min_gradient: num(b, "min_temperature_gradient", 1.0),
        min_working: num(b, "min_working_temperature", least),
        ports: list(&b["connections"])
            .iter()
            .map(|c| PipePort { pos: point(&c["position"]), dir: Dir((int(c, "direction", 0) & 15) as u8), underground: 0 })
            .collect(),
    })
}

/// The boxes a recipe's fluids name, counted from zero; those that name none
/// take what is left, in order.
fn boxes(rows: &Value) -> Option<Vec<u8>> {
    let named: Vec<Option<u8>> = list(rows)
        .iter()
        .filter(|i| i["type"].as_str() == Some("fluid"))
        .map(|i| i["fluidbox_index"].as_u64().map(|n| n.clamp(1, 255) as u8 - 1))
        .collect();
    named.iter().any(Option::is_some).then(|| {
        let mut free = (0u8..).filter(|b| !named.contains(&Some(*b)));
        named.iter().map(|n| n.unwrap_or_else(|| free.next().unwrap_or(u8::MAX))).collect()
    })
}

impl Ctx<'_> {
    /// Fluid products of mining.
    pub(super) fn mined_fluids(&self, mine: &Value) -> Vec<FluidOut> {
        let fluids = list(&mine["results"]).iter().filter(|r| r["type"].as_str() == Some("fluid"));
        fluids
            .map(|p| FluidOut {
                fluid: self.fluid(&p["name"]),
                amount: fluid_units(num(p, "amount", 0.0)),
                temp: num(p, "temperature", f64::MIN),
                no_bonus: 0,
            })
            .collect()
    }
}

pub(super) fn fill(p: &mut Prototypes, c: &Ctx<'_>, root: &Value) -> Res<()> {
    p.plumbing.max_extent = uint(&root["utility-constants"]["default"], "default_pipeline_extent", 0);
    for kind in entity_kinds() {
        for (name, v) in category(root, kind) {
            let Some(id) = p.entity(name) else { continue };
            if let Some(b) = heat_buffer(v) {
                p.plumbing.heat.insert(id, heat(b).map_err(|e| format!("{name}: {e}"))?);
            }
            if v["fluid_source_offset"].is_array() {
                p.plumbing.intakes.insert(id, point(&v["fluid_source_offset"]));
            }
        }
    }
    for (name, v) in category(root, "tile").filter(|t| t.1["fluid"].is_string()) {
        if let Some(t) = p.tile(name) {
            p.plumbing.tile_fluids.insert(t, c.fluid(&v["fluid"]));
        }
    }
    for (name, v) in category(root, "recipe") {
        let (ins, outs) = (boxes(&v["ingredients"]), boxes(&v["results"]));
        if let (Some(r), true) = (p.recipe(name), ins.is_some() || outs.is_some()) {
            let order = |n: usize| (0..n as u8).collect();
            let row = &p.recipes[r.idx()];
            let both = (ins.unwrap_or_else(|| order(row.fluids_in.len())), outs.unwrap_or_else(|| order(row.fluids_out.len())));
            p.plumbing.recipe_boxes.insert(r, both);
        }
    }
    Ok(())
}
