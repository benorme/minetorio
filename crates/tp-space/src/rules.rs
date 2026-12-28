//! Every behavioural constant in one table. The defaults are this mod's own
//! placeholders; the caller overrides them with [`crate::Space::set_tuning`],
//! from the player's exported data where that has a number. All are marked
//! VERIFY: they are to be tuned with the comparison harness, and nothing else
//! in the crate hard-codes a behaviour.
//!
//! Structural rules, also VERIFY:
//! - The pull of the two ends of a route moves a platform but does not change
//!   its own speed. It goes linearly from minus the pull of the end behind to
//!   plus the pull of the end ahead.
//! - A platform keeps its speed when it passes a location without stopping,
//!   and loses all of it when it stops or turns round.
//! - Without thrust it drifts, and may fall back to where it came from.
//! - With conditions met it still waits for pods on their way to it, and takes
//!   no new ones meanwhile.
//! - Conditions about requests look only at requests that apply where it is.
//! - Damage counts from arrival, or from departure to a `fly` location.
//! - An asteroid that touches a tile is used up, whatever its health, and does
//!   not split. Asteroids do not touch each other.
//! - Where an asteroid appears on the border is measured along the border, not
//!   as a true angle. It heads for a random point of the platform.
//! - A collector arm holds one chunk per trip, reaches at once, and is busy for
//!   the way out and back.
//! - A platform keeps what it requests at the location it is at, and offers the
//!   rest of its hub to pads that ask for it.

record! {
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct Tuning {
        // ---- motion; forces are in the caller's thrust unit ----
        /// Thrust is multiplied by `m / (m + mass)` with this `m`. VERIFY.
        pub thrust_half_mass: u64,
        /// Speed gained per tick is force / (mass * inertia). VERIFY.
        pub inertia: u32,
        /// Drag is `(quadratic v^2 (mass / unit)^exponent + linear v + base)`
        /// with `v` in distance units per tick. All VERIFY.
        pub drag_quadratic_q16: u64,
        pub drag_mass_unit: u32,
        pub drag_mass_exponent_q16: u32,
        pub drag_linear_q16: u64,
        pub drag_base: u64,
        /// Q32 distance units per tick; thrust beyond it is not used. VERIFY.
        pub max_speed: u64,
        /// Steps in which surface properties are reported along a route. The
        /// value in force is off by at most 1/steps of the difference between
        /// the two ends.
        pub property_steps: u32,

        // ---- asteroids ----
        /// Tiles the field moves per distance unit travelled. VERIFY.
        pub scroll_q16: u32,
        /// The field reaches this many tiles beyond the platform: ahead,
        /// sideways, behind. VERIFY.
        pub field_ahead: u32,
        pub field_side: u32,
        pub field_behind: u32,
        /// Tiles beyond the field at which asteroids are forgotten. VERIFY.
        pub cull: u32,
        /// Multiplies every spawn rate. VERIFY.
        pub spawn_scale_q16: u32,
        /// Tables of routes are per this many tiles of field width. VERIFY.
        pub spawn_width: u32,
        /// Multiplies the rates of a location, whatever the width. Measured: six
        /// platforms at rest in a real save have about as many chunks around
        /// them as this gives, wide ones no more than others.
        pub rest_scale_q16: u32,
        pub spawns_per_tick: u32,
        /// Per platform; nothing appears above it.
        pub max_asteroids: u32,
        /// Pieces fly apart by this fraction of their offset per tick. VERIFY.
        pub split_push_q16: u32,

        // ---- pods, in ticks from launch to unloading; all VERIFY ----
        pub pod_up: u32,
        pub pod_down: u32,
        pub pod_across: u32,
        /// A request without a minimum of its own waits for a full rocket.
        /// VERIFY.
        pub full_rockets: bool,
    }
}

impl Default for Tuning {
    fn default() -> Self {
        Tuning {
            thrust_half_mass: 8_000_000,
            inertia: 60,
            drag_quadratic_q16: 100 << 16,
            drag_mass_unit: 250,
            drag_mass_exponent_q16: 3 << 14,
            drag_linear_q16: 0,
            drag_base: 8_000,
            max_speed: 12 << 32,
            property_steps: 64,
            scroll_q16: 2_500,
            field_ahead: 64,
            field_side: 40,
            field_behind: 40,
            cull: 8,
            spawn_scale_q16: 1 << 16,
            spawn_width: 128,
            rest_scale_q16: 21_845,
            spawns_per_tick: 16,
            max_asteroids: 4_096,
            split_push_q16: 512,
            pod_up: 1_500,
            pod_down: 900,
            pod_across: 700,
            full_rockets: true,
        }
    }
}
