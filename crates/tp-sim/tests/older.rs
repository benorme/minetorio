//! Stored worlds of an older form, opened with rules that are kept and without.

use tp_base::*;
use tp_sim::floors::{Floor, Lays};
use tp_sim::proto::{ItemProto, Product, Prototypes, Table, TileProto};
use tp_sim::signals::{Place, SignalKind};
use tp_sim::testing::protos;
use tp_sim::World;

/// Stored by the form before `places` and `groups` came into the rules.
fn stored() -> Vec<u8> {
    std::fs::read(concat!(env!("CARGO_MANIFEST_DIR"), "/../tp-ffi/older/survival/factory.tps")).unwrap()
}
/// Rules that say where each item is shown: one row after the other, in two groups.
fn with_places(mut p: Prototypes) -> Prototypes {
    let place = |i: usize| Place { kind: SignalKind::Item as u8, index: i as u16, group: i as u16 / 4, row: i as u16 };
    p.signals.places = (0..p.items.len()).map(place).collect();
    p.signals.groups = vec!["first".into(), "second".into()];
    p.index();
    p
}
fn shown(p: &Prototypes) -> Vec<(String, u16)> {
    p.signals.places.iter().map(|s| (p.items.name(s.index as usize).into(), s.row)).collect()
}

#[test]
fn without_kept_rules_the_stated_values_hold() {
    let (w, older) = World::open(&stored(), None).unwrap();
    let older = older.unwrap();
    assert_eq!(older.form, form::SURVIVAL);
    assert!(older.told[0].contains("no rules are kept"), "{:?}", older.told);
    assert!(w.protos().signals.places.is_empty());
}

/// Up to `MENUS` a thing gave a fixed number when it was taken away. Now a rock's is drawn.
#[test]
fn what_mining_gives() {
    let mined = |w: &World, name: &str| {
        let p = w.protos();
        let e = p.entity(name).unwrap();
        p.entities[e.idx()].mined.iter().map(|m| (p.items.name(m.item.idx()).to_string(), m.min, m.max, m.chance)).collect::<Vec<_>>()
    };
    let crate_ = |w: &World| mined(w, "crate");
    let ash = |min, max| vec![("ash".to_string(), min, max, Product::plain(ItemId(0), 1).chance)];
    // Nobody kept rules: the number it had, for certain.
    let (w, _) = World::open(&stored(), None).unwrap();
    assert_eq!(crate_(&w), ash(1, 1));
    // They are kept, and say more, also of something that the world does not have.
    let mut rules = protos();
    let id = |n: &str| rules.item(n).unwrap();
    let new = vec![Product { min: 3, max: 9, ..Product::plain(id("ash"), 1) }, Product::plain(id("tuner-fine"), 2)];
    assert!(rules.entities.edit("crate", |e| e.mined = new));
    let (w, _) = World::open(&stored(), Some(&rules)).unwrap();
    assert_eq!(crate_(&w), [ash(3, 9), vec![("tuner-fine".into(), 2, 2, ash(1, 1)[0].3)]].concat());
    assert_eq!(mined(&w, "kiln"), ash(1, 1));
    // What is stored in today's form keeps it, whatever rules there are.
    let (w, older) = World::open(&w.save(), Some(&protos())).unwrap();
    assert!(older.is_none() && crate_(&w)[0].2 == 9);
}

