//! What a combinator or a condition is configured to do. Plain data; the
//! `Default`s are what an absent field means.

use super::SignalId;
use tp_base::QualityId;

/// One signal and its value.
pub type Entry = (SignalId, i32);

/// A wire colour.
#[derive(Copy, Clone, PartialEq, Eq, PartialOrd, Ord, Debug)]
#[repr(u8)]
pub enum Wire {
    Red = 0,
    Green = 1,
}

/// A set of wire colours: which networks to read, or to write.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct Sel(pub(crate) u8);

impl Sel {
    pub const NEITHER: Sel = Sel(0);
    pub const RED: Sel = Sel(1);
    pub const GREEN: Sel = Sel(2);
    pub const BOTH: Sel = Sel(3);

    pub const fn new(red: bool, green: bool) -> Sel {
        Sel(red as u8 | (green as u8) << 1)
    }
    pub const fn has(self, w: Wire) -> bool {
        self.0 >> w as u8 & 1 != 0
    }
    /// The colours in both sets.
    pub const fn and(self, o: Sel) -> Sel {
        Sel(self.0 & o.0)
    }
    /// What a reader of these colours sees, given both wires' values.
    #[inline]
    pub(crate) fn sum(self, red: i32, green: i32) -> i32 {
        let r = if self.0 & 1 != 0 { red } else { 0 };
        let g = if self.0 & 2 != 0 { green } else { 0 };
        r.wrapping_add(g)
    }
}

impl Default for Sel {
    fn default() -> Self {
        Sel::BOTH
    }
}

#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
#[repr(u8)]
pub enum Cmp {
    #[default]
    Lt = 0,
    Gt = 1,
    Eq = 2,
    Ge = 3,
    Le = 4,
    Ne = 5,
}

impl Cmp {
    pub(crate) const ALL: [Cmp; 6] = [Cmp::Lt, Cmp::Gt, Cmp::Eq, Cmp::Ge, Cmp::Le, Cmp::Ne];

    #[inline]
    pub fn test<T: Ord>(self, a: T, b: T) -> bool {
        match self {
            Cmp::Lt => a < b,
            Cmp::Gt => a > b,
            Cmp::Eq => a == b,
            Cmp::Ge => a >= b,
            Cmp::Le => a <= b,
            Cmp::Ne => a != b,
        }
    }
}

#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
#[repr(u8)]
pub enum Op {
    #[default]
    Mul = 0,
    Div = 1,
    Add = 2,
    Sub = 3,
    Mod = 4,
    Pow = 5,
    Shl = 6,
    Shr = 7,
    And = 8,
    Or = 9,
    Xor = 10,
}

impl Op {
    pub(crate) const ALL: [Op; 11] = [
        Op::Mul,
        Op::Div,
        Op::Add,
        Op::Sub,
        Op::Mod,
        Op::Pow,
        Op::Shl,
        Op::Shr,
        Op::And,
        Op::Or,
        Op::Xor,
    ];

    /// Total and wrapping. Division truncates toward zero and the remainder
    /// has the dividend's sign; dividing by zero gives 0. Shift counts use
    /// their low five bits; `Shr` keeps the sign. A negative exponent gives
    /// the reciprocal truncated toward zero, and 0 for a base of 0.
    #[inline]
    pub fn apply(self, a: i32, b: i32) -> i32 {
        match self {
            Op::Mul => a.wrapping_mul(b),
            Op::Div if b == 0 => 0,
            Op::Div => a.wrapping_div(b),
            Op::Add => a.wrapping_add(b),
            Op::Sub => a.wrapping_sub(b),
            Op::Mod if b == 0 => 0,
            Op::Mod => a.wrapping_rem(b),
            Op::Pow if b >= 0 => a.wrapping_pow(b as u32),
            Op::Pow => match a {
                1 => 1,
                -1 if b & 1 == 0 => 1,
                -1 => -1,
                _ => 0,
            },
            Op::Shl => a.wrapping_shl(b as u32),
            Op::Shr => a.wrapping_shr(b as u32),
            Op::And => a & b,
            Op::Or => a | b,
            Op::Xor => a ^ b,
        }
    }
}

/// One side of an operation or comparison: a signal read from the chosen
/// wires, or a constant if `signal` is `NONE`.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Operand {
    pub signal: SignalId,
    pub constant: i32,
    pub nets: Sel,
}

impl Operand {
    pub fn signal(signal: SignalId) -> Self {
        Operand { signal, ..Self::default() }
    }
    pub fn constant(constant: i32) -> Self {
        Operand { constant, ..Self::default() }
    }
    pub fn on(self, nets: Sel) -> Self {
        Operand { nets, ..self }
    }
}

