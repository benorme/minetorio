//! Creatures against the real game: `exporter/record_raids.sh` lets ten groups
//! march on a wall there, and here the same groups march on the same wall.
//! Skipped without the recordings, which are never part of the repository.
//!
//! The two are not compared step by step, only in what a player sees: where they
//! stop to strike, how a group is spread while it marches, when it arrives.

use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::OnceLock;
use tp_base::*;
use tp_import::load::{build, Imported};
use tp_import::Bundle;
use tp_sim::combat_protos::{BodyId, State};

const TILE: f64 = 256.0;
const LANES: usize = 10;
/// Below it, twelve of one kind; from it on, a raid of all kinds.
const MIXED: usize = 8;

fn find(what: &str) -> Option<PathBuf> {
    Path::new(env!("CARGO_MANIFEST_DIR")).ancestors().map(|a| a.join("local/export").join(what)).find(|p| p.exists())
}
fn rows(f: PathBuf) -> Vec<Vec<String>> {
    std::fs::read_to_string(f).unwrap().lines().map(|l| l.split(' ').map(String::from).collect()).collect()
}

/// Where everybody was, by tick and creature; missing once it is dead.
type Moves = Vec<Vec<Option<(i32, i32)>>>;

struct Scene {
    lane: Vec<usize>,
    kind: Vec<String>,
    turrets: i32,
    /// The game's, and ours.
    real: Moves,
    ours: Moves,
    /// Blows on walls and turrets by lane, damage done, and how many fell.
    real_hits: Vec<Toll>,
    our_hits: Vec<Toll>,
}
#[derive(Clone, Default, Debug)]
struct Toll {
    /// When each fell.
    walls: Vec<usize>,
    turrets: Vec<usize>,
    /// The first blow.
    first: Option<usize>,
}
impl Toll {
    /// How many fell within so many ticks of the first blow.
    fn after(&self, ticks: usize) -> (usize, usize) {
        self.by(self.first.unwrap_or(0) + ticks)
    }
    fn by(&self, tick: usize) -> (usize, usize) {
        let n = |v: &[usize]| v.iter().filter(|t| **t <= tick).count();
        (n(&self.walls), n(&self.turrets))
    }
}

