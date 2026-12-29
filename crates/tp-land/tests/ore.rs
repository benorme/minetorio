use std::collections::BTreeMap;
use tp_land::*;

const ALL: Area = Area { x0: -1600, y0: -1600, x1: 1600, y1: 1600 };

fn list(s: &Settings, a: Area) -> BTreeMap<u64, Patch> {
    let mut out = BTreeMap::new();
    patches(s, a, |p| assert!(out.insert(p.id, p).is_none(), "one id, one patch"));
    out
}

/// What the chunks have is what the patches have one by one, however the land is cut.
#[test]
fn patches_and_chunks_agree() {
    for seed in 0..3 {
        let s = Settings::usual(seed);
        let all = list(&s, ALL);
        assert_eq!(all.values().filter(|p| p.first).count(), 4);
        let most = reach(&s);
        let mut land = vec![(0u32, 0u8); ALL.len()];
        let (mut tiles, mut found) = ([0u32; 6], Vec::new());
        for p in all.values() {
            assert_eq!(patch(&s, p.id), Some(*p));
            assert!(p.reach <= most[p.kind as usize]);
            p.tiles(&s, ALL, |at, n| {
                let (x, y) = (ALL.x0 + (at % 3200) as i32, ALL.y0 + (at / 3200) as i32);
                assert!((x - p.x).pow(2) + (y - p.y).pow(2) <= p.reach.pow(2));
                tiles[p.kind as usize] += 1;
                land[at] = land[at].max((n, p.kind as u8 + 1));
            });
            wells(&s, p, ALL, |w| found.push((w.x, w.y, w.percent)));
        }
        assert!(tiles[..5].iter().all(|n| *n > 500) && found.len() > 20, "{tiles:?} and {} wells", found.len());
        let mut again = Vec::new();
        for (cx, cy) in (0..100 * 100).map(|i| (i % 100 - 50, i / 100 - 50)) {
            let (a, g) = (Area::chunk(cx, cy), chunk(&s, cx, cy));
            assert!(list(&s, a).iter().all(|(id, p)| all.get(id) == Some(p) || p.x.abs().max(p.y.abs()) > 1500));
            for i in 0..TILES {
                let at = (a.y0 - ALL.y0) as usize * 3200 + i / 32 * 3200 + (a.x0 - ALL.x0) as usize + i % 32;
                assert_eq!(g.amount[i], land[at].0);
                assert_eq!(g.kind[i] == 0, g.amount[i] == 0);
            }
            assert!(g.wells.iter().all(|w| a.has(w.x, w.y)));
            again.extend(g.wells.iter().map(|w| (w.x, w.y, w.percent)));
        }
        found.sort_unstable();
        again.sort_unstable();
        assert_eq!(found, again);
    }
}

#[test]
fn dials_do_what_they_say() {
    let far = Area { x0: 300, y0: 300, x1: 3500, y1: 3500 };
    let count = |s: &Settings| {
        let mut n = (0u64, 0u64);
        list(s, far).values().filter(|p| p.kind == Kind::Iron).for_each(|p| p.tiles(s, far, |_, a| n = (n.0 + 1, n.1 + a as u64)));
        n
    };
    let usual = Settings::usual(5);
    let with = |d: Dial| Settings { ores: [d; 6], ..usual.clone() };
    let (tiles, sum) = count(&usual);
    let twice = |a: u64, b: u64| (b * 14..b * 28).contains(&(a * 10));
    assert!(twice(count(&with(Dial { frequency: 512, ..Dial::USUAL })).0, tiles));
    assert!(twice(count(&with(Dial { size: 512, ..Dial::USUAL })).0, tiles));
    let rich = count(&with(Dial { richness: 512, ..Dial::USUAL }));
    assert!(rich.0 == tiles && twice(rich.1, sum));
    assert_eq!(count(&with(Dial::NONE)), (0, 0));
}

/// But what one begins with stays.
#[test]
fn none_nearer_than_asked() {
    let mut s = Settings::usual(9);
    let near = |s: &Settings| {
        let mut n = [i32::MAX; 6];
        list(s, ALL).values().filter(|p| !p.first).for_each(|p| n[p.kind as usize] = n[p.kind as usize].min(p.x * p.x + p.y * p.y));
        n
    };
    assert!(near(&s).iter().any(|r| *r < 700 * 700));
    s.least = [700, 700, 700, 700, 1000, 900];
    for (r, least) in near(&s).iter().zip(s.least) {
        assert!(*r >= (least as i32 - 1).pow(2) && *r < 1600 * 1600);
    }
    assert_eq!(list(&s, ALL).values().filter(|p| p.first).count(), 4);
}