/// `first cmp second`. A blank `first` signal is never true (its `constant` is
/// ignored). `ANYTHING` and `EVERYTHING` are meaningful in `first` only, and
/// `EACH` only in a decider.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct Condition {
    pub first: Operand,
    pub cmp: Cmp,
    pub second: Operand,
}

impl Condition {
    pub fn new(first: SignalId, cmp: Cmp, second: Operand) -> Self {
        Condition { first: Operand::signal(first), cmp, second }
    }
    /// The same test seeing only the wires in `nets`.
    pub fn within(mut self, nets: Sel) -> Self {
        self.first.nets = self.first.nets.and(nets);
        self.second.nets = self.second.nets.and(nets);
        self
    }
}

/// How a decider condition joins the ones before it. `And` binds tighter. The
/// first condition's value has no effect.
#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
#[repr(u8)]
pub enum Join {
    #[default]
    Or = 0,
    And = 1,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug, Default)]
pub struct DeciderCondition {
    pub join: Join,
    pub test: Condition,
}

#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub struct DeciderOutput {
    pub signal: SignalId,
    /// Output the input's value, read from `nets`, instead of `constant`.
    pub copy: bool,
    pub constant: i32,
    pub nets: Sel,
}

impl Default for DeciderOutput {
    fn default() -> Self {
        DeciderOutput { signal: SignalId::NONE, copy: true, constant: 1, nets: Sel::BOTH }
    }
}

/// One group of constant signals. The caller applies any multiplier.
#[derive(Clone, PartialEq, Eq, Debug, Default)]
pub struct Section {
    pub active: bool,
    pub values: Vec<Entry>,
}

/// Where a quality transfer takes the quality from.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum QualitySource {
    Static(QualityId),
    /// The highest quality at which this [`super::SignalInfo::base`] is present.
    Signal(u32),
}

/// Selector modes. All read the sum of both wires.
#[derive(Copy, Clone, PartialEq, Eq, Debug)]
pub enum Selector {
    /// Signals ranked by value (from 0; ties in signal order), keeping those
    /// whose rank satisfies `rank cmp index`.
    Select { max: bool, index: Operand, cmp: Cmp },
    /// The number of different signals.
    Count { output: SignalId },
    /// One signal at random, drawn again every `interval` ticks (at least 1).
    Random { interval: u32 },
    /// Each item's stack size. Signals without one are dropped.
    StackSize,
    /// The same for rocket capacity.
    RocketCapacity,
    /// Signals whose quality satisfies `cmp quality`; `NONE` passes all.
    QualityFilter { cmp: Cmp, quality: QualityId },
    /// `target` (or `EACH` input signal) moved to another quality.
    QualityTransfer { source: QualitySource, target: SignalId },
    /// Of each signal base, only the highest or lowest quality present.
    QualitySelect { highest: bool },
    /// The game tick, time of day and day length. Blank outputs are skipped.
    Time { game_tick: SignalId, day_tick: SignalId, day_length: SignalId },
}

impl Default for Selector {
    fn default() -> Self {
        Selector::Select { max: true, index: Operand::default(), cmp: Cmp::Eq }
    }
}

#[derive(Clone, PartialEq, Eq, Debug)]
pub enum Params {
    Constant {
        enabled: bool,
        sections: Vec<Section>,
    },
    Arithmetic {
        first: Operand,
        op: Op,
        second: Operand,
        output: SignalId,
    },
    Decider {
        conditions: Vec<DeciderCondition>,
        outputs: Vec<DeciderOutput>,
        /// Emitted where `outputs` is not.
        else_outputs: Vec<DeciderOutput>,
    },
    Selector(Selector),
}

impl Params {
    /// Calls `f` with every signal whose value on `wire` can affect the output,
    /// or with `ANY` if all can.
    pub(crate) fn deps(&self, wire: Wire, mut f: impl FnMut(SignalId)) {
        let mut on = |s: SignalId, nets: Sel| {
            if s.is_some() && nets.has(wire) {
                f(if s.is_special() { ANY } else { s });
            }
        };
        match self {
            Params::Constant { .. } => {}
            Params::Arithmetic { first, second, .. } => {
                on(first.signal, first.nets);
                on(second.signal, second.nets);
            }
            Params::Decider { conditions, outputs, else_outputs } => {
                for c in conditions {
                    on(c.test.first.signal, c.test.first.nets);
                    on(c.test.second.signal, c.test.second.nets);
                }
                for o in outputs.iter().chain(else_outputs) {
                    // `EVERYTHING` as a constant still depends on what is there.
                    if o.copy || o.signal.is_special() {
                        on(o.signal, o.nets);
                    }
                }
            }
            Params::Selector(Selector::Time { .. }) => {}
            Params::Selector(_) => on(SignalId::EVERYTHING, Sel::BOTH),
        }
    }
}

/// Dependency key for "every signal". Sorts after all real signals.
pub(crate) const ANY: SignalId = SignalId::NONE;
