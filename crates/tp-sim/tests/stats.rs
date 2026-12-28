//! What the statistics say, against sums made beside them tick by tick.

#[allow(dead_code)]
#[path = "common/json.rs"]
mod json;

use tp_base::*;
use tp_sim::action::{role, ActionKind};
use tp_sim::proto::*;
use tp_sim::stats::ask::{of, Answer, Grade, Kind, Question, ALL, STORE, TAKER};
use tp_sim::stats::{Cause, Want, POINTS, STEPS};
use tp_sim::testing::{self as t, Driver, PLAYER};
use tp_sim::*;

const S: SurfaceId = SurfaceId(0);

fn question(kind: Kind, span: usize) -> Question {
    Question { kind, surface: None, force: None, net: None, span, keys: vec![], quality: Grade::Sum, points: true }
}
fn line(a: &Answer, key: u32, side: usize) -> u64 {
    a.lines.iter().find(|l| l.key == key).map_or(0, |l| l.side[side].sum)
}

/// A few benches on a network of a panel, a generator and a battery, with too little
/// for all of them at times, and a kiln that burns.
fn works() -> Driver {
    let mut p = tp_sim::testing_combat::add(t::protos());
    for (name, joules) in [("bench-mid", 4000), ("bench-quick", 6000)] {
        let usage = joules * 1_000_000;
        p.entities.edit(name, |e| {
            if let EntityData::Crafter { c } = &mut e.data {
                (c.usage, c.source.drain) = (usage, usage / 30);
            }
        });
        let id = p.entity(name).unwrap();
        p.combat.emission.insert(id, tp_sim::testing_combat::FUMES);
    }
    let mut d = Driver::powered(p);
    d.build("mast", 4, 4);
    d.build("dynamo", 5, 5);
    d.build("sunplate", 1, 5);
    d.build("cell", 5, 1);
    d.build("bench-mid", 0, 0);
    d.build("bench-quick", 7, 2);
    d.build("kiln", 20, 20);
    d.run(1);
    for (x, y, recipe) in [(0, 0, "press-ratchet"), (7, 2, "string-beads")] {
        d.recipe(d.at(x, y), recipe);
        for item in ["plate-blank", "ratchet"] {
            d.put(d.at(x, y), role::INPUT, item, 50);
        }
    }
    d.put(d.at(20, 20), role::FUEL, "peat-brick", 50);
    d.put(d.at(20, 20), role::INPUT, "murk-lump", 50);
    d.run(1);
    d
}

/// Fills up, empties and changes the generator now and then.
fn stir(d: &mut Driver, rng: &mut Rng) {
    if rng.below(40) == 0 {
        let e = if rng.below(2) == 0 { d.at(0, 0) } else { d.at(7, 2) };
        d.put(e, role::INPUT, "plate-blank", 1 + rng.below(20));
        d.put(e, role::INPUT, "ratchet", 1 + rng.below(9));
        d.take(e, role::OUTPUT, 100);
        d.put(d.at(20, 20), role::INPUT, "murk-lump", 3);
        d.take(d.at(20, 20), role::OUTPUT, 100);
        let power = d.at(5, 5);
        t::set_generator_output(&mut d.world, power, rng.below(3000) as u64 * 1_000_000);
    }
}