#[test]
fn settings_cross_as_bytes() {
    let mut b = 77u64.to_le_bytes().to_vec();
    (0..36u16).for_each(|i| b.extend((i + 1).to_le_bytes()));
    let s = Settings::read(&b).unwrap();
    assert_eq!((s.seed, s.ores[0].frequency, s.ores[1].size, s.water.frequency, s.nests.richness, s.least[5]), (77, 1, 5, 19, 30, 36));
    assert!(Settings::read(&b[1..]).is_none());
}

/// `cargo test --profile quick -p tp-land cost -- --ignored --nocapture`
#[test]
#[ignore]
fn cost() {
    let s = Settings::usual(1);
    let (mut none, mut some) = ((0u32, 0f64), (0u32, 0f64));
    for (cx, cy) in (0..100 * 100).map(|i| (i % 100 - 50, i / 100 - 50)) {
        let t = std::time::Instant::now();
        let g = std::hint::black_box(chunk(&s, cx, cy));
        let us = t.elapsed().as_secs_f64() * 1e6;
        let to = if g.amount.iter().any(|n| *n > 0) { &mut some } else { &mut none };
        *to = (to.0 + 1, to.1 + us);
    }
    println!("{} chunks without ore {:.2} us each, {} with some {:.2}", none.0, none.1 / none.0 as f64, some.0, some.1 / some.0 as f64);
}

/// What a player finds first, against the starts of usual maps of the game: how far off the middle of each of the four
/// is, how many tiles it has above water and how many thousand of ore, and how much single maps differ in that.
/// `cargo run --profile quick -p tp-land --example starts -- 400` has more of it.
#[test]
fn one_begins_as_measured() {
    const MAPS: usize = 200;
    // Mean and standard deviation of 60 maps.
    let want = [
        [(60.5, 14.2), (741.0, 127.0), (391.0, 103.0)],
        [(61.2, 17.3), (408.0, 75.0), (299.0, 83.0)],
        [(58.8, 16.9), (332.0, 53.0), (294.0, 87.0)],
        [(64.0, 17.6), (201.0, 40.0), (139.0, 42.0)],
    ];
    let mut seen = vec![[Vec::new(), Vec::new(), Vec::new()]; 4];
    let all = Area { x0: -160, y0: -160, x1: 160, y1: 160 };
    for seed in 1..=MAPS as u64 {
        let s = Settings::usual(seed * 7919 * 104_729);
        for p in list(&s, all).values().filter(|p| p.first) {
            let (mut n, mut sum, mut x, mut y) = (0.0, 0.0, 0.0, 0.0);
            p.tiles(&s, all, |i, amount| {
                let (tx, ty) = (all.x0 + i as i32 % 320, all.y0 + i as i32 / 320);
                if height(&s, tx, ty) >= 0 {
                    (n, sum, x, y) = (n + 1.0, sum + amount as f64 / 1000.0, x + tx as f64, y + ty as f64);
                }
            });
            let of = &mut seen[p.kind as usize];
            [f64::hypot(x / n, y / n), n, sum].into_iter().zip(of).for_each(|(v, to)| to.push(v));
        }
    }
    for (kind, (seen, want)) in seen.iter().zip(want).enumerate() {
        for (what, (v, (mean, differ))) in ["far", "tiles", "content"].iter().zip(seen.iter().zip(want)) {
            assert_eq!(v.len(), MAPS);
            let m = v.iter().sum::<f64>() / MAPS as f64;
            let d = (v.iter().map(|v| (v - m).powi(2)).sum::<f64>() / MAPS as f64).sqrt();
            // By chance the mean of 60 maps is off by an eighth of how much they differ, and that by a tenth.
            assert!((m - mean).abs() < 0.3 * differ && (0.65..1.4).contains(&(d / differ)), "{:?} {what}: {m:.1} +- {d:.1}, measured {mean} +- {differ}", Kind::ALL[kind]);
        }
    }
}