struct Folder(PathBuf);
impl Drop for Folder {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

/// The recorded scene as a bundle of one surface.
fn world(from: &Path, protos: &Path, things: &[Vec<String>], units: &[Vec<String>]) -> Imported {
    let dir = Folder(std::env::temp_dir().join(format!("tp-raids-{}-{}", std::process::id(), from.file_name().unwrap().to_str().unwrap())));
    let _ = std::fs::remove_dir_all(&dir.0);
    let folder = dir.0.join("surfaces/1-nauvis");
    std::fs::create_dir_all(&folder).unwrap();
    let mut m: Value = serde_json::from_str(&std::fs::read_to_string(protos.join("manifest.json")).unwrap()).unwrap();
    let mut surface = m["surfaces"][0].clone();
    assert_eq!(surface["name"], "nauvis");
    // Where nothing generates, the importer lets everything run without power,
    // and these turrets are to have none.
    surface["by_type"] = json!({"solar-panel": 1});
    m["surfaces"] = json!([surface]);
    std::fs::write(dir.0.join("manifest.json"), m.to_string()).unwrap();
    for f in ["prototypes.json", "combat.json", "defines.json", "footprints.json", "locale.json", "space.json"] {
        std::fs::copy(protos.join(f), dir.0.join(f)).unwrap();
    }
    std::fs::copy(protos.join("surfaces/1-nauvis/surface.json"), folder.join("surface.json")).unwrap();
    // Neither research nor evolution: the arena's creatures and walls are plain.
    let force = |name: &str| json!({"name": name, "index": if name == "enemy" { 2 } else { 1 }}).to_string();
    std::fs::write(dir.0.join("forces.jsonl"), force("player") + "\n" + &force("enemy")).unwrap();
    for f in ["trains", "logistics", "circuits", "electric", "platforms", "players", "pods", "requests"] {
        std::fs::write(dir.0.join(format!("{f}.jsonl")), "").unwrap();
    }
    for f in ["fluids", "rail_segments", "rail_crossings", "resources"] {
        std::fs::write(folder.join(format!("{f}.jsonl")), "").unwrap();
    }
    let grass = (-11..11).flat_map(|cy| (-10..10).map(move |cx| json!({"cx": cx, "cy": cy, "palette": ["grass-1"], "tiles": vec![0; 1024]}).to_string()));
    std::fs::write(folder.join("tiles.jsonl"), grass.collect::<Vec<_>>().join("\n")).unwrap();

    let int = |s: &str| s.parse::<i64>().unwrap();
    let mut all = vec![];
    for (i, t) in things.iter().enumerate() {
        let (x, y) = (int(&t[1]), int(&t[2]));
        let (kind, w, h) = if t[0] == "stone-wall" { ("wall", 1, 74) } else { ("electric-turret", 2, 179) };
        all.push(json!({"id": 100_000 + i, "name": t[0], "type": kind, "x": x, "y": y, "force": "player", "dir": 0, "box": [x - h, y - h, x + h, y + h], "tiles": [w, w]}));
    }
    let mut groups: BTreeMap<i64, Vec<i64>> = BTreeMap::new();
    for u in units {
        let (id, x, y) = (int(&u[0]), int(&u[3]), int(&u[4]));
        all.push(json!({"id": id, "name": u[2], "type": "unit", "x": x, "y": y, "force": "enemy", "orientation": 16384, "box": [x - 50, y - 50, x + 50, y + 50], "tiles": [1, 1]}));
        groups.entry(int(&u[1])).or_default().push(id);
    }
    let lines = |v: Vec<Value>| v.iter().map(Value::to_string).collect::<Vec<_>>().join("\n");
    std::fs::write(folder.join("entities.jsonl"), lines(all)).unwrap();
    let groups = groups.into_iter().map(|(lane, members)| {
        let y = (-320 + 64 * lane) * 256;
        json!({"id": 900_000 + lane, "force": "enemy", "state": "moving", "moving_state": "moving", "x": -150 * 256, "y": y, "members": members,
            "command": {"type": "attack_area", "destination": {"x": 20 * 256, "y": y}, "radius": 16, "distraction": "by_enemy"}})
    });
    std::fs::write(folder.join("unit_groups.jsonl"), lines(groups.collect())).unwrap();
    build(&Bundle::open(&dir.0).unwrap()).unwrap()
}

fn play(name: &str) -> Option<Scene> {
    let (Some(from), Some(protos)) = (find(name), find("huel-v3")) else {
        eprintln!("skipped: no recording {name}");
        return None;
    };
    let (things, units) = (rows(from.join("things.txt")), rows(from.join("units.txt")));
    let n = units.len();
    let lane: Vec<usize> = units.iter().map(|u| u[1].parse().unwrap()).collect();
    let mut real: Moves = vec![];
    for r in rows(from.join("moves.txt")) {
        let v: Vec<i32> = r.iter().map(|v| v.parse().unwrap()).collect();
        real.resize((v[0] + 1) as usize, vec![None; n]);
        real[v[0] as usize][v[1] as usize - 1] = Some((v[2], v[3]));
    }
    let of = |y: i32| ((y / 256 + 352) / 64) as usize;
    let mut real_hits = vec![Toll::default(); LANES + 1];
    for h in rows(from.join("hits.txt")) {
        let toll = &mut real_hits[of(h[4].parse().unwrap())];
        toll.first.get_or_insert(h[0].parse().unwrap());
        if h[6].parse::<f64>().unwrap() <= 0.0 {
            (if h[2] == "stone-wall" { &mut toll.walls } else { &mut toll.turrets }).push(h[0].parse().unwrap());
        }
    }

    let mut i = world(&from, &protos, &things, &units);
    let all: Vec<BodyId> = i.world.combat().creatures().map(|c| c.body).collect();
    let at: BTreeMap<(i32, i32), BodyId> = all.iter().map(|&b| (i.world.combat().creature(b).unwrap().pos, b)).map(|(p, b)| ((p.x, p.y), b)).collect();
    let bodies: Vec<BodyId> = units.iter().map(|u| at[&(u[3].parse().unwrap(), u[4].parse().unwrap())]).collect();
    let mut standing: Vec<(EntityId, usize, bool)> = things.iter().enumerate().map(|(k, t)| (i.entity(100_000 + k as u64).unwrap(), of(t[2].parse().unwrap()), t[0] == "stone-wall")).collect();
    let mut our_hits = vec![Toll::default(); LANES + 1];
    let mut ours: Moves = vec![];
    for t in 0..real.len() {
        let c = i.world.combat();
        ours.push(bodies.iter().map(|&b| c.creature(b).map(|v| (v.pos.x, v.pos.y))).collect());
        for (k, b) in bodies.iter().enumerate() {
            if our_hits[lane[k]].first.is_none() && c.creature(*b).is_some_and(|v| v.state == State::Strike) {
                our_hits[lane[k]].first = Some(t);
            }
        }
        i.world.tick();
        if t % 10 == 9 {
            standing.retain(|&(id, l, wall)| {
                let up = i.world.health(id).is_some();
                if !up {
                    (if wall { &mut our_hits[l].walls } else { &mut our_hits[l].turrets }).push(t);
                }
                up
            });
        }
    }
    let turrets = things.iter().find(|t| t[0] != "stone-wall").unwrap()[1].parse().unwrap();
    let kind = units.iter().map(|u| u[2].clone()).collect();
    Some(Scene { lane, kind, turrets, real, ours, real_hits, our_hits })
}

/// Values in order; the one at a share of the way.
fn at(v: &[f64], share: f64) -> f64 {
    v[((v.len() as f64 * share) as usize).min(v.len() - 1)]
}
fn sorted(mut v: Vec<f64>) -> Vec<f64> {
    v.sort_by(f64::total_cmp);
    v
}

impl Scene {
    fn of(&self, lanes: std::ops::Range<usize>) -> impl Iterator<Item = usize> + '_ {
        (0..self.lane.len()).filter(move |&k| lanes.contains(&self.lane[k]))
    }
    /// When and where it first stood still for ten ticks, near the wall.
    fn stop(&self, m: &Moves, k: usize) -> Option<(usize, i32, i32)> {
        let mut run = 0;
        for t in 1..m.len() {
            let (Some(a), Some(b)) = (m[t - 1][k], m[t][k]) else { return None };
            run = if b.0 > -20 * 256 && (a.0 - b.0).abs() + (a.1 - b.1).abs() <= 1 { run + 1 } else { 0 };
            if run == 10 {
                return Some((t - 9, b.0, b.1));
            }
        }
        None
    }
    /// Tiles to the nearest neighbour, in order, and how long and wide a lane's group is.
    fn spread(&self, m: &Moves, t: usize, lane: usize) -> (Vec<f64>, f64, f64) {
        let p: Vec<(i32, i32)> = self.of(lane..lane + 1).filter_map(|k| m[t][k]).collect();
        let far = |a: (i32, i32), b: (i32, i32)| ((a.0 - b.0) as f64).hypot((a.1 - b.1) as f64) / TILE;
        let near = |i: usize| (0..p.len()).filter(|j| *j != i).map(|j| far(p[i], p[j])).fold(f64::MAX, f64::min);
        let side = |f: fn(&(i32, i32)) -> i32| (p.iter().map(f).max().unwrap() - p.iter().map(f).min().unwrap()) as f64 / TILE;
        (sorted((0..p.len()).map(near).collect()), side(|p| p.0), side(|p| p.1))
    }
    /// The tick at which the middle of a lane's group passes `x`.
    fn passes(&self, m: &Moves, lane: usize, x: i32) -> usize {
        let mean = |t: usize| {
            let p: Vec<i32> = self.of(lane..lane + 1).filter_map(|k| m[t][k]).map(|p| p.0).collect();
            p.iter().sum::<i32>() / p.len().max(1) as i32
        };
        (0..m.len()).find(|t| mean(*t) > x * 256).unwrap_or(m.len())
    }
}

