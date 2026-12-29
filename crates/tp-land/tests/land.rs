use std::collections::{BTreeMap, BTreeSet};
use tp_land::*;

/// Some chunks far apart, by the start and out where camps are large.
fn places() -> impl Iterator<Item = (i32, i32)> {
    [(-6, -6), (30, -20), (-60, 44), (100, 90), (-140, 3)].into_iter().flat_map(|(x, y)| (0..144).map(move |i| (x + i % 12, y + i / 12)))
}

/// A camp is the same whether one asks for it whole or in pieces, and nobody
/// lives in the water, too near to the start, or in somebody else.
#[test]
fn camps_are_whole_and_dry() {
    let s = Settings::usual(2024);
    let mut all = BTreeSet::new();
    for (cx, cy) in places() {
        nests(&s, Area::chunk(cx, cy), |n| {
            assert!(Area::chunk(cx, cy).has(n.x, n.y));
            assert!(all.insert(n), "one nest, one chunk");
        });
    }
    let mut again = BTreeSet::new();
    for (x, y) in [(-6, -6), (30, -20), (-60, 44), (100, 90), (-140, 3)] {
        let a = Area { x0: x * 32, y0: y * 32, x1: (x + 12) * 32, y1: (y + 12) * 32 };
        nests(&s, a, |n| assert!(again.insert(n)));
    }
    assert_eq!(all, again);
    assert!(all.len() > 200, "{} nests", all.len());
    let mut taken = BTreeSet::new();
    for n in &all {
        let r = if n.what <= Dweller::Spitters { 2 } else { 1 };
        assert!(n.x * n.x + n.y * n.y > 140 * 140);
        for y in -r..=r {
            for x in -r..=r {
                assert!(taken.insert((n.x + x, n.y + y)), "{n:?} stands in another");
            }
        }
        assert!([(-r, -r), (r, -r), (-r, r), (r, r)].iter().all(|(x, y)| height(&s, n.x + x, n.y + y) >= 0));
    }
    // And nothing else in a nest, or in one another.
    let (mut rocks, mut cliffs) = (0, 0);
    for (cx, cy) in places() {
        let l = land(&s, cx, cy);
        let square = |x: i32, y: i32, w: i32| (0..w * w).map(move |i| (x + i % w, y + i / w));
        let all = l.cliffs.iter().flat_map(|c| square(c.x - PIECE / 2, c.y - PIECE / 2, PIECE));
        for (x, y) in all.chain(l.rocks.iter().flat_map(|r| square(r.x - 1, r.y - 1, 3))).chain(l.trees.iter().map(|t| (t.x, t.y))) {
            assert!(taken.insert((x, y)) && height(&s, x, y) >= 0 && Area::chunk(cx, cy).has(x, y), "at {x}, {y}");
        }
        rocks += l.rocks.len();
        cliffs += l.cliffs.len();
    }
    assert!(rocks > 100 && cliffs > 200, "{rocks} rocks, {cliffs} cliffs");
    // Whom one meets depends on how far out one is.
    let worst = |far: std::ops::Range<i32>| {
        all.iter().filter(|n| far.contains(&n.x.abs().max(n.y.abs()))).map(|n| n.what).max().unwrap()
    };
    assert!(worst(0..500) <= Dweller::SmallWorm && worst(3000..5000) == Dweller::HugeWorm);
}

#[test]
fn ground_follows_the_water() {
    let s = Settings::usual(99);
    let (mut seen, mut trees) = (BTreeSet::new(), 0);
    for (cx, cy) in places() {
        let (l, h) = (land(&s, cx, cy), heights(&s, cx, cy));
        assert_eq!(l, land(&s, cx, cy));
        for (i, t) in l.ground.iter().flatten().enumerate() {
            let (x, y) = (i % SIDE, i / SIDE);
            assert_eq!(*t < 2, h[y][x] < 0);
            seen.insert(*t);
        }
        let a = Area::chunk(cx, cy);
        assert_eq!(h[7][30], height(&s, a.x0 + 30, a.y0 + 7));
        for t in &l.trees {
            assert!(a.has(t.x, t.y) && (t.kind as usize) < TREES.len());
            assert!(l.ground[(t.y - a.y0) as usize][(t.x - a.x0) as usize] > 1, "a tree in the water");
        }
        trees += l.trees.len();
    }
    assert!(seen.len() > 12 && trees > 5000, "{} kinds of ground, {trees} trees", seen.len());
}