#[test]
fn every_span_holds_what_was_made_in_it() {
    let mut d = works();
    let mut rng = Rng::new(3);
    let n = d.world.protos().items.len();
    let totals = |d: &Driver| -> Vec<[u64; 2]> {
        (0..n as u16).map(|i| [d.world.stats().made(ItemId(i)), d.world.stats().used(ItemId(i))]).collect()
    };
    let mut log = vec![totals(&d); d.world.now() as usize + 1];
    // The first ticks happened before the log began.
    log[..].iter_mut().for_each(|l| l.iter_mut().for_each(|x| *x = [0, 0]));
    *log.last_mut().unwrap() = totals(&d);
    for _ in 0..9000 {
        stir(&mut d, &mut rng);
        if d.world.now() == 5000 {
            d = d.resume(World::load(&d.world.save()).unwrap());
        }
        d.run(1);
        log.push(totals(&d));
        if d.world.now() % 1234 != 0 {
            continue;
        }
        let now = d.world.now() as usize;
        for span in 0..=ALL {
            let a = d.world.ask(&question(Kind::Items, span));
            let ago = if span == ALL { now } else { (a.ticks as usize).min(now) };
            assert_eq!(a.ticks as usize, ago);
            assert!(span == ALL || ago == now || ago as u64 + STEPS[span] > POINTS as u64 * STEPS[span], "{span} covers {ago}");
            for i in 0..n {
                for side in 0..2 {
                    let was = if ago == now { 0 } else { log[now - ago][i][side] };
                    let sum = log[now][i][side] - was;
                    assert_eq!(line(&a, i as u32, side), sum, "item {i} side {side} span {span} at {now}");
                }
            }
            for l in &a.lines {
                for s in &l.side {
                    assert_eq!(s.points.iter().sum::<u64>(), s.sum);
                    assert!(s.points.len() <= POINTS);
                }
            }
        }
    }
    assert!(log.last().unwrap().iter().filter(|x| x[0] > 0 && x[1] > 0).count() >= 1);
    let peat = d.world.protos().item("peat-brick").unwrap();
    let ash = d.world.protos().items[peat.idx()].burnt_result;
    let burnt = d.world.stats().used(peat);
    assert!(burnt > 3 && burnt == d.world.stats().made(ash), "fuel is used, and what is left of it is made");
}

/// From the first tick on: the list, the course and the bare count say the same, and no
/// point stands for more or less time than it says.
#[test]
fn spans_are_right_shortly_after_the_start() {
    let mut d = works();
    let mut rng = Rng::new(5);
    let ratchet = d.world.protos().item("ratchet").unwrap();
    // The first of a ring's points once came after a few ticks and was taken for a whole one.
    let ends = |now: u64| (1..ALL).any(|r| (now + 2).saturating_sub(r as u64) % STEPS[r] < 4);
    let mut most = [0f64; 2];
    while d.world.now() < 40_000 {
        stir(&mut d, &mut rng);
        d.run(1);
        let now = d.world.now();
        if now > 300 && !ends(now) && now % 997 != 0 {
            continue;
        }
        let (made, used) = (d.world.stats().made(ratchet), d.world.stats().used(ratchet));
        for span in 0..=ALL {
            let a = d.world.ask(&question(Kind::Items, span));
            let whole = a.ticks == now;
            assert!(whole || span < ALL && now >= (POINTS as u64 - 1) * STEPS[span], "span {span} at {now} covers {}", a.ticks);
            for l in a.lines.iter().filter(|l| l.key == ratchet.0 as u32) {
                // A side on which nothing ever happened has no course.
                for (s, count) in l.side.iter().zip([made, used]).filter(|s| s.1 > 0) {
                    let n = s.points.len() as u64;
                    let ticks = if n == 1 { a.last } else { a.first + (n - 2) * a.step + a.last };
                    assert_eq!(ticks, a.ticks, "span {span} at {now}: {n} points");
                    assert_eq!(s.points.iter().sum::<u64>(), s.sum, "span {span} at {now}");
                    assert!(!whole || s.sum == count, "span {span} at {now}: {} of {count}", s.sum);
                    assert!(a.first >= a.step.min(now) && a.first < a.step + ALL as u64);
                }
            }
            // What stood somewhere is not added up with what stood there before.
            let p = d.world.ask(&question(Kind::Power, span));
            for n in p.nets.iter().filter(|n| !n.points.is_empty()) {
                let room = n.points[of::CAPACITY].iter().max().unwrap();
                assert!(*room <= n.now[of::CAPACITY], "span {span} at {now}: {room}");
                let wanted: u64 = n.points[of::DEMAND].iter().sum();
                most[0] = most[0].max(wanted as f64 / n.ticks as f64);
                assert!(span == ALL || wanted == n.sums[of::DEMAND]);
            }
        }
    }
    assert!(d.world.stats().made(ratchet) > 50 && most[0] > 0.0);
}