fn far() -> Option<&'static Scene> {
    static S: OnceLock<Option<Scene>> = OnceLock::new();
    S.get_or_init(|| play("trace-raids")).as_ref()
}
/// The same with the turrets 7 tiles behind the wall instead of 19.
fn near() -> Option<&'static Scene> {
    static S: OnceLock<Option<Scene>> = OnceLock::new();
    S.get_or_init(|| play("trace-raids-near")).as_ref()
}
fn close(what: &str, game: f64, ours: f64, most: f64) {
    println!("{what}: {game:.2} in the game, {ours:.2} here");
    assert!((game - ours).abs() <= most, "{what}: {game:.2} in the game, {ours:.2} here");
}

/// With nothing else in reach they stand where their box meets the wall's,
/// spitters too; and spitters stop as soon as a turret is in range.
#[test]
fn where_they_stop_to_strike() {
    for (s, spitters) in [(far(), 0.03), (near(), 0.3)] {
        let Some(s) = s else { continue };
        for lane in 0..MIXED {
            let middle = |m: &Moves| at(&sorted(s.of(lane..lane + 1).filter_map(|k| s.stop(m, k)).map(|p| p.1 as f64 / TILE).collect()), 0.5);
            let kind = &s.kind[s.of(lane..lane + 1).next().unwrap()];
            // On their way to a turret some of the game's jostle a little before they are at the wall.
            let most = if kind.ends_with("spitter") { spitters } else if s.turrets == 20 * 256 { 0.03 } else { 0.12 };
            close(&format!("{kind}, turrets at {}, stops at", s.turrets / 256), middle(&s.real), middle(&s.ours), most);
        }
    }
}

