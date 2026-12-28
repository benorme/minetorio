//! The way out of a machine that gives its goods away by itself, as drills and
//! some crafting machines do (DESIGN section 9): onto a belt, into whatever
//! stands there, or onto the bare ground.
//!
//! Measured, for a drill and a crafting machine alike: one piece at a time onto
//! the lane on whose side the point lies, there or as close behind the piece in
//! front as that leaves room; one piece onto the ground, and the next when that
//! is gone; into a chest or machine all that fits, at once.

use crate::belts::{drop_place, token};
use crate::entity::WaitKind;
use crate::ground::{packed, pile_of};
use crate::inserter::NOTHING;
use crate::world::World;
use tp_base::*;
use tp_belt::Payload;

state_struct! {
    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct Outlet {
        /// An entity, a line or a pile of the ground.
        pub(crate) dst: u32,
        pub(crate) dst_at: u16,
        pub(crate) lane: bool,
        /// Waits of its machine at the belt, see `belts::token`.
        pub(crate) waits: u8,
    }
}
impl Outlet {
    pub(crate) const NEW: Outlet = Outlet { dst: NOTHING, dst_at: 0, lane: false, waits: 0 };
}

impl World {
    /// What the point `at` leads to now, for a machine whose outlet was `was`.
    pub(crate) fn outlet_at(&mut self, id: EntityId, at: Pos, was: Outlet) -> Outlet {
        let surface = self.ents.info(id).expect("row without entity").surface;
        let (x, y) = at.tile();
        let e = self.store_at(surface, x, y); // --- rail ---
        let mut o = Outlet::NEW;
        if e.is_none() {
            (o.dst, o.dst_at) = (self.ground_end(surface, at), packed(at));
        } else if e != id {
            o.dst = e.0;
            if let Some(l) = self.lane_point(e, at) {
                let k = l.side();
                (o.dst, o.dst_at, o.lane) = (l.lines[k].0, l.drop_at(k), true);
            }
        }
        self.ground_ends([was.dst, NOTHING], [o.dst, NOTHING]);
        if (o.dst, o.dst_at, o.lane) == (was.dst, was.dst_at, was.lane) {
            o.waits = was.waits;
        }
        o
    }
    pub(crate) fn outlet_gone(&mut self, was: Outlet) {
        self.ground_ends([was.dst, NOTHING], [NOTHING; 2]);
    }

    /// Give away some of a stack: onto a belt one piece, or a pile of up to
    /// `pile`, `ahead` by one tick of its motion. Returns how much went.
    pub(crate) fn outlet_give(&mut self, id: EntityId, o: &Outlet, st: ItemStack, pile: u32, ahead: bool) -> u32 {
        if o.dst == NOTHING {
            return 0;
        }
        if let Some(p) = pile_of(o.dst) {
            return self.pile_lay(p, o.dst_at, st.item, st.quality) as u32;
        }
        let info = *self.ents.info(id).expect("row without entity");
        if !o.lane {
            return self.port_pour(EntityId(o.dst), st, info.force);
        }
        let net = &mut self.belts[info.surface.idx()].net;
        let (l, floor) = drop_place(net, o.dst, o.dst_at);
        let step = if ahead { net.line_desc(tp_belt::LineId(o.dst)).speed as i32 } else { 0 };
        let pos = (l.pos + step).min(net.segment_len(l.seg));
        let n = st.count.min(pile).min(u8::MAX as u32);
        if net.drop_near(l.seg, pos, floor, Payload::new(st.item, st.quality, n as u8)) { n } else { 0 }
    }

    /// Sleep on `link` until there may be room for it. With nothing in front
    /// nobody waits: building there wakes it.
    pub(crate) fn outlet_wait(&mut self, id: EntityId, o: &mut Outlet, link: usize, st: ItemStack) {
        if o.dst == NOTHING {
            return;
        }
        if let Some(p) = pile_of(o.dst) {
            return self.sleep_link(id, link, self.pile_inv(p), WaitKind::InvRemove);
        }
        if !o.lane {
            self.port_wait_room(id, link, EntityId(o.dst), st.item, st.quality);
            return;
        }
        if o.waits == 0 {
            let s = self.ents.info(id).expect("row without entity").surface.idx();
            let net = &mut self.belts[s].net;
            let (l, floor) = drop_place(net, o.dst, o.dst_at);
            if net.wait(l.seg, tp_belt::WaitKind::Gap { pos: l.pos, floor }, token::new(id, token::DROP)) {
                o.waits = 1 << token::DROP;
            } else {
                self.wheel.schedule(self.now + 1, id, self.ents.token(id));
            }
        }
    }
}
