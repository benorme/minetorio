//! From a bundle on disk to a world.

use crate::bundle::{Bundle, ImportError, OnBadLine};
use crate::model::*;
use crate::sink::*;
use std::path::Path;
use tp_base::*;
use tp_sim::World;

/// Read a bundle and build its world.
///
/// The construction side is not connected yet: everything is read, mapped and
/// discarded, and the result is always [`ImportError::NotWired`] or the first
/// real error. The builder takes [`Discard`]'s place here.
pub fn load_bundle(path: impl AsRef<Path>) -> Result<World, ImportError> {
    let bundle = Bundle::open(path)?;
    let mut sink = Discard::default();
    let log = bundle.read(OnBadLine::Stop, &mut Mapper(&mut sink))?;
    Err(ImportError::NotWired { records: log.records })
}

/// A sink that accepts everything and keeps nothing.
#[derive(Default, Debug)]
pub struct Discard {
    pub placed: u64,
    pub calls: u64,
    /// When set, every call is written down: its name, then its arguments.
    pub trace: Option<Vec<String>>,
}

macro_rules! discard {
    ($($name:ident($($arg:ident: $t:ty),*);)*) => {$(
        fn $name(&mut self, $($arg: $t),*) -> Take {
            self.calls += 1;
            if let Some(t) = &mut self.trace {
                t.push([stringify!($name).to_string(), $(format!("{:?}", $arg)),*].join(" "));
            }
            Ok(())
        }
    )*};
}
impl Sink for Discard {
    fn place(&mut self, _: &Placement) -> Take {
        self.placed += 1;
        Ok(())
    }
    discard! {
        surface(s: &Surface<'_>);
        ground(c: &TileChunk);
        ore(p: EntityProtoId, o: &Ore);
        inventory(u: u64, i: &Inventory<'_>);
        stack(u: u64, i: &Inventory<'_>, r: &ItemRow<'_>);
        fluid(u: u64, i: u32, f: FluidFill);
        fluid_member(u: u64, i: u32, s: u64);
        energy(u: u64, e: u64);
        heat(u: u64, t: f64);
        burning(u: u64, f: ItemId, q: QualityId, l: u64);
        filters(u: u64, f: &[SlotFilter]);
        wire(a: WireEnd, b: WireEnd);
        control(u: u64, c: &ControlBehavior<'_>);
        logistic_point(u: u64, p: &LogisticPoint<'_>);
        belt(u: u64, b: &Belt<'_>);
        belt_line(u: u64, n: u8, l: i32);
        belt_item(u: u64, n: u8, a: i32, s: ItemStack);
        inserter(u: u64, i: &Inserter<'_>);
        crafter(u: u64, c: &CraftState);
        drill(u: u64, d: &Drill, p: u64, b: u64);
        lab_pack(u: u64, p: ItemId, q: QualityId, l: u64);
        roboport(u: u64, c: &LogisticCell);
        robot(u: u64, o: &[RobotOrder<'_>]);
        rail(u: u64, r: &Rail);
        rail_signal(u: u64, s: &RailSignal);
        train_stop(u: u64, n: &str, s: &TrainStop);
        rolling_stock(u: u64, s: &RollingStock);
        combinator(u: u64, p: &CombinatorParams<'_>);
        loose_item(p: Pos, s: ItemStack);
        special(u: u64, e: &Entity<'_>);
        fluid_pool(s: u64, f: FluidFill);
        force(f: &Force<'_>);
        train(t: &Train<'_>);
        logistic_network(n: &LogisticNetwork<'_>);
        circuit_network(n: &CircuitNetwork);
        electric_network(n: &ElectricNetwork);
        platform(p: &Platform<'_>);
        player(p: &Player<'_>);
    }
}
