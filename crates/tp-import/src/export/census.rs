//! `census.json`, a summary for people, and `locale.json`, the names of things.

use super::json::{self, Form, Json, Number, Object};
use super::{io, parse, read_text, Res, Watch};
use std::borrow::Cow;
use std::path::Path;

const LOCALE: &str = "-locale.json";

/// The display names of every `*-locale.json` dump, by category.
pub fn locale(script_output: &Path, watch: &Watch) -> Res<Vec<u8>> {
    let mut files = Vec::new();
    for entry in std::fs::read_dir(script_output).map_err(io(script_output))? {
        let name = entry.map_err(io(script_output))?.file_name();
        if let Some(category) = name.to_str().and_then(|n| n.strip_suffix(LOCALE)) {
            files.push(category.to_string());
        }
    }
    files.sort_by_cached_key(|category| format!("{category}{LOCALE}"));
    let mut out = b"{".to_vec();
    for category in files {
        let file = script_output.join(format!("{category}{LOCALE}"));
        let text = read_text(&file)?;
        let table = parse(&text, &file, watch)?;
        if let Some(names) = table.get("names").filter(|n| n.is_true()) {
            if out.len() > 1 {
                out.push(b',');
            }
            json::write(&Json::str(&category), Form::Plain, &mut out);
            out.push(b':');
            json::write(names, Form::Plain, &mut out);
        }
    }
    out.extend(b"}\n");
    Ok(out)
}

/// A field that must be there.
fn field<'j, 'a>(v: &'j Json<'a>, key: &str) -> Result<&'j Json<'a>, String> {
    v.get(key).ok_or_else(|| format!("no {key} in the manifest"))
}

/// A table of counts, largest first. The manifest leaves out an empty one.
fn largest_first<'a>(v: &Json<'a>, key: &str) -> Json<'a> {
    let counts = v.get(key).map_or(&[][..], |c| c.object().entries());
    let mut counts: Vec<_> = counts.iter().map(|(k, v)| (v.number().unwrap_or(Number::Int(0)), k, v)).collect();
    counts.sort_by(|a, b| b.0.order(a.0));
    let mut out = Object::default();
    counts.into_iter().for_each(|(_, k, v)| out.push(k.clone(), v.clone()));
    Json::Object(out)
}

fn sum<'j, 'a: 'j>(values: impl Iterator<Item = Option<&'j Json<'a>>>) -> Json<'static> {
    Json::int(values.map(|v| v.and_then(Json::number).and_then(Number::whole).unwrap_or(0)).sum::<i64>())
}

/// The text of `census.json`, from the bundle's own manifest and forces.
pub fn census(manifest: &Json, forces: &[Json]) -> Result<Vec<u8>, String> {
    let list = manifest.get("surfaces").map_or(&[][..], Json::list);
    let mut surfaces = Object::default();
    for s in list {
        let belts = field(s, "belts")?;
        let mut row = Object::default();
        row.push("platform", s.get("platform").cloned().unwrap_or(Json::Null));
        row.push("chunks", field(s, "chunks")?.clone());
        row.push("entities", field(s, "entities")?.clone());
        row.push("entities_by_type", largest_first(s, "by_type"));
        row.push("entities_by_name", largest_first(s, "by_name"));
        row.push("tiles_by_name", largest_first(s, "tiles"));
        row.push("belt_items", field(belts, "items")?.clone());
        row.push("belt_stacks", field(belts, "stacks")?.clone());
        row.push("fluid_segments", field(s, "fluid_segments")?.clone());
        let name = field(s, "name")?.as_str().ok_or("a surface's name is not a text")?;
        surfaces.set(Cow::Owned(name.to_string()), Json::Object(row));
    }
    let mut research = Object::default();
    for f in forces {
        let technologies = f.get("technologies").map(Json::object).cloned().unwrap_or_default();
        let mut row = Object::default();
        row.push("technologies_researched", sum(technologies.values().map(|t| t.get("researched"))));
        row.push("technologies_total", Json::int(technologies.len() as i64));
        row.push("current_research", f.get("current_research").cloned().unwrap_or(Json::Null));
        row.push("research_progress", f.get("research_progress").cloned().unwrap_or(Json::int(0)));
        let mut bonuses = Object::default();
        for (k, v) in f.object().entries() {
            let is_number = matches!(v, Json::Text(_) | Json::Number(_));
            if (k.contains("bonus") || k.contains("modifier")) && is_number && v.is_true() {
                bonuses.push(k.clone(), v.clone());
            }
        }
        row.push("bonuses", Json::Object(bonuses));
        let none = Json::Object(Object::default());
        row.push("recipe_productivity", f.get("recipe_productivity").cloned().unwrap_or(none));
        let name = f.get("name").and_then(Json::as_str).ok_or("a force without its name")?;
        research.set(Cow::Owned(name.to_string()), Json::Object(row));
    }
    let of_types = |types: &[&str]| {
        sum(list.iter().flat_map(|s| types.iter().map(move |t| s.get("by_type").and_then(|b| b.get(t)))))
    };
    let mut totals = field(manifest, "totals")?.object().clone();
    totals.set("entities", sum(list.iter().map(|s| s.get("entities"))));
    totals.set("belt_items", sum(list.iter().map(|s| s.get("belts").and_then(|b| b.get("items")))));
    totals.set("robots_in_flight", of_types(&["logistic-robot", "construction-robot"]));
    totals.set("rolling_stock", of_types(&["locomotive", "cargo-wagon", "fluid-wagon", "artillery-wagon"]));

    let mut census = Object::default();
    census.push("tick", field(manifest, "tick")?.clone());
    census.push("totals", Json::Object(totals));
    census.push("surfaces", Json::Object(surfaces));
    census.push("forces", Json::Object(research));
    let mut out = Vec::new();
    json::write_indented(&Json::Object(census), 0, &mut out);
    out.push(b'\n');
    Ok(out)
}
