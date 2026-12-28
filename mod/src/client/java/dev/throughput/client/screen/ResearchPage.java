package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

/** Technologies, from any lab: what is done, what can be, what it costs, and what is next. */
final class ResearchPage {
	private static final int W = SimScreen.WIDE;
	private static final List<String> SHOW = List.of("Can research", "Queued", "Done", "All");
	private final Map<String, String> typed = new HashMap<>();
	private int show;
	private int chosen = -1;

	private static boolean done(Protos p, Part.Research r, int t) {
		return r.techs().get(t).level() >= Math.max(1, p.techs.get(t).maxLevel());
	}

	private static boolean open(Protos p, Part.Research r, int t) {
		return !done(p, r, t) && p.techs.get(t).needs().stream().allMatch(n -> r.techs().get(n).level() > 0);
	}

	/** With the level it would reach, if it has more than one. */
	static String name(Protos p, Part.Research r, int t) {
		Protos.TechProto k = p.techs.get(t);
		int level = k.firstLevel() + Math.min(r.techs().get(t).level(), Math.max(1, k.maxLevel()) - 1);
		return Icons.techName(p, t) + (k.maxLevel() > 1 ? ", level " + level : "");
	}

	void build(Ui ui, EntityDetail d, Protos p) {
		build(ui, d.force(), d.part(Part.RESEARCH), p);
	}

	void build(Ui ui, int force, Part.Research r, Protos p) {
		int n = Math.min(r.techs().size(), p.techs.size());
		int y = 2;

		if (r.current() >= 0) {
			ui.fit(0, y, W - 44, name(p, r, r.current()), Grey.TEXT);
			ui.button(W - 40, y - 2, 40, "Stop", "Stop this research; its progress is kept", () -> SimScreen.push(Action.setResearch(force, -1, false)));
			int done = r.techs().get(r.current()).done();
			ui.bar(0, y + 14, W - 30, 8, done / 65536.0, Grey.DONE);
			ui.right(W, y + 15, String.format(Locale.ROOT, "%.0f%%", done * 100 / 65536.0), Grey.DIM);
		} else {
			ui.text(0, y, "Nothing is being researched", Grey.AMBER);
		}

		ui.fit(0, y + 25, W, r.queue().isEmpty() ? "Nothing is queued" : "Next: " + r.queue().stream().map(t -> Icons.techName(p, t)).collect(Collectors.joining(", ")),
				Grey.DIM);
		ui.search("research:search", 0, y + 36, 110, this.typed);
		ui.choice(114, y + 36, 76, SHOW, this.show, "Which technologies to list", v -> this.show = v);
		String wanted = this.typed.getOrDefault("research:search", "").strip().toLowerCase(Locale.ROOT);
		int[] list = IntStream.range(0, n).filter(t -> switch (this.show) {
		case 0 -> open(p, r, t);
		case 1 -> r.queue().contains(t) || r.current() == t;
		case 2 -> r.techs().get(t).level() > 0;
		default -> true;
		}).filter(t -> Icons.techName(p, t).toLowerCase(Locale.ROOT).contains(wanted)).toArray();
		ui.right(W, y + 38, list.length + "", Grey.DIM);

		int below = this.chosen >= 0 && this.chosen < n ? 62 : 0;
		int top = y + 51;

		if (list.length == 0) {
			ui.text(0, top + 2, "There is none", Grey.DIM);
		}

		ui.rows("research", 0, top, W, SimScreen.WIDE_HIGH - top - below, 12, list.length, (i, at) -> {
			int t = list[i];
			boolean here = t == this.chosen;
			int lamp = r.current() == t ? Grey.WAITS : done(p, r, t) ? Grey.GOES : open(p, r, t) ? 0xFFE0E0E0 : 0xFF8B8B8B;
			String name = name(p, r, t);
			String shown = ui.cut(name, W - 24);
			ui.add(0, at, W - 6, 12, name, (g, px, py, hot) -> {
				if (here || hot) {
					g.fill(px, py, px + W - 6, py + 12, here ? Grey.CHOSEN : 0x38FFFFFF);
				}

				Grey.dot(g, px + 2, py + 3, lamp);
				g.text(ui.font, shown, px + 12, py + 2, Grey.TEXT, false);
			}, b -> this.chosen = here ? -1 : t, List.of());
		});

		if (below > 0) {
			chosen(ui, force, p, r, SimScreen.WIDE_HIGH - below + 4);
		}
	}

	private void chosen(Ui ui, int force, Protos p, Part.Research r, int y) {
		int t = this.chosen;
		Protos.TechProto k = p.techs.get(t);
		Part.TechState s = r.techs().get(t);
		ui.line(0, y - 3, W);
		String needs = k.needs().stream().filter(o -> r.techs().get(o).level() == 0).map(o -> Icons.techName(p, o)).collect(Collectors.joining(", "));
		ui.fit(0, y, W, done(p, r, t) ? "Done" : !needs.isEmpty() ? "Needs " + needs
				: !k.deed().lab() ? HandScreen.deed(p, k.deed()) : s.units() <= 0 ? "Not done in a lab" : String.format(Locale.ROOT, "%,d units of %.0f s, %.0f%% done", s.units(), k.ticks() / 60.0, s.done() * 100 / 65536.0), Grey.DIM);

		for (int i = 0; i < Math.min(12, k.packs().size()); i++) {
			Protos.Pack pack = k.packs().get(i);
			ui.icon(i * 18, y + 11, Icons.item(p, pack.item(), p.baseQuality), SimScreen.count(pack.count()),
					Ui.tip(Icons.itemName(p, pack.item(), p.baseQuality), String.format(Locale.ROOT, "%,d in all", pack.count() * s.units())), null);
		}

		if (!done(p, r, t) && s.units() > 0) {
			if (open(p, r, t)) {
				ui.button(0, y + 33, 104, "Research now", "Put aside what is being researched", () -> SimScreen.push(Action.setResearch(force, t, false)));
			}

			if (r.queue().contains(t)) {
				ui.button(107, y + 33, W - 214, "Drop", "Take it off the queue", () -> SimScreen.push(Action.dropResearch(force, t)));
			}

			ui.button(W - 104, y + 33, 104, "Add to the queue", "Research it after everything queued", () -> SimScreen.push(Action.setResearch(force, t, true)));
		}
	}
}
