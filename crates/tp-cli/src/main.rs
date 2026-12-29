//! Command-line tools around a bundle.
#![forbid(unsafe_code)]

mod combat;
mod rail;
mod robots;
mod scenes;
mod space;
mod world;

use std::process::ExitCode;
use std::sync::atomic::AtomicU32;
use std::time::Instant;
use tp_import::bundle::{Bundle, ImportError, OnBadLine};
use tp_import::{census, export, report};

type Outcome = Result<ExitCode, String>;

/// A subcommand. New ones are a row here and a function.
struct Command {
    name: &'static str,
    args: &'static str,
    about: &'static str,
    run: fn(Args) -> Outcome,
}

const COMMANDS: &[Command] = &[
    Command { name: "census", args: "<bundle>", about: "recount the bundle and compare with its census.json", run: census },
    Command { name: "check", args: "<bundle>", about: "read everything and report what does not fit", run: check },
    Command { name: "protos", args: "<bundle>", about: "print the sizes of the prototype tables", run: protos },
    Command {
        name: "assemble",
        args: "<raw> <script-output> <bundle>",
        about: "make a bundle of what the exporter mod wrote, as exporter/assemble.py does",
        run: assemble,
    },
    Command {
        name: "import",
        args: "<bundle> <out.tps> [--surface NAME]",
        about: "build a world, save it and say what became of everything",
        run: world::import,
    },
    Command {
        name: "showroom",
        args: "<bundle> <out.tps>",
        about: "a flat field with one of everything that has a screen, for tests",
        run: world::showroom,
    },
    Command {
        name: "check-world",
        args: "<bundle> [--surface NAME]",
        about: "build a world and test it: against the bundle, for replay, saving and lost items",
        run: world::check_world,
    },
    Command {
        name: "run",
        args: "<world.tps> --ticks N [--out FILE]",
        about: "run a world and save it",
        run: world::run,
    },
    Command {
        name: "checksum",
        args: "<world.tps> [--ticks N]",
        about: "print the state hash, after N ticks",
        run: world::checksum,
    },
    Command {
        name: "power",
        args: "<world.tps> [--ticks N]",
        about: "say how each surface's electric networks do, after N ticks",
        run: world::power,
    },
    Command {
        name: "bench",
        args: "<world.tps> --ticks N [--warm N]",
        about: "time every stage of every tick, after warming up",
        run: world::bench,
    },
    Command {
        name: "made",
        args: "<world.tps> --ticks N [--every M]",
        about: "what was made and used, and what machines are at, every M ticks, as JSON lines",
        run: world::made,
    },
    Command {
        name: "stats",
        args: "<world.tps> [--ticks N] [--json] [kind=items span=1h surface=NAME sort=falling ...]...",
        about: "ask what was made, used, built, killed, polluted and drawn, or which machines are idle; after N ticks",
        run: world::stats,
    },
    Command {
        name: "robots",
        args: "<world.tps> --ticks N [--every M]",
        about: "what the robots of every network do, every M ticks, as `run_export.sh --trace robots` says it of the game",
        run: robots::watch,
    },
    Command {
        name: "scenes",
        args: "<bundle> <scenes.json> [--only NAME] [--store FOLDER]",
        about: "build and run the bench's scenes in empty worlds, as JSON lines (bench/README.md); keeps each world as it was at the end",
        run: scenes::scenes,
    },
];

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let command = args.first().and_then(|a| COMMANDS.iter().find(|c| c.name == a));
    let Some(command) = command else {
        if let Some(a) = args.first().filter(|a| !matches!(a.as_str(), "help" | "--help" | "-h")) {
            eprintln!("unknown command {a:?}\n");
        }
        eprintln!("usage: tp-cli <command> ...\n");
        for c in COMMANDS {
            eprintln!("  {} {}\n      {}", c.name, c.args, c.about);
        }
        return ExitCode::from(2);
    };
    match (command.run)(Args { rest: args[1..].to_vec() }) {
        Ok(code) => code,
        Err(message) => {
            eprintln!("tp-cli {}: {message}", command.name);
            ExitCode::from(2)
        }
    }
}

