//! rings <how many> [<generation>]
//!
//! Of many of our maps, ring by ring around the start: how much of it is under water, and for each kind of ore how many
//! patches have their middle there, to a million tiles, and how many tiles one has on average (of oil, wells); and how far
//! the nearest uranium and oil are.
use tp_land::*;

const RINGS: [i32; 11] = [0, 150, 250, 350, 400, 450, 600, 800, 1000, 1300, 1536];

fn main() {
    let a: Vec<u64> = std::env::args().skip(1).map(|v| v.parse().expect("a number")).collect();
    let ring = |r: f64| RINGS.windows(2).position(|w| (w[0] as f64..w[1] as f64).contains(&r));
    let (mut wet, mut land, mut near) = ([0u64; 10], [0u64; 10], [Vec::new(), Vec::new()]);
    let mut seen = [[(0u32, 0.0f64); 10]; 6];
    for k in 1..=a[0] {
        let s = Settings { generation: a.get(1).map_or(NEWEST, |g| *g as u16), ..Settings::usual(k * 7919 * 104729) };
        for (cx, cy) in (0..96 * 96).map(|i| (i % 96 - 48, i / 96 - 48)) {
            let h = heights(&s, cx, cy);
            for (i, j) in (0..16).map(|n| (n % 4 * 8, n / 4 * 8)) {
                if let Some(r) = ring(f64::hypot((cx * 32 + i) as f64, (cy * 32 + j) as f64)) {
                    land[r] += 1;
                    wet[r] += (h[j as usize][i as usize] < 0) as u64;
                }
            }
        }
        let mut first = [9999.0f64; 2];
        patches(&s, Area { x0: -1600, y0: -1600, x1: 1600, y1: 1600 }, |p| {
            let (mut n, mut x, mut y) = (0.0, 0.0, 0.0);
            let mut add = |tx: i32, ty: i32| {
                if height(&s, tx, ty) >= 0 {
                    (n, x, y) = (n + 1.0, x + tx as f64, y + ty as f64);
                }
            };
            let a = Area { x0: p.x - p.reach, y0: p.y - p.reach, x1: p.x + p.reach + 1, y1: p.y + p.reach + 1 };
            if p.kind == Kind::Oil {
                wells(&s, &p, a, |w| add(w.x, w.y));
            } else {
                p.tiles(&s, a, |i, _| add(a.x0 + i as i32 % (a.x1 - a.x0), a.y0 + i as i32 / (a.x1 - a.x0)));
            }
            if n >= if p.kind == Kind::Oil { 1.0 } else { 40.0 } {
                let r = f64::hypot(x / n, y / n);
                if p.kind >= Kind::Uranium {
                    let f = &mut first[(p.kind == Kind::Oil) as usize];
                    *f = f.min(r);
                }
                if let Some(r) = ring(r) {
                    let to = &mut seen[p.kind as usize][r];
                    *to = (to.0 + 1, to.1 + n);
                }
            }
        });
        near.iter_mut().zip(first).for_each(|(n, f)| n.push(f));
    }
    for r in 0..10 {
        let area = std::f64::consts::PI * ((RINGS[r + 1] as f64).powi(2) - (RINGS[r] as f64).powi(2)) / 1e6 * a[0] as f64;
        print!("{:4} to {:4}: water {:4.1} %", RINGS[r], RINGS[r + 1], 100.0 * wet[r] as f64 / land[r] as f64);
        for k in Kind::ALL {
            let (n, sum) = seen[k as usize][r];
            print!("  {} {:.2} ({:.0})", &k.name()[..4], n as f64 / area, sum / n.max(1) as f64);
        }
        println!();
    }
    for (n, name) in near.iter_mut().zip(["uranium", "oil"]) {
        n.sort_by(f64::total_cmp);
        let nearer = |d: f64| 100.0 * n.iter().filter(|v| **v < d).count() as f64 / n.len() as f64;
        println!("nearest {name}: {:.0} on average; nearer than 200 in {:.0} % of the maps, 250 in {:.0}, 300 in {:.0}, 350 in {:.0}, 400 in {:.0}", n.iter().sum::<f64>() / n.len() as f64, nearer(200.0), nearer(250.0), nearer(300.0), nearer(350.0), nearer(400.0));
    }
}
