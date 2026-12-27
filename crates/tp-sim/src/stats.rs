//! Production counters per force and surface.

use tp_base::*;

state_struct! {
    #[derive(Clone, Debug)]
    pub struct StatRow {
        pub surface: SurfaceId,
        pub force: ForceId,
        pub made: Vec<u64>,
        pub used: Vec<u64>,
        /// In 1/65536 unit.
        pub fluid_made: Vec<u64>,
        pub fluid_used: Vec<u64>,
    }
}

state_struct! {
    #[derive(Clone, Debug, Default)]
    pub struct Stats {
        pub rows: Vec<StatRow>,
    }
}

impl Stats {
    /// Row for a surface and force, created on first use. Machines keep the
    /// index, so counting is one add.
    pub(crate) fn row(&mut self, surface: SurfaceId, force: ForceId, items: usize, fluids: usize) -> u16 {
        let found = self.rows.iter().position(|r| r.surface == surface && r.force == force);
        found.unwrap_or_else(|| {
            self.rows.push(StatRow {
                surface,
                force,
                made: vec![0; items],
                used: vec![0; items],
                fluid_made: vec![0; fluids],
                fluid_used: vec![0; fluids],
            });
            self.rows.len() - 1
        }) as u16
    }
    pub fn made(&self, item: ItemId) -> u64 {
        self.rows.iter().map(|r| r.made[item.idx()]).sum()
    }
    pub fn used(&self, item: ItemId) -> u64 {
        self.rows.iter().map(|r| r.used[item.idx()]).sum()
    }
}
