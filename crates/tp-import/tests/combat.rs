//! The mini bundle with numbers for a fight: format 3 to a world with creatures,
//! defences, dirty air and damage. All names and numbers are invented.

use std::path::{Path, PathBuf};
use tp_base::*;
use tp_import::load::{build, Imported};
use tp_import::{verify, Bundle};
use tp_sim::action::role;
use tp_sim::combat_protos::{class, Supply, HP, POLLUTION};
use tp_sim::proto::EntityData;

const COMBAT: &str = r#"{
 "entities": {
  "beetle": {"type":"unit","in_use":true,"spawned":true,"max_health":40,"healing_per_tick":0.5,
   "resistances":{"blunt":{"decrease":2,"percent":0.25}},"loot":[{"type":"item","name":"zinc-peg","amount":2}],
   "collision_box":[-103,-103,103,103],"military_target":true,"blocks_creatures":true,
   "attack_parameters":{"type":"projectile","range":1,"cooldown":30,"cooldown_deviation":0.5,"ammo_category":"shot",
    "range_mode":"bounding-box-to-bounding-box","ammo_type":{"action":{"type":"direct","action_delivery":{"type":"instant",
     "target_effects":{"type":"damage","damage":{"amount":6,"type":"blunt"}}}}}},
   "movement_speed":0.25,"vision_distance":30,"min_pursue_time":600,"max_pursue_distance":50,
   "absorptions_to_join_attack":{"pollution":4}},
  "hedge": {"type":"wall","in_use":true,"max_health":350,"collision_box":[-103,-103,103,103],"blocks_creatures":true},
  "wicket": {"type":"gate","in_use":true,"max_health":350,"collision_box":[-103,-103,103,103],"blocks_creatures":true},
  "bramble": {"type":"tree","in_use":true,"max_health":50,"collision_box":[-103,-103,103,103],"emissions_per_second":{"pollution":-0.0625}},
  "thrower": {"type":"ammo-turret","in_use":true,"max_health":50,"collision_box":[-231,-231,231,231],"military_target":true,
   "blocks_creatures":true,"attack_parameters":{"type":"projectile","ammo_category":"shot","cooldown":6,"range":18,"min_range":2,
   "health_penalty":10,"turn_range":0.25},"rotation_speed":0.25,"preparing_speed":0.1,"automated_ammo_count":10,"inventory_size":1}
 },
 "items": {"tin-shot": {"type":"ammo","ammo_category":"shot","magazine_size":10,"ammo_type":{"action":[
   {"type":"direct","action_delivery":[{"type":"projectile","projectile":"pellet","starting_speed":0.5}]}]}}},
 "effects": {
  "pellet": {"type":"projectile","action":{"type":"area","radius":2,"action_delivery":{"type":"instant","target_effects":[
    {"type":"damage","damage":{"amount":5,"type":"blunt"}},{"type":"create-sticker","sticker":"ember"},
    {"type":"create-fire","entity_name":"blaze"}]}}},
  "ember": {"type":"sticker","duration_in_ticks":100,"damage_interval":10,"damage_per_tick":{"amount":3,"type":"hot"}},
  "blaze": {"type":"fire","initial_lifetime":60,"damage_per_tick":{"amount":0.5,"type":"hot"}}
 }
}"#;
const RULES: &str = r#""map_settings":{"pollution":{"enabled":true,"diffusion_ratio":0.02,"min_to_diffuse":15,"ageing":1},
 "enemy_evolution":{"enabled":true,"time_factor":0.000004,"destroy_factor":0.002,"pollution_factor":0.0000009}},"#;

