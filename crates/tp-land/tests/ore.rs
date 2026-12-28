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
