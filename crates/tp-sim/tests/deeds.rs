//! Technologies that are given for something done, making things by hand, and a world
//! that begins with nothing known.

use tp_base::*;
use tp_sim::action::{Action, ActionKind, Event, Reject};
use tp_sim::proto::*;
use tp_sim::surface::Day;
use tp_sim::testing as t;
use tp_sim::{World, WorldBuilder};

const F: ForceId = ForceId(1);
const PLAIN: QualityId = QualityId(1);

/// The usual ones, and four that no lab works on. `press-ratchet` can be made by hand.
fn protos() -> std::sync::Arc<Prototypes> {
    let mut p = t::protos();
    let ratchet = p.item("ratchet").unwrap();
    let mut recipes: Vec<_> = p.recipes.iter().map(|(n, r)| (n.to_string(), r.clone())).collect();
    recipes.iter_mut().for_each(|(n, r)| {
        r.by_hand = n == "press-ratchet" || n == "string-beads";
        r.enabled = n != "string-beads";
    });
    let beads = RecipeId(recipes.iter().position(|r| r.0 == "string-beads").unwrap() as u16);
    let mut techs: Vec<_> = p.techs.iter().map(|(n, r)| (n.to_string(), r.clone())).collect();
    let needs = |n: &str| vec![TechId(techs.iter().position(|t| t.0 == n).unwrap() as u16)];
    let study = needs("keen-study");
    let mut deed = |name: &str, trigger: Trigger, units: u64, needs: Vec<TechId>, effects: Vec<TechEffect>| {
        techs.push((name.into(), TechProto { trigger, units: vec![units], first_level: 1, max_level: 1, needs, effects, ..Default::default() }))
    };
    let bench = p.entity("bench-slow").unwrap();
    deed("v-first-ratchets", Trigger::Make { item: ratchet, count: 5 }, 5, vec![], vec![TechEffect::UnlockRecipe { recipe: beads }]);
    deed("w-first-bench", Trigger::Build { entity: bench }, 1, vec![], vec![]);
    deed("x-bench-gone", Trigger::Mine { ores: vec![], things: vec![bench] }, 1, vec![], vec![]);
    deed("y-studied", Trigger::Make { item: ratchet, count: 1 }, 1, study, vec![]);
    p.recipes = Table::new(recipes).unwrap();
    p.techs = Table::new(techs).unwrap();
    p.index();
    std::sync::Arc::new(p)
}

fn world() -> World {
    let mut b = WorldBuilder::new(protos(), 1);
    b.surface("", Pos::new(0, 0), Day::default());
    b.default_force(F);
    b.finish()
}

struct Play {
    w: World,
    seq: u32,
    done: Vec<u16>,
}
impl Play {
    fn new(w: World) -> Play {
        Play { w, seq: 0, done: vec![] }
    }
    /// One tick with it, and why it was refused.
    fn act(&mut self, kind: ActionKind) -> Option<u8> {
        self.seq += 1;
        self.w.push_action(Action { tick: self.w.now(), player: PlayerId(3), seq: self.seq, kind }).unwrap();
        self.tick(1)
    }
    fn tick(&mut self, n: u32) -> Option<u8> {
        let mut ev = vec![];
        for _ in 0..n {
            self.w.tick();
            self.w.drain_events(&mut ev);
        }
        self.done.extend(ev.iter().filter_map(|e| if let Event::ResearchFinished { tech, .. } = e { Some(*tech) } else { None }));
        ev.into_iter().find_map(|e| if let Event::ActionRejected { reason, .. } = e { Some(reason) } else { None })
    }
    fn hand(&self, recipe: &str, times: u32) -> ActionKind {
        ActionKind::Handmade { surface: SurfaceId::NONE, recipe: self.w.protos().recipe(recipe).unwrap(), quality: PLAIN, times }
    }
    fn tech(&self, name: &str) -> u16 {
        self.w.protos().tech(name).unwrap().0
    }
}

