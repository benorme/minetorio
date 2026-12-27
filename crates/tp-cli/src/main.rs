//! Command-line tools around a bundle.
#![forbid(unsafe_code)]

use std::process::ExitCode;
use std::time::Instant;
use tp_import::bundle::{Bundle, ImportError, OnBadLine};
use tp_import::{census, report};

type Outcome = Result<ExitCode, String>;

/// A subcommand. New ones are a row here and a function.
struct Command {
    name: &'static str,
    args: &'static str,
    about: &'static str,
    run: fn(&[String]) -> Outcome,
}

const COMMANDS: &[Command] = &[
    Command { name: "census", args: "<bundle>", about: "recount the bundle and compare with its census.json", run: census },
    Command { name: "check", args: "<bundle>", about: "read everything and report what does not fit", run: check },
    Command { name: "protos", args: "<bundle>", about: "print the sizes of the prototype tables", run: protos },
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
            eprintln!("  {:<20} {}", format!("{} {}", c.name, c.args), c.about);
        }
        return ExitCode::from(2);
    };
    match (command.run)(&args[1..]) {
        Ok(code) => code,
        Err(message) => {
            eprintln!("tp-cli {}: {message}", command.name);
            ExitCode::from(2)
        }
    }
}

fn text(e: ImportError) -> String {
    e.to_string()
}

/// Opens the bundle named by the only argument.
fn open(args: &[String]) -> Result<Bundle, String> {
    let [path] = args else { return Err("expected one argument, the bundle folder".into()) };
    Bundle::open(path).map_err(text)
}

fn verdict(good: bool) -> ExitCode {
    ExitCode::from(!good as u8)
}

fn census(args: &[String]) -> Outcome {
    let c = census::compare(&open(args)?).map_err(text)?;
    c.differences.iter().for_each(|d| println!("{d}"));
    let good = c.differences.is_empty();
    println!("{}: {} values, {} differences", if good { "match" } else { "mismatch" }, c.lines, c.differences.len());
    Ok(verdict(good))
}

fn check(args: &[String]) -> Outcome {
    let start = Instant::now();
    let bundle = open(args)?;
    let opened = start.elapsed();
    let report = report::check(&bundle, OnBadLine::Continue).map_err(text)?;
    print!("{report}");
    let read = start.elapsed() - opened;
    let rate = report.log.bytes as f64 / 1e6 / read.as_secs_f64();
    eprintln!("prototypes {:.2} s, records {:.2} s ({rate:.0} MB/s)", opened.as_secs_f64(), read.as_secs_f64());
    Ok(verdict(report.is_clean()))
}

fn protos(args: &[String]) -> Outcome {
    let n = open(args)?.names;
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