#[test]
fn what_is_not_wanted_is_not_there() {
    let s = Settings { water: Dial::NONE, trees: Dial::NONE, nests: Dial::NONE, ..Settings::usual(4) };
    for (cx, cy) in places() {
        let l = land(&s, cx, cy);
        assert!(l.trees.is_empty() && l.ground.iter().flatten().all(|t| *t > 1));
        nests(&s, Area::chunk(cx, cy), |n| panic!("{n:?}"));
    }
}

/// Against what was measured on ten usual maps of 3200 by 3200 tiles of the game,
/// so that no change to one thing spoils another unseen. `exporter/survey.py` has
/// all figures, and more exactly.
#[test]
fn much_the_same_as_measured() {
    let mut seen = BTreeMap::<&str, f64>::new();
    let (mut far, mut tiles, mut dry) = (0.0, 0.0, 0.0);
    for seed in 1..=10 {
        let s = Settings::usual(seed * 7919 * 104_729);
        for (cx, cy) in (0..100 * 100).map(|i| (i % 100 - 50, i / 100 - 50)) {
            let from = (cx * 32 + 16_i32).pow(2) + (cy * 32 + 16_i32).pow(2);
            // Ore and nests get more and larger with the distance: from 1000 to 1600 tiles off.
            if (1_000_000..2_560_000).contains(&from) {
                far += 1.0;
                let (g, h) = (chunk(&s, cx, cy), heights(&s, cx, cy));
                for (k, _) in g.kind.iter().zip(h.iter().flatten()).filter(|(k, h)| **k > 0 && **h >= 0) {
                    *seen.entry(Kind::ALL[*k as usize - 1].name()).or_default() += 1.0 / 1024.0;
                }
                nests(&s, Area::chunk(cx, cy), |n| *seen.entry(if n.what <= Dweller::Spitters { "nests" } else { "worms" }).or_default() += 1.0);
            }
            if (cx + 50) % 4 != 1 || (cy + 50) % 4 != 1 {
                continue;
            }
            let l = land(&s, cx, cy);
            let wet = l.ground.iter().flatten().filter(|t| **t <= 1).count() as f64;
            tiles += 1024.0;
            dry += 1024.0 - wet;
            *seen.entry("water").or_default() += wet;
            *seen.entry("trees").or_default() += l.trees.len() as f64;
            *seen.entry("cliffs").or_default() += l.cliffs.len() as f64;
            l.rocks.iter().for_each(|r| *seen.entry(ROCKS[r.kind as usize]).or_default() += 1.0);
        }
    }
    let area = |chunks: f64| chunks * 1024.0 / 1e6;
    // What it is, what it is a part of, how much there was, and how far off it may be.
    let want = [
        ("iron-ore", far / 1000.0, 2.87, 0.15),
        ("copper-ore", far / 1000.0, 2.48, 0.15),
        ("coal", far / 1000.0, 2.02, 0.15),
        ("stone", far / 1000.0, 1.31, 0.15),
        ("uranium-ore", far / 1000.0, 0.545, 0.3),
        ("nests", area(far), 300.0, 0.15),
        ("worms", area(far), 313.0, 0.15),
        ("water", tiles / 100.0, 26.9, 0.15),
        ("trees", dry / 1000.0, 26.1, 0.25),
        ("cliffs", tiles / 1e6, 898.0, 0.15),
        ("big-rock", tiles / 1e6, 281.0, 0.2),
        ("huge-rock", tiles / 1e6, 102.0, 0.2),
        ("big-sand-rock", tiles / 1e6, 140.0, 0.25),
    ];
    let off: Vec<_> = want.iter().map(|(what, of, is, most)| (what, seen[what] / of, is, most)).collect();
    println!("{off:.4?}");
    assert!(off.iter().all(|(_, got, is, most)| (got / *is - 1.0).abs() <= **most), "{off:.4?}");
}

/// `cargo test --profile quick -p tp-land cost -- --ignored --nocapture`
#[test]
#[ignore]
fn cost_of_all() {
    let s = Settings::usual(1);
    let of = |what: &str, f: &dyn Fn(i32, i32)| {
        let t = std::time::Instant::now();
        (0..100 * 100).for_each(|i| f(i % 100 - 50, i / 100 - 50));
        println!("{what}: {:.1} us a chunk", t.elapsed().as_secs_f64() * 100.0);
    };
    of("ore", &|x, y| drop(std::hint::black_box(chunk(&s, x, y))));
    of("water", &|x, y| { std::hint::black_box(heights(&s, x, y)); });
    of("water, ground and trees", &|x, y| drop(std::hint::black_box(land(&s, x, y))));
    of("nests", &|x, y| nests(&s, Area::chunk(x, y), |n| { std::hint::black_box(n); }));
}
