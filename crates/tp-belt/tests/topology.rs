//! The tile builder against a real factory: feeds it bare pieces (position,
//! direction, kind) and compares the lines it derives with the exported ones.
mod export_data;
use export_data::*;
use std::collections::BTreeMap;
use tp_base::EntityId;
use tp_belt::*;

#[derive(Default)]
struct Table(BTreeMap<&'static str, (usize, usize, Vec<String>)>);

impl Table {
    fn check(&mut self, what: &'static str, ok: bool, at: impl Fn() -> String) {
        let e = self.0.entry(what).or_default();
        e.0 += 1;
        if !ok {
            e.1 += 1;
            if e.2.len() < 3 {
                e.2.push(at());
            }
        }
    }
}

/// A piece's lines in the game's order, the hidden stub of an entrance without
/// an exit in the place of its hidden part.
fn all_lines(b: &TileBuilder, id: u32) -> [LineId; 8] {
    let mut l = *b.lines(EntityId(id)).unwrap();
    if let Some(s) = b.stub(EntityId(id)) {
        l[2..4].copy_from_slice(&s);
    }
    l
}

type Link = Option<(u32, u8, u16)>;

#[test]
fn builder_derives_the_exported_lines() {
    let Some(dir) = find("huel", "manifest.json") else { return };
    let mut t = Table::default();
    let (mut stubbed, mut seeded) = (0, 0);
    for (s, (name, recs)) in surfaces(&dir).iter().enumerate() {
        let (mut net, mut b) = (BeltNet::new(), TileBuilder::new());
        for r in recs {
            let ok = b.add(&mut net, r.piece(s as u16));
            t.check("piece accepted", ok, || format!("{name} {} at {},{}", r.id, r.x / 256, r.y / 256));
        }
        // As the world builder does it: pieces and items in one commit, close
        // pairs included.
        let mut count = 0;
        let each = |r: &Rec| -> Vec<(usize, u16, u32)> {
            let l = all_lines(&b, r.id);
            let on = (0..r.line_count()).filter(|&i| l[i].is_some());
            on.flat_map(|i| r.lines[i].1.iter().map(move |x| (i, r.lines[i].0 - x.0, x.1))).collect()
        };
        for r in recs {
            for (i, pos, p) in each(r) {
                net.seed_item(all_lines(&b, r.id)[i], pos, Payload(p)).unwrap();
                count += 1;
            }
        }
        assert!(net.commit().is_empty(), "{name}: items spilled");
        assert_eq!(net.stats().items, count);
        for r in recs {
            for (i, pos, p) in each(r) {
                let at = net.locate(all_lines(&b, r.id)[i], pos as i32);
                assert!(net.items(at.seg, at.pos, at.pos).any(|x| x.payload.0 == p), "{name} {} line {} at {pos}", r.id, i + 1);
            }
        }
        seeded += count;
        // The line-level import: links from the export's neighbours and shapes.
        let want = load(&recs.iter().collect::<Vec<_>>(), false);
        let mut feeders: BTreeMap<u32, Vec<u32>> = BTreeMap::new();
        for r in recs {
            let at = || format!("{name} {} {:?} at {},{}", r.id, r.kind, r.x as f32 / 256.0, r.y as f32 / 256.0);
            let lines = &all_lines(&b, r.id);
            let stub = r.kind == Kind::In && r.pair.is_none();
            let n = r.line_count();
            t.check("line count", lines.iter().filter(|l| l.is_some()).count() == n, at);
            if stub {
                let l = b.stub(EntityId(r.id)).unwrap();
                t.check("unpaired entrance has a hidden stub", l == [lines[2], lines[3]] && net.line_target(l[0]).is_none(), at);
                stubbed += r.lines[2].1.len() + r.lines[3].1.len();
            }
            if r.kind == Kind::Belt {
                t.check("curve shape", b.shape(EntityId(r.id)) == Some(r.shape), at);
            }
            let pair = Some(lines[2]).filter(|l| l.is_some()).and_then(|l| net.line_target(l)).map(|x| net.line_desc(x.0).owner.0);
            if r.kind == Kind::In {
                t.check("underground pair", if stub { pair.is_none() } else { pair == r.pair }, at);
            }
            let mut outs: Vec<u32> = vec![];
            for i in 0..n {
                let l = lines[i];
                if l.is_none() {
                    continue;
                }
                t.check("line length", net.line_desc(l).len == r.lines[i].0, || format!("{} line {} {}", at(), i + 1, net.line_desc(l).len));
                let link = |n: &BeltNet, l: LineId| -> Link {
                    let (x, e) = n.line_target(l)?;
                    Some((n.line_desc(x).owner.0, n.line_desc(x).index, e))
                };
                let (got, exp) = (link(&net, l), link(&want.net, want.lines[&r.id][i]));
                let side = exp.or(got).is_some_and(|x| x.2 > 0);
                let what = if side { "side entry" } else { "straight link" };
                t.check(what, got == exp, || format!("{} line {}: {got:?}, export {exp:?}", at(), i + 1));
                if let Some((o, _, _)) = got.filter(|g| g.0 != r.id && r.kind != Kind::In) {
                    outs.push(o);
                    feeders.entry(o).or_default().push(r.id);
                }
                // What the game itself says about a line that ends its segment
                // by side entry: the only external target.
                if let (Some((o, k, _)), [(u, line)]) = (got.filter(|g| g.2 > 0), &r.seg_out[i][..]) {
                    t.check("side entry lane (segment links)", (o, k + 1) == (*u, *line), at);
                }
            }
            outs.sort();
            outs.dedup();
            let exp = &r.outs;
            if r.kind != Kind::In {
                t.check("output pieces", &outs == exp, || format!("{}: {outs:?}, export {exp:?}", at()));
            }
        }
        for r in recs {
            let mut got = feeders.remove(&r.id).unwrap_or_default();
            got.sort();
            got.dedup();
            let exp = &r.ins;
            t.check("input pieces", &got == exp, || format!("{name} {}: {got:?}, export {exp:?}", r.id));
        }
    }
    println!("{:<40} {:>9} {:>9}", "category", "checked", "mismatch");
    for (k, v) in &t.0 {
        println!("{k:<40} {:>9} {:>9}  {}", v.0, v.1, v.2.join("; "));
    }
    println!("items seeded through the builder in one commit: {seeded}, all in place");
    println!("items inside hidden stubs of unpaired entrances: {stubbed}");
    let bad: Vec<_> = t.0.iter().filter(|(_, v)| v.1 > 0).map(|x| x.0).collect();
    assert!(bad.is_empty(), "mismatches: {bad:?}");
}