fn copy(from: &Path, to: &Path) {
    std::fs::create_dir_all(to).unwrap();
    for e in std::fs::read_dir(from).unwrap() {
        let e = e.unwrap();
        match e.file_type().unwrap().is_dir() {
            true => copy(&e.path(), &to.join(e.file_name())),
            false => drop(std::fs::copy(e.path(), to.join(e.file_name())).unwrap()),
        }
    }
}
struct Site(PathBuf);
impl Site {
    fn new(name: &str) -> Site {
        let root = std::env::temp_dir().join(format!("tp-import-combat-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&root);
        copy(&Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/data/mini"), &root);
        let s = Site(root);
        std::fs::write(s.0.join("combat.json"), COMBAT).unwrap();
        std::fs::write(s.0.join("space.json"), "{}").unwrap();
        std::fs::write(s.0.join("pods.jsonl"), "").unwrap();
        std::fs::write(s.0.join("requests.jsonl"), "").unwrap();
        for d in ["1-meadow", "3-barge"] {
            std::fs::write(s.0.join("surfaces").join(d).join("unit_groups.jsonl"), "").unwrap();
        }
        s.edit("manifest.json", r#""mode""#, &format!("{RULES} \"mode\""));
        let text = std::fs::read_to_string(s.0.join("manifest.json")).unwrap();
        std::fs::write(s.0.join("manifest.json"), text.replacen(r#""format": 2"#, r#""format": 3"#, 1).replacen(r#""format":2"#, r#""format":3"#, 1)).unwrap();
        s.edit("prototypes.json", r#""ammo-category""#, r#""damage-type":{"blunt":{"name":"blunt"},"hot":{"name":"hot"}},"ammo-category""#);
        // The creatures' own force has this name in every game.
        s.edit("forces.jsonl", r#""name":"wilds","index":2"#, r#""name":"enemy","index":2,"surfaces":{"1":{"evolution":0.5,"spawn":{"x":0,"y":0}}}"#);
        s.edit("forces.jsonl", r#""relations":{"wilds""#, r#""create_ghost_on_entity_death":true,"relations":{"enemy""#);
        s.edit("surfaces/1-meadow/entities.jsonl", r#""force":"wilds""#, r#""force":"enemy""#);
        s
    }
    fn edit(&self, file: &str, from: &str, to: &str) {
        let text = std::fs::read_to_string(self.0.join(file)).unwrap();
        assert!(text.contains(from), "{file}: {from}");
        std::fs::write(self.0.join(file), text.replace(from, to)).unwrap();
    }
    fn world(&self) -> (Bundle, Imported) {
        let b = Bundle::open(&self.0).unwrap_or_else(|e| panic!("{e}"));
        let i = build(&b).unwrap_or_else(|e| panic!("{e}"));
        (b, i)
    }
}
impl Drop for Site {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

#[test]
fn attacks_are_read_down_to_their_effects() {
    let (b, _) = Site::new("attacks").world();
    let p = &b.names.protos;
    let c = &p.combat;
    let data = |n: &str| p.entities[p.entity(n).unwrap().idx()].data.clone();
    let EntityData::Turret { spec, slots, ammo, stock, .. } = data("thrower") else { panic!() };
    assert_eq!((slots, ammo, stock), (1, 1, 10));
    let t = &c.turrets[spec as usize];
    assert_eq!((t.supply, t.attack.range, t.attack.min_range, t.attack.arc), (Supply::Rounds as u8, 18 * 256, 512, 1 << 14));
    assert_eq!((t.prepare, t.turn, t.attack.health_penalty), (10, 1 << 14, 2560));
    let shot = &c.shots[c.ammo[c.ammo_of[&p.item("tin-shot").unwrap()].idx()].shot.idx()];
    // Half a tile per tick.
    assert_eq!((shot.speed, shot.hits.len(), shot.hits[0].amount, shot.hits[0].radius), (128 * 256, 1, 5 * HP, 512));
    let (stuck, ground) = (c.patches[shot.sticker.idx()], c.patches[shot.patch.idx()]);
    assert_eq!((stuck.hit.amount, stuck.interval, stuck.pulses), (3 * HP, 10, 10));
    assert_eq!((ground.hit.amount, ground.interval, ground.pulses), (5 * HP, 10, 6));

    let EntityData::Creature { spec } = data("beetle") else { panic!() };
    let beetle = &c.creatures[spec as usize];
    let body = &c.bodies[beetle.body.idx()];
    assert_eq!((beetle.speed, beetle.cost, body.health, body.heal, body.class), (64 * 256, 4 * POLLUTION, 40 * HP, HP / 2, class::CREATURE));
    assert_eq!((body.resists[0].flat, body.resists[0].pass), (2 * HP, 49152));
    assert_eq!(c.remains[body.leaves as usize].loot, [(p.item("zinc-peg").unwrap(), 2)]);
    assert_eq!((c.settings.diffusion, c.settings.min_to_diffuse), (5243, 15 * POLLUTION));
    assert_eq!(c.tree_absorbs[&p.entity("bramble").unwrap()], POLLUTION / 960);
}

#[test]
fn the_state_of_a_front_arrives() {
    let s = Site::new("state");
    let (b, i) = s.world();
    let w = &i.world;
    assert_eq!((i.summary.ignored, i.summary.refused.len()), (0, 0), "{}", i.summary);
    let id = |unit| i.entity(unit).unwrap();
    // Five magazines, one with nine of its ten rounds, which is in use.
    let gun = w.turret_view(id(41)).unwrap();
    assert_eq!((gun.rounds, w.slots(id(41), role::AMMO).unwrap()[0].count), (9, 4));
    assert_eq!(w.health(id(41)), Some((12 * HP + HP / 2, 50 * HP)));
    assert!(w.gate_is_open(id(43)) && w.health(id(42)).is_some());
    // The beetle is a record, not an entity.
    assert_eq!((i.entity(45), w.combat().counts().creatures), (None, 1));
    assert!(w.is_hive(ForceId(1)) && (w.evolution(ForceId(1)) - 0.5).abs() < 1e-9);
    assert_eq!(w.force(ForceId(0)).unwrap().bonuses.ammo_damage, [(0, 2000)]);
    let trees: Vec<u8> = w.entities().iter().filter_map(|e| w.tree_stage(e.0)).collect();
    assert_eq!(trees, [2, 0]);
    let v = verify::verify(&b, &i).unwrap();
    for subject in ["census of combat, by prototype", "rounds in turrets", "every creature in its place", "health of damaged entities", "evolution", "pollution of the world"] {
        assert_eq!((v.different.count(subject), v.same.contains_key(subject)), (0, true), "{subject}\n{v}");
    }
}

/// A group is put back together, with where it was going.
#[test]
fn a_raid_goes_on() {
    let s = Site::new("raid");
    let group = r#"{"id":9,"force":"enemy","state":"moving","moving_state":"moving","x":6528,"y":5248,"members":[45],"command":{"type":"attack_area","destination":{"x":7680,"y":3072},"radius":10,"distraction":"by_enemy"}}"#;
    std::fs::write(s.0.join("surfaces/1-meadow/unit_groups.jsonl"), format!("{group}\n")).unwrap();
    let (b, i) = s.world();
    assert_eq!(verify::verify(&b, &i).unwrap().different.count("creature groups"), 0);
    let gun = i.entity(41).unwrap();
    let mut w = i.world;
    assert_eq!(w.combat().counts().groups, 1);
    // It reaches the turret, which has 12.5 points left and loses.
    assert!(w.turret_view(gun).is_some());
    (0..600).for_each(|_| w.tick());
    assert!(w.turret_view(gun).is_none(), "{:?}", w.combat().counts());
}

/// Without the numbers nothing of this is made up.
#[test]
fn an_older_bundle_has_no_fighting() {
    let b = Bundle::open(Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/data/mini")).unwrap();
    let i = build(&b).unwrap();
    assert!(b.names.protos.combat.bodies.is_empty());
    assert_eq!((i.world.combat().counts().bodies, i.summary.inert["unit"]), (0, 1));
}

/// What a bundle says was seen is seen, by whom it says. One that says nothing
/// counts all its land as seen by the first player's side.
#[test]
fn a_side_has_seen_what_the_bundle_says() {
    let (crew, enemy, meadow, barge) = (ForceId(0), ForceId(1), SurfaceId(0), SurfaceId(1));
    let site = Site::new("seen");
    let counts = |site: &Site| {
        let i = build(&Bundle::open(&site.0).unwrap()).unwrap();
        let s = i.world.seen();
        ([s.count(crew, meadow), s.count(crew, barge), s.count(enemy, meadow)], s.has(crew, meadow, -1, 0), s.has(enemy, meadow, 0, 0))
    };
    assert_eq!(counts(&site), ([2, 4, 0], true, false));
    let told = "{\"surface\":1,\"force\":\"crew\",\"chunks\":[[-1,0]]}\n{\"surface\":1,\"force\":\"enemy\",\"chunks\":[[-1,0],[0,0]]}\n{\"surface\":9,\"force\":\"crew\",\"chunks\":[[0,0]]}\n";
    std::fs::write(site.0.join("charted.jsonl"), told).unwrap();
    assert_eq!(counts(&site), ([1, 0, 2], true, true));
}