#[test]
fn what_is_made_by_hand_counts_and_opens_what_waits_for_it() {
    let mut p = Play::new(world());
    let (ratchet, blank) = (p.w.protos().item("ratchet").unwrap(), p.w.protos().item("plate-blank").unwrap());
    let beads = p.hand("string-beads", 1);
    assert_eq!(p.act(beads.clone()), Some(Reject::Locked as u8));
    assert_eq!(p.act(p.hand("sift-ash", 1)), Some(Reject::BadRecipe as u8), "not by hand");
    assert_eq!(p.act(p.hand("press-ratchet", 4)), None);
    p.tick(120);
    assert_eq!((p.w.stats().made(ratchet), p.w.stats().used(blank), p.done.len()), (4, 8, 0), "four are not enough");
    let first = TechId(p.tech("v-first-ratchets"));
    let force = p.w.force(F).unwrap();
    assert_eq!(force.done[first.idx()], 4 * tp_sim::force::UNIT, "and one sees how far it is");
    // It goes on just the same from a save.
    let mut p = Play::new(World::load(&p.w.save()).unwrap());
    assert_eq!(p.act(p.hand("press-ratchet", 1)), None);
    p.tick(60);
    assert_eq!(p.done, [first.0]);
    assert_eq!(p.act(beads), None);
    p.tick(600);
    assert_eq!(p.done, [first.0], "one that needs another waits for that");
}

#[test]
fn building_and_mining_are_deeds() {
    let mut p = Play::new(world());
    let proto = p.w.protos().entity("bench-slow").unwrap();
    let s = SurfaceId(0);
    assert_eq!(p.act(ActionKind::Build { surface: s, proto, pos: Pos::new(384, 384), dir: Dir::N, quality: PLAIN, force: F }), None);
    assert_eq!(p.done, [p.tech("w-first-bench")]);
    let entity = p.w.entity_at(s, 0, 0).unwrap();
    assert_eq!(p.act(ActionKind::Mine { entity }), None);
    assert_eq!(p.done, [p.tech("w-first-bench"), p.tech("x-bench-gone")]);
}

#[test]
fn labs_have_nothing_to_do_with_deeds() {
    let mut p = Play::new(world());
    let tech = TechId(p.tech("v-first-ratchets"));
    assert_eq!(p.act(ActionKind::SetResearch { force: F, tech, queue: false }), Some(Reject::NotSupported as u8));
    // In a queue it is passed over.
    let claws = p.w.protos().tech("broad-claws").unwrap();
    assert_eq!(p.act(ActionKind::SetResearch { force: F, tech: claws, queue: false }), None);
    assert_eq!(p.act(ActionKind::SetResearch { force: F, tech, queue: true }), None);
    assert_eq!(p.act(ActionKind::DropResearch { force: F, tech: claws }), None);
    assert!(p.w.force(F).unwrap().current.is_none());
}

#[test]
fn a_fresh_world_has_all_open_and_no_bonus_or_knows_nothing() {
    let mut b = WorldBuilder::new(protos(), 1);
    b.surface("", Pos::new(0, 0), Day::default());
    b.default_force(F);
    b.force(F).levels.fill(1);
    b.force(F).bonuses.mining_productivity = 34_000;
    b.force(F).name = "us".into();
    b.force(ForceId(F.0 + 1)).name = "beasts".into();
    let w = b.finish();
    let (all, none) = (w.fresh(true), w.fresh(false));
    let p = all.protos().clone();
    for (t, name) in (0..p.techs.len()).map(|t| (t, p.techs.name(t))) {
        // Those that only make things faster or richer stay to be researched.
        assert_eq!(p.techs[t].opens(), p.techs[t].effects.iter().any(|e| matches!(e, TechEffect::UnlockRecipe { .. })), "{name}");
        assert_eq!([&all, &none].map(|w| w.force(F).unwrap().levels[t]), [p.techs[t].opens() as u32, 0], "{name}");
        assert_eq!(all.force(ForceId(F.0 + 1)).unwrap().levels[t], 0, "beasts know nothing of it");
    }
    assert!((0..p.recipes.len()).all(|r| all.recipe_open(F, RecipeId(r as u16))));
    assert!((0..p.recipes.len()).any(|r| !none.recipe_open(F, RecipeId(r as u16))));
    for w in [&all, &none] {
        let f = w.force(F).unwrap();
        assert_eq!((f.name.as_str(), &f.bonuses), ("us", &Default::default()));
    }
    // And it can begin: with no surface at all something can be made by hand.
    let mut p = Play::new(none);
    assert_eq!(p.act(p.hand("press-ratchet", 5)), None);
    p.tick(60);
    assert_eq!(p.done, [p.tech("v-first-ratchets")]);
}
