//! Worlds as each form stored them, in `older/<form>/`. They stand for the worlds of players:
//! once a form is on `main` its files are never written again.

use std::collections::BTreeSet;
use std::path::{Path, PathBuf};
use tp_base::{form, PlayerId, SurfaceId};
use tp_sim::{Action, ActionKind, World};

const HOW: &str = "TP_BLESS=1 cargo test --profile quick -p tp-ffi";
const LIST: &str = "the list `forms!` in crates/tp-base/src/form.rs";

const SPLIT: &str = "a splitter sends its first piece right, and arms lay on it by turns, so what lies behind it comes sooner or later";

const ARMS: &str = "arms at belts have an order, turn on the way they turned last and by steps of 24 bits, so they come sooner or later and draw a little more or less";

const DOORS: &str = "robots that were on their way when it was stored had waited for no door, and nobody had noted who was out longest";

/// What is meant to be different when a scene comes from a file of an older form: files before
/// this form (`form::X + 1` if those of X differ too), the scene or "" for all, the part of the
/// world as in `World::sums`, and why.
const DIFFERENT: &[(u32, &str, &str, &str)] = &[
    (form::MENUS, "yard.tps", "rules", "the rules of this scene say more of what is made by hand"),
    (form::MENUS, "line.tps", "grid", "a machine pays in full for the tick in which a craft ends"),
    (form::MENUS, "line.tps", "stats", "and what it paid is counted"),
    (form::MENUS, "factory.tps", "grid", "a machine pays in full for the tick in which a craft ends"),
    (form::MENUS, "factory.tps", "stats", "and what it paid is counted"),
    (form::PLACING, "pipes.tps", "grid", "a new pole is wired to more of those round it, as in the original"),
    // `poles_are_the_same` holds the two benches themselves against each other.
    (form::MENUS, "poles.tps", "grid", "the far bench is joined to its pole when the world is opened, not when it was built"),
    (form::MENUS, "poles.tps", "circ", "so whoever reads the network looks once more"),
    (form::MENUS, "poles.tps", "ents", "and its timer, started once more, has another running number"),
    (form::MENUS, "poles.tps", "clocks", "which is kept there"),
    (form::MENUS, "poles.tps", "wheel", "and there"),
    (form::MENUS, "poles.tps", "stats", "and what the network was asked for before that is less"),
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
    (form::FLOORS, "yard.tps", "rules", "the yard has three items more, which are laid on the ground"),
    (form::FLOORS, "yard.tps", "circ", "so there are more signals"),
    (form::FLOORS, "yard.tps", "robots", "and more that robots carry"),
    (form::FLOORS, "yard.tps", "stats", "and more to be counted"),
    (form::OVER, "yard.tps", "rules", "the yard has five things more to build, and they are in groups"),
    (form::OVER, "yard.tps", "circ", "so there are more signals"),
    (form::OVER, "yard.tps", "robots", "and more that robots carry"),
    (form::OVER, "yard.tps", "stats", "and more to be counted"),
    (form::FLUIDS, "pipes.tps", "fluids", "a machine fills from its pipe while it works, and by other amounts"),
    (form::FLUIDS, "pipes.tps", "pipes", "so other amounts are left in the pipes"),
    (form::FLUIDS, "pipes.tps", "stats", "and on the way to the machines"),
    (form::FLUIDS, "pipes.tps", "grid", "so they work, and draw, at other times"),
    (form::FLUIDS, "pipes.tps", "inserters", ARMS),
    (form::FLUIDS, "line.tps", "inserters", ARMS),
    (form::FLUIDS, "line.tps", "grid", ARMS),
    (form::FLUIDS, "line.tps", "stats", ARMS),
    (form::FLUIDS, "factory.tps", "inserters", ARMS),
    (form::FLUIDS, "factory.tps", "grid", ARMS),
    (form::FLUIDS, "factory.tps", "stats", ARMS),
    (form::FLUIDS, "flight.tps", "grid", ARMS),
    (form::FLUIDS, "flight.tps", "stats", ARMS),
    (form::DOORS, "robots.tps", "robots", DOORS),
    (form::DOORS, "robots.tps", "wheel", DOORS),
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

/// A scene as a form stored it, opened with the rules of today's.
pub fn stored(form: &str, scene: &str, today: &World) -> World {
    World::open(&std::fs::read(folder(form).join(scene)).unwrap(), Some(today.protos())).unwrap().0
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

/// `survival/meadow.tps` is land that the fourth demo's own code began and stored with three chunks of it open. What it
/// said would lie in the 358 others up to nine away, and what stood in two of them once they were opened, is written down
/// here: nobody finds the edge of what they have seen by a lake cut in two.
#[test]
fn land_goes_on_as_it_was_begun() {
    const S: SurfaceId = SurfaceId(1);
    let ahead = || (-9..=9).flat_map(|y| (-9..=9).map(move |x| (x, y))).filter(|c| !matches!(c, (0 | 1, 0) | (0, 1)));
    let mix = |h: u64, v: i64| (h ^ v as u64).wrapping_mul(0x100_0000_01B3).rotate_left(23);
    let told = |w: &World| {
        ahead().fold(0xCBF2_9CE4_8422_2325, |h, (x, y)| {
            let (ground, ore) = w.unopened(S, x, y).expect("not open yet").look();
            let h = ground.iter().fold(h, |h, t| mix(h, t.0 as i64));
            ore.iter().fold(h, |h, o| mix(mix(mix(h, o.0 as i64), o.1 .0 as i64), o.2 as i64))
        })
    };
    let stands = |w: &World, (x, y): (i32, i32)| {
        let ids = w.surface(S).unwrap().entities_in(x, y);
        let mut all: Vec<_> = ids.iter().map(|e| w.entities().info(*e).unwrap()).map(|i| (i.pos.y, i.pos.x, i.proto.0)).collect();
        all.sort();
        all.iter().fold(0, |h, p| mix(mix(mix(h, p.0 as i64), p.1 as i64), p.2 as i64)) ^ all.len() as u64
    };
    let (w, _) = World::open(&std::fs::read(folder("SURVIVAL").join("meadow.tps")).unwrap(), None).unwrap();
    assert_eq!(told(&w), 0x2A42_DC6E_C028_3F71);
    // And so it does after it was saved in today's form.
    let mut w = World::load(&w.save()).unwrap();
    assert_eq!(told(&w), 0x2A42_DC6E_C028_3F71);
    let two = [(3, -2), (-1, 0)];
    w.push_action(Action { tick: w.now(), player: PlayerId(0), seq: 1, kind: ActionKind::OpenChunks { surface: S, chunks: two.to_vec() } }).unwrap();
    (0..5).for_each(|_| w.tick());
    assert_eq!(two.map(|c| stands(&w, c)), [0x6771_8A66_B424_D750, 0xF6FE_4C2A_DAC7_2F21]);
}
