//! Worlds as each form stored them, in `older/<form>/`. They stand for the worlds of players:
//! once a form is on `main` its files are never written again.

use std::collections::BTreeSet;
use std::path::{Path, PathBuf};
use tp_base::form;
use tp_sim::World;

const HOW: &str = "TP_BLESS=1 cargo test --profile quick -p tp-ffi";
const LIST: &str = "the list `forms!` in crates/tp-base/src/form.rs";

const SPLIT: &str = "a splitter sends its first piece right, and arms lay on it by turns, so what lies behind it comes sooner or later";

/// What is meant to be different when a scene comes from a file of an older form: files before
/// this form, the scene or "" for all, the part of the world as in `World::sums`, and why.
const DIFFERENT: &[(u32, &str, &str, &str)] = &[
    (form::MENUS, "yard.tps", "rules", "the rules of this scene say more of what is made by hand"),
    (form::MENUS, "line.tps", "grid", "a machine pays in full for the tick in which a craft ends"),
    (form::MENUS, "line.tps", "stats", "and what it paid is counted"),
    (form::MENUS, "factory.tps", "grid", "a machine pays in full for the tick in which a craft ends"),
    (form::MENUS, "factory.tps", "stats", "and what it paid is counted"),
    (form::PLACING, "pipes.tps", "grid", "a new pole is wired to more of those round it, as in the original"),
    (form::PLACING, "line.tps", "belts", SPLIT),
    (form::PLACING, "factory.tps", "belts", SPLIT),
    (form::PLACING, "factory.tps", "crafters", SPLIT),
    (form::PLACING, "factory.tps", "drills", SPLIT),
    (form::PLACING, "factory.tps", "ents", SPLIT),
    (form::PLACING, "factory.tps", "forces", SPLIT),
    (form::PLACING, "factory.tps", "inserters", SPLIT),
    (form::PLACING, "factory.tps", "inv", SPLIT),
    (form::PLACING, "factory.tps", "labs", SPLIT),
    (form::PLACING, "factory.tps", "wheel", SPLIT),
    (form::PLACING, "factory.tps", "grid", SPLIT),
    (form::PLACING, "factory.tps", "stats", SPLIT),
    (form::PLACING, "rail.tps", "ents", "the test's railway stands on its grid of two tiles now"),
    (form::PLACING, "rail.tps", "rails", "the test's railway stands on its grid of two tiles now"),
    (form::PLACING, "rail.tps", "surfaces", "the test's railway stands on its grid of two tiles now"),
    (form::PLACING, "yard.tps", "rules", "the yard has four things more to build, and an item for each"),
    (form::PLACING, "yard.tps", "circ", "so there are more signals"),
    (form::PLACING, "yard.tps", "robots", "and more that robots carry"),
    (form::PLACING, "yard.tps", "stats", "and more to be counted"),
];

fn all() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("older")
}
fn folder(name: &str) -> PathBuf {
    all().join(name.to_lowercase())
}

/// Stores a scene in today's form, unless there is one that opens.
pub fn keep(scene: &str, bytes: &[u8]) {
    let to = folder(form::ALL.last().unwrap().1);
    let good = |b: Vec<u8>| World::form_of(&b) == Ok(form::NEWEST) && World::load(&b).is_ok();
    if !std::fs::read(to.join(scene)).is_ok_and(good) {
        std::fs::create_dir_all(&to).unwrap();
        std::fs::write(to.join(scene), bytes).unwrap();
    }
}

/// A scene that only stands here: written when blessing, and compared.
pub fn scene(name: &str, make: impl Fn() -> Vec<u8>) {
    let today = make();
    if std::env::var_os("TP_BLESS").is_some() {
        keep(name, &today);
    }
    agree(name, &today);
}

fn apart(a: &World, b: &World) -> BTreeSet<&'static str> {
    a.sums().into_iter().zip(b.sums()).filter(|(a, b)| a != b).map(|(a, _)| a.0).collect()
}

/// A scene that is made today, and the same as older forms stored it, are one world: as they
/// are opened, and after ten seconds.
pub fn agree(scene: &str, today: &[u8]) {
    for &(number, name) in form::ALL {
        let Ok(bytes) = std::fs::read(folder(name).join(scene)) else { continue };
        let mut new = World::load(today).unwrap();
        let (mut old, _) = World::open(&bytes, Some(new.protos())).unwrap_or_else(|e| panic!("{scene} of {name}: {e:?}"));
        let meant: BTreeSet<_> = DIFFERENT.iter().filter(|d| number < d.0 && (d.1.is_empty() || d.1 == scene)).map(|d| d.2).collect();
        let look = |old: &World, new: &World, when: &str| {
            let found = apart(old, new);
            assert!(found.is_subset(&meant), "{scene}, stored by {name}, differs {when} from what is made today in {found:?}; meant are {meant:?}, in DIFFERENT");
        };
        look(&old, &new, "as it is opened");
        for _ in 0..600 {
            old.tick();
            new.tick();
        }
        look(&old, &new, "after ten seconds");
    }
}

#[test]
fn every_older_form_opens() {
    let mut there: BTreeSet<String> = std::fs::read_dir(all()).unwrap().map(|d| d.unwrap().file_name().into_string().unwrap()).collect();
    for &(number, name) in form::ALL {
        let files = std::fs::read_dir(folder(name)).map_or(vec![], |d| d.map(|f| f.unwrap().path()).collect());
        assert!(!files.is_empty(), "the form {name} has no stored worlds to test with. If it is new: {HOW}, and commit older/{}", name.to_lowercase());
        there.remove(&name.to_lowercase());
        for file in files {
            let bytes = std::fs::read(&file).unwrap();
            let had = u32::from_le_bytes(bytes[4..8].try_into().unwrap());
            assert_eq!(
                had, number,
                "{name} was form {had} when its worlds were stored, and in {LIST} it is {number} now. A line that is on main \
                 stays where it is, and new ones stand behind it: move the line of the newer form to the end. If {name} is the \
                 newer one and only moved behind others, delete older/{} and store it anew: {HOW}",
                name.to_lowercase()
            );
            let (mut w, older) = World::open(&bytes, None).unwrap_or_else(|e| {
                panic!(
                    "{} does not open: {e:?}. A stored field came, went or changed since {name}: it needs a note beside its \
                     declaration, and a new form at the end of {LIST} if there is none yet. See docs/DESIGN.md, Snapshots",
                    file.display()
                )
            });
            assert_eq!(older.map(|o| o.form), (number != form::NEWEST).then_some(number));
            // It is played, saved in today's form, and opened again.
            (0..300).for_each(|_| w.tick());
            let (mut again, older) = World::open(&w.save(), None).unwrap();
            assert!(older.is_none());
            for _ in 0..300 {
                w.tick();
                again.tick();
            }
            assert_eq!(apart(&w, &again), BTreeSet::new(), "{}", file.display());
        }
    }
    assert!(there.is_empty(), "older/ has worlds of {there:?}, and {LIST} no such form");
}