/// What items lay on the ground came with `FLOORS`.
#[test]
fn what_items_lay() {
    assert!(World::open(&stored(), None).unwrap().0.protos().extra.floors.lays.is_empty(), "nobody kept rules");
    // Tiles have other numbers in the rules that are kept, and two of them the world does not have.
    let mut rules = protos();
    let mut tiles: Vec<(String, TileProto)> = rules.tiles.iter().map(|(n, t)| (n.into(), t.clone())).collect();
    tiles.extend(["aa-first", "aa-other"].map(|n| (n.into(), TileProto::default())));
    rules.tiles = Table::new(tiles).unwrap();
    rules.index();
    let names = rules.clone();
    let tile = |n: &str| names.tile(n).unwrap();
    let (ash, fine, bog) = (names.item("ash").unwrap(), names.item("tuner-fine").unwrap(), tile("bog"));
    let made = |item, next| Floor { item, count: 1, ground: true, next };
    let mut f = tp_sim::floors::FloorProtos::default();
    f.lays = [(ash, Lays { tile: bog, on: vec![tile("aa-first"), bog], space: false }), (fine, Lays { tile: tile("aa-other"), on: vec![bog], space: false })].into();
    f.made = [(bog, made(ash, bog)), (tile("aa-other"), made(fine, bog))].into();
    rules.extra.floors = f;
    let (w, _) = World::open(&stored(), Some(&rules)).unwrap();
    let (p, f) = (w.protos(), &w.protos().extra.floors);
    let (ash, bog) = (p.item("ash").unwrap(), p.tile("bog").unwrap());
    assert_ne!(bog, tile("bog"));
    assert_eq!(f.lays, [(ash, Lays { tile: bog, on: vec![bog], space: false })].into());
    assert_eq!(f.made, [(bog, made(ash, bog))].into());
}

#[test]
fn the_same_rules_give_what_is_missing() {
    let rules = with_places(protos());
    let (mut w, older) = World::open(&stored(), Some(&rules)).unwrap();
    assert_eq!(shown(w.protos()), shown(&rules));
    assert_eq!(w.protos().signals.groups, rules.signals.groups);
    let told = older.unwrap().told;
    assert!(told.iter().any(|l| l.contains("places") && l.contains("from the kept rules")), "{told:?}");

    // Nothing else is different, and what was decided is kept: other rules change nothing now.
    let (mut plain, _) = World::open(&stored(), None).unwrap();
    let (mut again, older) = World::open(&w.save(), Some(&protos())).unwrap();
    assert!(older.is_none());
    for _ in 0..1000 {
        [&mut w, &mut plain, &mut again].into_iter().for_each(World::tick);
    }
    assert_eq!(w.checksum(), again.checksum());
    let apart: Vec<_> = w.sums().into_iter().zip(plain.sums()).filter(|(a, b)| a != b).map(|(a, _)| a.0).collect();
    assert_eq!(apart, ["rules"]);
}

#[test]
fn other_rules_are_matched_by_name() {
    let mut p = protos();
    let mut items: Vec<_> = p.items.iter().filter(|i| i.0 != "tuner-fine").map(|(n, i)| (n.to_string(), i.clone())).collect();
    items.extend(["aa-first", "murk-more"].map(|n| (n.into(), ItemProto::default())));
    p.items = Table::new(items).unwrap();
    let rules = with_places(p);
    let (w, older) = World::open(&stored(), Some(&rules)).unwrap();
    // The two that this world does not have are left out, the others have its numbers.
    let mut want = shown(&rules);
    want.retain(|(n, _)| w.protos().item(n).is_some());
    assert_eq!((want.len(), rules.items.len()), (8, 10));
    assert_eq!(shown(w.protos()), want);
    assert!(!older.unwrap().told.is_empty());
}

#[test]
fn what_cannot_be_opened_is_said() {
    let why = |b: &[u8]| World::open(b, None).err().unwrap();
    let good = stored();
    let form = |n: u32| {
        let mut b = good.clone();
        b[4..8].copy_from_slice(&n.to_le_bytes());
        b
    };
    assert_eq!(why(&form(form::FIRST - 1)), SnapError::Invalid("older snapshot version than any that opens"));
    assert_eq!(why(&form(form::NEWEST + 1)), SnapError::Invalid("newer snapshot version"));
    // A form that is only written over is found out.
    assert_eq!(why(&form(form::NEWEST)), SnapError::Invalid("snapshot is damaged"));
    let mut hurt = good.clone();
    hurt[good.len() / 2] ^= 1;
    assert_eq!(why(&hurt), SnapError::Invalid("snapshot is damaged"));
    for cut in [0, 3, 7, 8, 15, 100, good.len() - 1] {
        assert!(World::open(&good[..cut], None).is_err());
    }
}
