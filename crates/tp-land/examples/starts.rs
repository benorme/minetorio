//! starts <how many> [<first seed>]
//!
//! What a player finds first, of many of our maps, in tiles: for each of the four ores of the start
//! how far its nearest edge and its middle are, how many tiles it has above water, what is in them, how
//! long its rim is against a circle's of that size, and its length against its width.
use tp_land::*;

fn main() {
    let a: Vec<u64> = std::env::args().skip(1).map(|v| v.parse().expect("a number")).collect();
    let all = Area { x0: -160, y0: -160, x1: 160, y1: 160 };
    for k in 0..a[0] {
        let s = Settings::usual((a.get(1).copied().unwrap_or(1) + k) * 7919 * 104729);
        patches(&s, all, |p| {
            if !p.first {
                return;
            }
            let (mut edge, mut n, mut sum, mut x, mut y) = (f64::MAX, 0, 0u64, 0i64, 0i64);
            let (mut xx, mut yy, mut xy) = (0i64, 0i64, 0i64);
            let mut has = vec![false; 320 * 320];
            p.tiles(&s, all, |i, amount| {
                let (tx, ty) = (all.x0 + i as i32 % 320, all.y0 + i as i32 / 320);
                if height(&s, tx, ty) >= 0 {
                    edge = edge.min((tx as f64 + 0.5).hypot(ty as f64 + 0.5));
                    (n, sum, x, y) = (n + 1, sum + amount as u64, x + tx as i64, y + ty as i64);
                    (xx, yy, xy) = (xx + (tx * tx) as i64, yy + (ty * ty) as i64, xy + (tx * ty) as i64);
                    has[i] = true;
                }
            });
            let rim = (320..320 * 319).filter(|i| has[*i]).map(|i| [i - 1, i + 1, i - 320, i + 320].iter().filter(|o| !has[**o]).count()).sum::<usize>();
            let m = n as f64;
            let (mx, my) = (x as f64 / m, y as f64 / m);
            let (a, b, c) = (xx as f64 / m - mx * mx + 1.0 / 12.0, yy as f64 / m - my * my + 1.0 / 12.0, xy as f64 / m - mx * my);
            let (half, off) = ((a + b) / 2.0, ((a - b) / 2.0).hypot(c));
            let round = 8.0 * (m / std::f64::consts::PI).sqrt();
            println!("{k} {} {edge:.1} {:.1} {n} {sum} {:.3} {:.3}", p.kind.name(), mx.hypot(my), rim as f64 / round, ((half + off) / (half - off)).sqrt());
        });
    }
}
