//! A world goes on with the numbers it was begun with: each generation of them makes the same land for ever.
use tp_land::*;

/// Everything there is to a chunk, as one number.
fn sum(s: &Settings, cx: i32, cy: i32) -> u64 {
    let mut h = 0xCBF2_9CE4_8422_2325u64;
    let mut add = |v: i64| h = (h ^ v as u64).wrapping_mul(0x100_0000_01B3).rotate_left(23);
    let (g, l) = (chunk(s, cx, cy), land(s, cx, cy));
    heights(s, cx, cy).iter().flatten().for_each(|v| add(*v as i64));
    g.kind.iter().for_each(|v| add(*v as i64));
    g.amount.iter().for_each(|v| add(*v as i64));
    g.wells.iter().for_each(|w| [w.x, w.y, w.percent as i32].iter().for_each(|v| add(*v as i64)));
    l.ground.iter().flatten().for_each(|v| add(*v as i64));
    l.trees.iter().for_each(|t| [t.x, t.y, t.kind as i32].iter().for_each(|v| add(*v as i64)));
    l.rocks.iter().for_each(|r| [r.x, r.y, r.kind as i32, r.off.0 as i32, r.off.1 as i32].iter().for_each(|v| add(*v as i64)));
    l.cliffs.iter().for_each(|c| [c.x, c.y].iter().for_each(|v| add(*v as i64)));
    nests(s, Area::chunk(cx, cy), |n| [n.x, n.y, n.what as i32].iter().for_each(|v| add(*v as i64)));
    h
}

fn all(s: &Settings) -> u64 {
    let near = (0..24 * 24).map(|i| (i % 24 - 12, i / 24 - 12));
    let far = (0..200).map(|i| (i * 7 - 700, i * 13 % 101 - 50));
    near.chain(far).fold(0u64, |h, (x, y)| h.rotate_left(7) ^ sum(s, x, y))
}

/// Written down when the numbers of a generation were settled, from the code of that day. If one fails, somebody has
/// changed numbers that worlds are already made with: give the new ones a generation of their own.
#[test]
fn each_generation_stays_as_it_was() {
    let of = |generation: u16, seed: u64| all(&Settings { generation, ..Settings::usual(seed) });
    assert_eq!([1, 42, 77_000, 0x0102_0304_0506_0708].map(|s| of(0, s)), [0xD649_C7F0_2D9B_5247, 0x72AD_A491_B3C0_A637, 0x845A_D128_8D3B_6FF9, 0x5EE3_9B8D_0C24_B2B3]);
    assert_eq!([1, 42, 77_000, 0x0102_0304_0506_0708].map(|s| of(1, s)), [0x1892_B608_3D55_A2F5, 0xCF3F_86A0_8542_E729, 0x6F6A_3222_DA16_FCFA, 0x1BAD_F82E_F6D0_F3EA]);
    let d = Dial { frequency: 512, size: 128, richness: 300 };
    let mut s = Settings { generation: 0, ores: [d; 6], ..Settings::usual(5_000) };
    s.water.size = 512;
    s.least[4] = 400;
    assert_eq!(all(&s), 0x6AFD_45D6_95C4_B882);
}

/// What a world kept before there were generations is read as the first.
#[test]
fn without_a_generation_it_is_the_first() {
    let s = Settings::usual(7);
    assert_eq!(s.generation, NEWEST);
    assert_eq!(Settings::read(&s.write()), Some(s.clone()));
    let first = Settings { generation: 0, ..s.clone() };
    assert_eq!(Settings::read(&s.write()[..Settings::BYTES_AT_FIRST]), Some(first));
    let mut later = s.write();
    later[Settings::BYTES_AT_FIRST..].copy_from_slice(&(NEWEST + 1).to_le_bytes());
    assert_eq!(Settings::read(&later), None);
}
