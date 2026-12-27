//! The reader against the player's own bundle, when there is one. Set
//! `TP_BUNDLE` to its folder, or keep it under `local/export/` of this checkout
//! or of one this worktree sits in. Prints counts only.

use std::path::{Path, PathBuf};
use tp_import::bundle::*;
use tp_import::{census, load_bundle, protos, report};
use tp_sim::Prototypes;

fn real() -> Option<PathBuf> {
    let is_bundle = |p: &PathBuf| ["manifest.json", "forces.jsonl"].iter().all(|f| p.join(f).is_file());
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

#[test]
fn census_matches() {
    let Some(path) = real() else { return };
    let c = census::compare(&Bundle::open(path).unwrap()).unwrap();
    assert!(c.differences.is_empty(), "{:#?}", c.differences);
    assert!(c.lines > 500);
}

#[test]
fn report_is_clean() {
    let Some(path) = real() else { return };
    let r = report::check(&Bundle::open(path).unwrap(), OnBadLine::Stop).unwrap();
    assert!(r.is_clean(), "{r}");
    assert!(r.references > 1_000_000);
}

#[test]
fn everything_maps_to_the_sink() {
    let Some(path) = real() else { return };
    assert!(matches!(load_bundle(path), Err(ImportError::NotWired { records }) if records > 900_000));
}

/// The key list of the slimmed parse misses nothing the tables use.
#[test]
fn slimmed_prototypes_equal_the_full_ones() {
    let Some(path) = real() else { return };
    let text = std::fs::read_to_string(path.join("prototypes.json")).unwrap();
    let full: Prototypes = protos::from_value(&serde_json::from_str(&text).unwrap()).unwrap();
    assert_eq!(protos::parse(&text).unwrap().digest(), full.digest());
}