#[test]
fn a_network_says_where_it_is() {
    let mut d = works();
    d.build("mast", 60, 60);
    d.build("bench-mid", 62, 62);
    d.run(5);
    let a = d.world.ask(&question(Kind::Power, 0));
    let far: Vec<_> = a.nets.iter().filter(|n| n.suppliers == 0).collect();
    assert_eq!(far.len(), 1);
    assert_eq!((far[0].at.x >> 8, far[0].at.y >> 8), (63, 63));
}

#[test]
fn electricity_by_kind_adds_up() {
    let mut d = works();
    let mut rng = Rng::new(8);
    let net = d.world.grid().power().networks().next().unwrap();
    let start = d.world.grid().power().meter(net);
    let (mut wanted, mut got, mut offered) = (start.demand.iter().sum::<u128>(), start.delivered.iter().sum::<u128>(), start.offered);
    let mut short = 0;
    for _ in 0..4000 {
        stir(&mut d, &mut rng);
        d.run(1);
        let f = d.world.grid().power().flow(net);
        short += (f.demand != f.delivered) as u32;
        wanted += f.demand.iter().sum::<u64>() as u128;
        got += f.delivered.iter().sum::<u64>() as u128;
        offered += f.offered as u128;
    }
    assert!(short > 100, "{short}");
    let a = d.world.ask(&question(Kind::Power, ALL));
    let sums = a.nets[0].sums;
    // Every total is cut to whole steps of 65536 micro-joules, twice here.
    for (ours, theirs) in [(sums[of::DEMAND], wanted), (sums[of::GOT], got), (sums[of::OFFERED], offered)] {
        assert!((theirs >> 16).abs_diff(ours as u128) <= 4, "{ours} {}", theirs >> 16);
    }
    let all = |side: usize, f: fn(&tp_sim::stats::ask::Side) -> u64| a.lines.iter().filter(|l| l.key != STORE).map(|l| f(&l.side[side])).sum::<u64>();
    let store = |side: usize| line(&a, STORE, side);
    let kinds = a.lines.len() as u64 + 3;
    assert!(all(0, |s| s.most).abs_diff(sums[of::DEMAND]) <= kinds);
    assert!(all(0, |s| s.sum).abs_diff(sums[of::GOT]) <= kinds);
    assert!(all(1, |s| s.sum).abs_diff(sums[of::SOLAR] + sums[of::GENERATED]) <= kinds);
    assert!(store(0) > 0 && store(1) > 0, "the battery took and gave");
    assert_eq!((store(0), store(1)), (sums[of::CHARGED], sums[of::DISCHARGED]));
    // What was given is what was drawn and stored.
    let given = sums[of::SOLAR] + sums[of::GENERATED] + sums[of::DISCHARGED];
    assert!(given.abs_diff(sums[of::GOT] + sums[of::CHARGED]) <= 5);
    // Two benches of different kinds, each by itself.
    let p = d.world.protos();
    for n in ["bench-mid", "bench-quick"] {
        assert!(line(&a, p.entity(n).unwrap().0 as u32, 0) > 0, "{n}");
    }
}

#[test]
fn a_network_that_is_split_and_joined_shows_no_jump() {
    let mut d = Driver::powered(t::protos());
    for x in [0, 8] {
        d.build("mast", x, 0);
        d.build("sunplate", x + 1, 1);
        d.build("cell", x + 1, -3);
        d.build("bench-mid", x - 3, 1);
    }
    d.run(400);
    let (a, b) = (d.at(0, 0), d.at(8, 0));
    let nets = |d: &Driver| d.world.ask(&question(Kind::Power, 0)).nets;
    let least = nets(&d)[0].now[of::DEMAND];
    for on in [false, true, false, true] {
        d.act(ActionKind::Wire { a, b, on });
        d.run(400);
        let n = nets(&d);
        assert_eq!(n.len(), if on { 1 } else { 2 });
        for n in &n {
            assert_eq!(n.ticks.min(200), 200, "a history of its own");
            let most = n.points[of::DEMAND].iter().max().unwrap();
            assert!(*most <= least + 1, "{most} in one tick, {least} is drawn");
        }
    }
}