#[test]
fn how_a_raid_marches() {
    for s in [far(), near()].into_iter().flatten() {
        for lane in 0..LANES {
            let time = |m: &Moves| (s.passes(m, lane, -40) - s.passes(m, lane, -70)) as f64;
            close(&format!("lane {lane}: ticks for 30 tiles"), time(&s.real), time(&s.ours), 6.0);
        }
        for lane in MIXED..LANES {
            let of = |m: &Moves| s.spread(m, s.passes(m, lane, -70), lane);
            let (game, ours) = (of(&s.real), of(&s.ours));
            for (share, most) in [(0.1, 0.25), (0.5, 0.25), (0.9, 0.35)] {
                close(&format!("lane {lane}: nearest neighbour at {share}"), at(&game.0, share), at(&ours.0, share), most);
            }
            close(&format!("lane {lane}: length"), game.1, ours.1, 2.5);
            close(&format!("lane {lane}: width"), game.2, ours.2, 1.5);
        }
    }
}

/// Once the first are at the wall the rest come up.
#[test]
fn nobody_stays_behind() {
    for s in [far(), near()].into_iter().flatten() {
        for lane in MIXED..LANES {
            // Even those that spit from 16 tiles away are not further from the wall than this.
            let behind = |m: &Moves, t: &Toll| s.of(lane..lane + 1).filter(|k| m[t.first.unwrap() + 400][*k].is_some_and(|p| p.0 < -10 * 256)).count() as f64;
            close(&format!("lane {lane}: far from the wall 400 ticks after the first blow"), behind(&s.real, &s.real_hits[lane]), behind(&s.ours, &s.our_hits[lane]), 1.0);
        }
    }
}

