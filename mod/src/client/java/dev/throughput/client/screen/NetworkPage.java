package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/** The logistic network of a roboport or chest: its robots, and everything it has or lacks. */
final class NetworkPage {
	private static final int X = SimScreen.LEFT;
	private static final List<String> SHOW = List.of("In stock", "Wanted");
	private final Map<String, String> typed = new HashMap<>();
	private int show;

	private static void robots(Ui ui, int y, String name, Part.Robots r) {
		ui.fact(X, y, SimScreen.INNER, name + " robots free", String.format(Locale.ROOT, "%,d of %,d", r.available(), r.total()));
	}

	void build(Ui ui, EntityDetail d, Protos p) {
		Part.LogisticNetwork n = d.part(Part.LOGISTIC_NETWORK);
		int y = SimScreen.TOP;
		ui.fact(X, y, SimScreen.INNER, "Network " + n.id(), String.format(Locale.ROOT, "%,d roboports", n.roboports()));
		robots(ui, y + 11, "Logistic", n.logistic());
		robots(ui, y + 22, "Building", n.construction());
		ui.fact(X, y + 33, SimScreen.INNER, "Charging, waiting for a pad", String.format(Locale.ROOT, "%,d, %,d", n.logistic().charging() + n.construction().charging(),
				n.logistic().waiting() + n.construction().waiting()));
		y += 11;
		ui.search("network:search", X, y + 36, 120, this.typed);
		ui.choice(X + 124, y + 36, 60, SHOW, this.show, "Which items to list", v -> this.show = v);
		String wanted = this.typed.getOrDefault("network:search", "").strip().toLowerCase(Locale.ROOT);
		List<Part.NetworkItem> items = n.items().stream().filter(i -> amount(i) > 0)
				.filter(i -> Icons.itemName(p, i.item(), i.quality()).toLowerCase(Locale.ROOT).contains(wanted))
				.sorted(Comparator.comparingLong(this::amount).reversed().thenComparing(Part.NetworkItem::item)).toList();
		ui.right(X + SimScreen.INNER, y + 38, items.size() + "", Style.DIM);

		if (items.isEmpty()) {
			ui.text(X, y + 56, wanted.isEmpty() ? this.show == 0 ? "It holds nothing" : "Nothing is missing" : "Nothing is called that", Style.DIM);
		}

		int top = y + 52;
		ui.rows("network", X, top, SimScreen.INNER, SimScreen.FULL_BOTTOM - top, 18, (items.size() + 10) / 11, (row, at) -> {
			for (int i = row * 11; i < Math.min(items.size(), row * 11 + 11); i++) {
				Part.NetworkItem it = items.get(i);
				ui.icon(X + i % 11 * 18, at, Icons.item(p, it.item(), it.quality()), SimScreen.count(amount(it)),
						Ui.tip(Icons.itemName(p, it.item(), it.quality()), String.format(Locale.ROOT, "%,d in stock", it.supply()),
								String.format(Locale.ROOT, "%,d wanted", it.demand())), null);
			}
		});
	}

	private long amount(Part.NetworkItem i) {
		return this.show == 0 ? i.supply() : i.demand();
	}
}