/// Arguments after the command's name.
pub struct Args {
    pub rest: Vec<String>,
}
impl Args {
    /// Takes `name VALUE` out of the arguments.
    fn option(&mut self, name: &str) -> Result<Option<String>, String> {
        let Some(i) = self.rest.iter().position(|a| a == name) else { return Ok(None) };
        if i + 1 >= self.rest.len() {
            return Err(format!("{name} needs a value"));
        }
        self.rest.remove(i);
        Ok(Some(self.rest.remove(i)))
    }
    fn number(&mut self, name: &str) -> Result<Option<u64>, String> {
        let v = self.option(name)?;
        v.map(|v| v.parse().map_err(|_| format!("{name} needs a number, not {v:?}"))).transpose()
    }
}

fn text(e: ImportError) -> String {
    e.to_string()
}

/// Opens the bundle named by the only argument left.
fn open(args: &Args) -> Result<Bundle, String> {
    let [path] = &args.rest[..] else { return Err("expected one argument, the bundle folder".into()) };
    Bundle::open(path).map_err(text)
}

fn verdict(good: bool) -> ExitCode {
    ExitCode::from(!good as u8)
}

fn census(args: Args) -> Outcome {
    let c = census::compare(&open(&args)?).map_err(text)?;
    c.differences.iter().for_each(|d| println!("{d}"));
    let good = c.differences.is_empty();
    println!("{}: {} values, {} differences", if good { "match" } else { "mismatch" }, c.lines, c.differences.len());
    Ok(verdict(good))
}

fn assemble(args: Args) -> Outcome {
    let [raw, script_output, bundle] = &args.rest[..] else { return Err("expected three folders".into()) };
    let (done, stop) = (AtomicU32::new(0), AtomicU32::new(0));
    let start = Instant::now();
    let watch = export::Watch { done: &done, stop: &stop };
    export::assemble(raw.as_ref(), script_output.as_ref(), bundle.as_ref(), &watch).map_err(|e| e.to_string())?;
    eprintln!("{:.2} s", start.elapsed().as_secs_f64());
    Ok(ExitCode::SUCCESS)
}

fn check(args: Args) -> Outcome {
    let start = Instant::now();
    let bundle = open(&args)?;
    let opened = start.elapsed();
    let report = report::check(&bundle, OnBadLine::Continue).map_err(text)?;
    print!("{report}");
    let read = start.elapsed() - opened;
    let rate = report.log.bytes as f64 / 1e6 / read.as_secs_f64();
    eprintln!("prototypes {:.2} s, records {:.2} s ({rate:.0} MB/s)", opened.as_secs_f64(), read.as_secs_f64());
    Ok(verdict(report.is_clean()))
}

fn protos(args: Args) -> Outcome {
    let n = open(&args)?.names;
    let rows = [
        ("items", n.items.len()),
        ("fluids", n.fluids.len()),
        ("recipes", n.recipes.len()),
        ("qualities", n.qualities.len()),
        ("tiles", n.tiles.len()),
        ("entities", n.entities.len()),
        ("entity types", n.types.len()),
        ("technologies", n.technologies.len()),
        ("virtual signals", n.virtual_signals.len()),
        ("equipment", n.equipment.len()),
        ("asteroid chunks", n.asteroid_chunks.len()),
        ("locations", n.locations.len()),
        ("routes", n.routes.len()),
        ("ammo categories", n.ammo_categories.len()),
        ("forces", n.forces.len()),
    ];
    rows.iter().for_each(|(what, n)| println!("{n:>6}  {what}"));
    println!("digest {:016x}", n.protos.digest());
    Ok(ExitCode::SUCCESS)
}