/// Where turrets are near they go for them through the first gap. Where they are
/// far, each goes on along the wall for a while: a wall holds a raid up for longer
/// than its first piece does. Counted from when half of them stand, as one of
/// the recorded raids came to the wall in dribs and drabs.
#[test]
fn how_much_of_a_wall_falls() {
    let half = |s: &Scene, m: &Moves, lane: usize| at(&sorted(s.of(lane..lane + 1).filter_map(|k| s.stop(m, k)).map(|p| p.0 as f64).collect()), 0.5) as usize;
    let of = |s: &Scene, lane: usize, ticks: usize| {
        let n = |m: &Moves, t: &Toll| t.by(half(s, m, lane) + ticks);
        (n(&s.real, &s.real_hits[lane]), n(&s.ours, &s.our_hits[lane]))
    };
    if let Some(s) = far() {
        // Big and behemoth biters, and behemoth spitters: the others take longer than the recording.
        for lane in [2, 3, 7] {
            for ticks in [300, 600, 900] {
                let (game, ours) = of(s, lane, ticks);
                close(&format!("lane {lane}, turrets far: walls down after {ticks}"), game.0 as f64, ours.0 as f64, 4.0);
            }
            let (game, ours) = of(s, lane, 1 << 20);
            close(&format!("lane {lane}, turrets far: walls down in the end"), game.0 as f64, ours.0 as f64, 2.0);
        }
        let (mut game, mut ours) = (0.0, 0.0);
        for lane in MIXED..LANES {
            let (g, o) = of(s, lane, 600);
            (game, ours) = (game + g.0 as f64, ours + o.0 as f64);
        }
        close("raids, turrets far: walls down after 600", game, ours, 20.0);
    }
    if let Some(s) = near() {
        for lane in MIXED..LANES {
            let (game, ours) = of(s, lane, 600);
            close(&format!("lane {lane}, turrets near: walls down after 600"), game.0 as f64, ours.0 as f64, 4.0);
            close(&format!("lane {lane}, turrets near: turrets down after 600"), game.1 as f64, ours.1 as f64, 2.0);
        }
    }
}

/// `TP_NOTES=1 cargo test --test raids look -- --nocapture` prints both side by side.
#[test]
fn look() {
    if std::env::var("TP_NOTES").is_err() {
        return;
    }
    for (name, s) in [("far", far()), ("near", near())] {
        let Some(s) = s else { continue };
        for lane in 0..LANES {
            println!("{name}, lane {lane}, {}", if lane < MIXED { &s.kind[s.of(lane..lane + 1).next().unwrap()] } else { "all kinds" });
            for (who, m, toll) in [("game", &s.real, &s.real_hits[lane]), ("ours", &s.ours, &s.our_hits[lane])] {
                let t = s.passes(m, lane, -70);
                let (near, long, wide) = s.spread(m, t, lane);
                let stops: Vec<_> = s.of(lane..lane + 1).filter_map(|k| s.stop(m, k)).collect();
                let x = sorted(stops.iter().map(|p| p.1 as f64 / TILE).collect());
                let when = sorted(stops.iter().map(|p| p.0 as f64).collect());
                let left = m.last().unwrap().iter().zip(&s.lane).filter(|(p, l)| **l == lane && p.is_some()).count();
                println!(
                    "  {who}: at -70 after {t}, {} more to -40; near {:.2} {:.2} {:.2}, {long:.1} long, {wide:.1} wide; {} stop at {:.2} {:.2} {:.2}, tick {} {} {}; fallen after 300 {:?}, 600 {:?}, 1200 {:?}, 2400 {:?}; first turret {:?}; {left} left",
                    s.passes(m, lane, -40) - t, at(&near, 0.1), at(&near, 0.5), at(&near, 0.9),
                    x.len(), at(&x, 0.1), at(&x, 0.5), at(&x, 0.9), at(&when, 0.0), at(&when, 0.5), at(&when, 1.0),
                    toll.after(300), toll.after(600), toll.after(1200), toll.after(2400), toll.turrets.first().map(|t| t - toll.first.unwrap()),
                );
                let half = at(&when, 0.5) as usize;
                println!("  {who}: from when half of them stand, fallen after 100 {:?}, 200 {:?}, 300 {:?}, 400 {:?}, 600 {:?}, 900 {:?}; at the end {:?}", toll.by(half + 100), toll.by(half + 200), toll.by(half + 300), toll.by(half + 400), toll.by(half + 600), toll.by(half + 900), toll.by(usize::MAX));
            }
        }
        println!("turrets at {}", s.turrets / 256);
    }
}