#[test]
fn pollution_by_source_adds_up() {
    let mut d = works();
    let turf = d.world.protos().tile("turf").unwrap();
    d.act(ActionKind::SetTiles { surface: S, cx: 0, cy: 0, tiles: vec![turf; 1024] });
    let mut rng = Rng::new(5);
    for _ in 0..3000 {
        stir(&mut d, &mut rng);
        d.run(1);
    }
    let a = d.world.ask(&question(Kind::Pollution, ALL));
    let t = d.world.combat().pollution_totals();
    let sum = |side: usize| a.lines.iter().map(|l| l.side[side].sum).sum::<u64>();
    assert!(t.emitted > 0 && t.absorbed > 0);
    assert!((t.emitted >> 16).abs_diff(sum(0)) <= a.lines.len() as u64, "{} {}", t.emitted >> 16, sum(0));
    assert!((t.absorbed >> 16).abs_diff(sum(1)) <= 3, "{} {}", t.absorbed >> 16, sum(1));
    // Takers can be asked for by name, and are not mistaken for prototypes.
    let one = d.world.ask(&d.world.read_question("kind=pollution&span=all&names=tiles").unwrap().q);
    assert_eq!(one.lines.len(), 1);
    assert_eq!((one.lines[0].side[0].sum, one.lines[0].side[1].sum), (0, a.lines.iter().find(|l| l.key == TAKER).unwrap().side[1].sum));
}

#[test]
fn what_is_built_and_taken_away_counts_once() {
    let mut d = Driver::new(t::protos());
    (0..5).for_each(|x| d.build("crate", x, 0));
    d.run(1);
    d.act(ActionKind::Mine { entity: d.at(1, 0) });
    d.run(1);
    let a = d.world.ask(&question(Kind::Machines, ALL));
    let kind = d.world.protos().entity("crate").unwrap().0 as u32;
    assert_eq!((line(&a, kind, 0), line(&a, kind, 1)), (5, 1));
    let of = |force| d.world.ask(&Question { force: Some(force), ..question(Kind::Machines, ALL) }).lines.len();
    assert_eq!((of(PLAYER), of(ForceId(0))), (1, 0));
}

/// A recipe that takes three, of which two are to come back, and gives back all, some or
/// none of them: only the difference is made or used, also by a bonus cycle.
#[test]
fn what_a_recipe_hands_back_is_not_counted() {
    let run = |back: Product, module: bool| {
        let mut p = t::protos();
        let i = p.item("plate-blank").unwrap();
        p.recipes.edit("press-ratchet", |r| {
            r.ingredients[0] = Ingredient { item: i, count: 3, no_stats: 2 };
            r.products.push(Product { item: i, no_stats: 2, no_bonus: 2, ..back });
        });
        let mut d = Driver::new(p);
        d.build("bench-quick", 0, 0);
        d.run(1);
        let e = d.at(0, 0);
        d.recipe(e, "press-ratchet");
        if module {
            d.put(e, role::MODULES, "tuner-yield", 4);
        }
        d.run(1);
        for i in 0..6000 {
            if i % 20 == 0 {
                d.take(e, role::OUTPUT, 100);
                if i < 3000 {
                    d.put(e, role::INPUT, "plate-blank", 3);
                }
            }
            d.run(1);
        }
        assert_eq!(d.world.crafter_view(e).unwrap().state, CrafterState::WaitIngredients);
        let v = d.world.crafter_view(e).unwrap();
        let (made, used) = (d.world.stats().made(i), d.world.stats().used(i));
        let crafts = (d.world.stats().made(d.world.protos().item("ratchet").unwrap()), v.cycles as u64);
        assert_eq!(crafts.0, crafts.1);
        (crafts.1, made, used)
    };
    let two = |chance| Product { chance, ..Product::plain(ItemId(0), 2) };
    let (n, made, used) = run(two(CERTAIN), false);
    assert!(n > 100 && (made, used) == (0, n), "all of it comes back: {made} {used} of {n}");
    let (n, made, used) = run(two(0), false);
    assert_eq!((made, used), (0, 3 * n), "none comes back");
    let (n, made, used) = run(two(CERTAIN / 2), false);
    assert!(made == 0 && used > n * 17 / 10 && used < n * 23 / 10, "half of it: {used} of {n}");
    // Three come back for every two: one is made, and a bonus cycle makes one as well.
    let (n, made, used) = run(Product { min: 3, max: 3, ..two(CERTAIN) }, true);
    assert_eq!(made, n);
    assert!(used < n && used > n / 2, "bonus cycles use nothing: {used} of {n}");
}

