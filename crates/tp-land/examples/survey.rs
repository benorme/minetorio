//! survey <folder> <name> <seed> [<half a side>] [<middle x>] [<what>:<frequency>:<size>:<richness> ...]
//!
//! Writes one of our maps the way `exporter/survey_maps.sh` writes the game's,
//! for `exporter/survey.py`. `what` is a kind of ore, `ores`, `water`, `trees`,
//! `cliffs` or `nests`; the numbers are times the usual.
use std::fmt::Write;
use tp_land::*;

const GRID: i32 = 4;
const BIN: i32 = 8;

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
    let mut trees = std::collections::BTreeMap::<(i32, i32), u32>::new();
    let mut ground = vec![vec![b'L'; (2 * half / GRID) as usize]; (2 * half / GRID) as usize];
    let mut ore = String::new();
    let mut things = String::new();
    for cy in 0..chunks {
        for cx in 0..chunks {
            let (cx, cy) = (cx + x0 / side, cy + y0 / side);
            let (g, h, l) = (chunk(&s, cx, cy), heights(&s, cx, cy), land(&s, cx, cy));
            l.trees.iter().for_each(|t| *trees.entry((t.y.div_euclid(BIN), t.x.div_euclid(BIN))).or_default() += 1);
            l.cliffs.iter().for_each(|c| writeln!(things, "cliff {} {}", c.x, c.y).unwrap());
            l.rocks.iter().for_each(|r| writeln!(things, "{} {} {}", ROCKS[r.kind as usize], r.x, r.y).unwrap());
            let (px, py) = (cx * side, cy * side);
            for i in 0..TILES {
                let (x, y) = (i % SIDE, i / SIDE);
                if g.kind[i] > 0 && h[y][x] >= 0 {
                    let name = Kind::ALL[g.kind[i] as usize - 1].name();
                    writeln!(ore, "{name} {} {} {}", px + x as i32, py + y as i32, g.amount[i]).unwrap();
                }
                if x as i32 % GRID == 0 && y as i32 % GRID == 0 {
                    ground[((py - y0) / GRID) as usize + y / GRID as usize][((px - x0) / GRID) as usize + x / GRID as usize] = b'A' + l.ground[y][x];
                }
            }
            for w in g.wells {
                if h[w.y.rem_euclid(side) as usize][w.x.rem_euclid(side) as usize] >= 0 {
                    writeln!(ore, "crude-oil {} {} {}", w.x, w.y, w.percent).unwrap();
                }
            }
        }
    }
    let to = std::path::Path::new(&a[0]).join(&a[1]);
    std::fs::create_dir_all(&to)?;
    std::fs::write(to.join("ore.txt"), ore)?;
    nests(&s, Area { x0, y0, x1: mid + half, y1: half }, |n| writeln!(things, "{} {} {}", n.what.name(), n.x, n.y).unwrap());
    std::fs::write(to.join("things.txt"), things)?;
    let trees: String = trees.iter().map(|((y, x), n)| format!("{x} {y} {n}\n")).collect();
    std::fs::write(to.join("trees.txt"), trees)?;
    std::fs::write(to.join("ground.txt"), ground.iter().flat_map(|l| l.iter().chain(b"\n")).copied().collect::<Vec<u8>>())?;
    let mut job = format!("seed {}\narea {x0} {y0} {} {}\ngrid {GRID}\nbin {BIN}\nusual crude-oil 100\n", s.seed, mid + half, half);
    for (k, name) in GROUNDS.iter().enumerate() {
        writeln!(job, "{} {} {name}", if k < 2 { "water" } else { "land" }, (b'A' + k as u8) as char).unwrap();
    }
    std::fs::write(to.join("job.txt"), job)
}
