//! survey <folder> <name> <seed> [<half a side>] [<middle x>] [<what>:<frequency>:<size>:<richness> ...]
//!
//! Writes one of our maps the way `exporter/survey_maps.sh` writes the game's,
//! for `exporter/survey.py`. `what` is a kind of ore, `ores`, `water`, `trees`,
//! `cliffs` or `nests`; the numbers are times the usual.
use std::fmt::Write;
use tp_land::*;

const GRID: i32 = 4;

fn main() -> std::io::Result<()> {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let mut s = Settings::usual(a[2].parse().expect("a seed"));
    let half: i32 = a.get(3).map_or(1600, |v| v.parse().expect("half a side"));
    let mid: i32 = a.get(4).map_or(0, |v| v.parse().expect("a middle"));
    for dial in a.iter().skip(5) {
        let mut v = dial.split(':');
        let what = v.next().expect("what");
        let mut n = || (v.next().map_or(1.0, |n| n.parse::<f64>().expect("a number")) * 256.0).round() as u16;
        let d = Dial { frequency: n(), size: n(), richness: n() };
        match what {
            "ores" => s.ores = [d; 6],
            "water" => s.water = d,
            "trees" => s.trees = d,
            "cliffs" => s.cliffs = d,
            "nests" => s.nests = d,
            name => s.ores[Kind::ALL.iter().position(|k| k.name() == name).expect("a kind of ore")] = d,
        }
    }
    let (x0, y0, side) = (mid - half, -half, SIDE as i32);
    let chunks = 2 * half / side;
    let mut ground = vec![vec![b'L'; (2 * half / GRID) as usize]; (2 * half / GRID) as usize];
    let mut ore = String::new();
    for cy in 0..chunks {
        for cx in 0..chunks {
            let (cx, cy) = (cx + x0 / side, cy + y0 / side);
            let (g, h) = (chunk(&s, cx, cy), heights(&s, cx, cy));
            let (px, py) = (cx * side, cy * side);
            for i in 0..TILES {
                let (x, y) = (i % SIDE, i / SIDE);
                if g.kind[i] > 0 && h[y][x] >= 0 {
                    let name = Kind::ALL[g.kind[i] as usize - 1].name();
                    writeln!(ore, "{name} {} {} {}", px + x as i32, py + y as i32, g.amount[i]).unwrap();
                }
                if x as i32 % GRID == 0 && y as i32 % GRID == 0 && h[y][x] < 0 {
                    ground[((py - y0) / GRID) as usize + y / GRID as usize][((px - x0) / GRID) as usize + x / GRID as usize] = if h[y][x] < DEEP { b'D' } else { b'W' };
                }
            }
            for w in g.wells {
                if h[w.y.rem_euclid(side) as usize][w.x.rem_euclid(side) as usize] >= 0 {
                    writeln!(ore, "crude-oil {} {} {}", w.x, w.y, w.percent * 3000).unwrap();
                }
            }
        }
    }
    let to = std::path::Path::new(&a[0]).join(&a[1]);
    std::fs::create_dir_all(&to)?;
    std::fs::write(to.join("ore.txt"), ore)?;
    std::fs::write(to.join("things.txt"), "")?;
    std::fs::write(to.join("trees.txt"), "")?;
    std::fs::write(to.join("ground.txt"), ground.iter().flat_map(|l| l.iter().chain(b"\n")).copied().collect::<Vec<u8>>())?;
    let job = format!("seed {}\narea {x0} {y0} {} {}\ngrid {GRID}\nbin 8\nland L grass-1\nwater W water\nwater D deepwater\n", s.seed, mid + half, half);
    std::fs::write(to.join("job.txt"), job)
}