#[test]
fn idle_machines_say_what_they_want() {
    let mut d = Driver::powered(t::protos());
    // One waits for one of two things, one has no recipe, one is full, one has no power.
    for x in 0..4 {
        d.build("bench-mid", x * 4, 0);
    }
    (0..2).for_each(|i| d.build("mast", 3 + 7 * i, 0));
    d.build("dynamo", 0, 4);
    d.build("mast", 3, 4);
    d.run(1);
    d.recipe(d.at(0, 0), "string-beads");
    d.put(d.at(0, 0), role::INPUT, "ratchet", 5);
    d.recipe(d.at(8, 0), "press-ratchet");
    d.put(d.at(8, 0), role::INPUT, "plate-blank", 100);
    d.run(6000);
    let idle = d.world.idle(Some(S), Some(PLAYER));
    let p = d.world.protos();
    let benches = idle.iter().find(|i| i.proto == p.entity("bench-mid").unwrap()).unwrap();
    assert_eq!(benches.count, 4);
    let plate = Want::Item(p.item("plate-blank").unwrap());
    assert!(benches.causes.iter().any(|c| (c.0, c.1, c.2) == (Cause::Missing, plate, 1)), "{:?}", benches.causes);
    assert!(benches.causes.iter().any(|c| c.0 == Cause::NoElectricity || c.0 == Cause::NoRecipe), "{:?}", benches.causes);
    assert_eq!(benches.working + benches.causes.iter().map(|c| c.2).sum::<u32>(), 4);
}

/// Forces of one name, or of none, are told apart by their number, and what comes last counts.
#[test]
fn a_force_can_be_asked_for_by_its_number() {
    let mut d = works();
    d.run(600);
    let own = d.world.default_force().0;
    let other = (own + 1) % d.world.forces().len() as u8;
    let told = |f: &str| {
        let asked = d.world.read_question(&format!("kind=items&span=1m{f}"))?;
        Ok::<_, String>(d.world.tell(asked).json(d.world.protos()))
    };
    let made = told(&format!("&force_id={own}")).unwrap();
    assert!(made.contains("\"ratchet\""), "{made}");
    assert_eq!(made, told(&format!("&force_id={other}&force_id={own}")).unwrap());
    assert!(!told(&format!("&force_id={other}")).unwrap().contains("\"ratchet\""));
    assert!(told("&force_id=77").unwrap_err().contains("77"));
}

#[test]
fn answers_as_text_are_json_and_slips_are_told() {
    let mut d = works();
    d.run(2000);
    let tell = |q: &str| d.world.read_question(q).map(|a| d.world.tell(a));
    for q in [
        "kind=items", "kind=items&span=5s&points=1&quality=each", "kind=items&span=all&sort=used&top=1", "kind=fluids",
        "kind=machines&span=1h", "kind=kills", "kind=science", "kind=pollution&span=1m&points=1", "kind=power&points=1&span=10m",
        "kind=idle&top=3", "kind=items&names=ratchet,plate-blank&sort=falling",
    ] {
        let told = tell(q).unwrap();
        let text = told.json(d.world.protos());
        assert!(matches!(json::Json::parse(&text).get("rows"), json::Json::List(_)), "{q}: {text}");
        assert!(!told.table(d.world.protos()).is_empty());
    }
    for q in ["", "kind=itmes", "kind=items&names=nothing", "kind=items&span=2h", "kind=items&surfce=x", "kind=items&surface=nowhere", "kind"] {
        assert!(tell(q).is_err(), "{q}");
    }
}
