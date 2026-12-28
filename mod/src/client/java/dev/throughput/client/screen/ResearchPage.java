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
	private static final int X = SimScreen.LEFT;
	private static final int W = SimScreen.INNER;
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
	private static String name(Protos p, Part.Research r, int t) {
		Protos.TechProto k = p.techs.get(t);
		int level = k.firstLevel() + Math.min(r.techs().get(t).level(), Math.max(1, k.maxLevel()) - 1);
		return Icons.techName(p, t) + (k.maxLevel() > 1 ? ", level " + level : "");
	}

	void build(Ui ui, EntityDetail d, Protos p) {
		Part.Research r = d.part(Part.RESEARCH);
		int n = Math.min(r.techs().size(), p.techs.size());
		int y = SimScreen.TOP;

		if (r.current() >= 0) {
			ui.fit(X, y, W - 44, name(p, r, r.current()), Style.TEXT);
			ui.button(X + W - 40, y - 2, 40, "Stop", "Stop this research; its progress is kept", () -> SimScreen.push(Action.setResearch(d.force(), -1, false)));
			int done = r.techs().get(r.current()).done();
			ui.bar(X, y + 12, W - 30, 8, done / 65536.0, 0xFFB07A24);
			ui.right(X + W, y + 12, String.format(Locale.ROOT, "%.0f%%", done * 100 / 65536.0), Style.DIM);
		} else {
			ui.text(X, y, "Nothing is being researched", Style.AMBER);
		}

		ui.fit(X, y + 24, W, r.queue().isEmpty() ? "Nothing is queued" : "Next: " + r.queue().stream().map(t -> Icons.techName(p, t)).collect(Collectors.joining(", ")),
				Style.DIM);
		ui.search("research:search", X, y + 36, 110, this.typed);
		ui.choice(X + 114, y + 36, 76, SHOW, this.show, "Which technologies to list", v -> this.show = v);
		String wanted = this.typed.getOrDefault("research:search", "").strip().toLowerCase(Locale.ROOT);
		int[] list = IntStream.range(0, n).filter(t -> switch (this.show) {
		case 0 -> open(p, r, t);
		case 1 -> r.queue().contains(t) || r.current() == t;
		case 2 -> r.techs().get(t).level() > 0;
		default -> true;
		}).filter(t -> Icons.techName(p, t).toLowerCase(Locale.ROOT).contains(wanted)).toArray();
		ui.right(X + W, y + 38, list.length + "", Style.DIM);

		int below = this.chosen >= 0 && this.chosen < n ? 62 : 0;
		int top = y + 51;

		if (list.length == 0) {
			ui.text(X, top + 2, "There is none", Style.DIM);
		}

		ui.rows("research", X, top, W, SimScreen.FULL_BOTTOM - top - below, 12, list.length, (i, at) -> {
			int t = list[i];
			boolean here = t == this.chosen;
			int lamp = r.current() == t ? Style.AMBER : done(p, r, t) ? Style.GREEN : open(p, r, t) ? 0xFF9A9688 : 0xFF3A1614;
			String name = name(p, r, t);
			ui.add(X, at, W - 6, 12, name, (g, px, py, hot) -> {
				if (here || hot) {
					g.fill(px, py, px + W - 6, py + 12, here ? 0x50E0A030 : 0x28E0A030);
				}

				Style.lamp(g, px + 2, py + 3, lamp);
				g.text(ui.font, ui.font.plainSubstrByWidth(name, W - 24), px + 12, py + 2, Style.TEXT, false);
			}, b -> this.chosen = here ? -1 : t, List.of());
		});

		if (below > 0) {
			chosen(ui, d, p, r, SimScreen.FULL_BOTTOM - below + 4);
		}
	}

	private void chosen(Ui ui, EntityDetail d, Protos p, Part.Research r, int y) {
		int t = this.chosen;
		Protos.TechProto k = p.techs.get(t);
		Part.TechState s = r.techs().get(t);
		ui.line(X, y - 3, W);
		String needs = k.needs().stream().filter(o -> r.techs().get(o).level() == 0).map(o -> Icons.techName(p, o)).collect(Collectors.joining(", "));
		ui.fit(X, y, W, done(p, r, t) ? "Done" : !needs.isEmpty() ? "Needs " + needs
				: !k.deed().lab() ? HandScreen.deed(p, k.deed()) : s.units() <= 0 ? "Not done in a lab" : String.format(Locale.ROOT, "%,d units of %.0f s, %.0f%% done", s.units(), k.ticks() / 60.0, s.done() * 100 / 65536.0), Style.DIM);

		for (int i = 0; i < Math.min(12, k.packs().size()); i++) {
			Protos.Pack pack = k.packs().get(i);
			ui.icon(X + i * 18, y + 11, Icons.item(p, pack.item(), p.baseQuality), SimScreen.count(pack.count()),
					Ui.tip(Icons.itemName(p, pack.item(), p.baseQuality), String.format(Locale.ROOT, "%,d in all", pack.count() * s.units())), null);
		}

		if (!done(p, r, t) && s.units() > 0) {
			if (open(p, r, t)) {
				ui.button(X, y + 33, 104, "Research now", "Put aside what is being researched", () -> SimScreen.push(Action.setResearch(d.force(), t, false)));
			}

			if (r.queue().contains(t)) {
				ui.button(X + 107, y + 33, W - 214, "Drop", "Take it off the queue", () -> SimScreen.push(Action.dropResearch(d.force(), t)));
			}

			ui.button(X + W - 104, y + 33, 104, "Add to the queue", "Research it after everything queued", () -> SimScreen.push(Action.setResearch(d.force(), t, true)));
		}
	}
}
