package dev.throughput.client.screen;

import dev.throughput.nat.Protos;
import dev.throughput.nat.Requests;
import java.util.List;
import java.util.Locale;
import java.util.function.Consumer;
import java.util.function.Supplier;
import org.jspecify.annotations.Nullable;

/** What a chest, a hub or a landing pad asks for, section by section. */
final class Wanted {
	static final int CHEST = 0;
	static final int HUB = 1;
	static final int PAD = 2;
	private final int kind;
	private final Supplier<List<Requests.Section>> now;
	/** Takes what is to be done to the sections. */
	private final Consumer<Consumer<List<Requests.Section>>> change;

	Wanted(int kind, Supplier<List<Requests.Section>> now, Consumer<Consumer<List<Requests.Section>>> change) {
		this.kind = kind;
		this.now = now;
		this.change = change;
	}

	int list(Ui ui, Protos p, int y) {
		List<Requests.Section> all = this.now.get();

		for (int s = 0; s < all.size(); s++) {
			y = section(ui, p, all.get(s), s, y);
		}

		ui.button(0, y, 90, "Add a section", "", () -> this.change.accept(list -> list.add(new Requests.Section())));
		return y + 19;
	}

	/** Its heading, and a place for each thing it asks for and one more. */
	private int section(Ui ui, Protos p, Requests.Section section, int s, int y) {
		ui.toggle(0, y + 2, 13, "Section " + (s + 1), section.active, section.active ? "In force; click to suspend it" : "Suspended",
				() -> this.change.accept(list -> list.get(s).active = !list.get(s).active));
		ui.field("group " + s, 15, y, 96, section.group, 60, "Group: sections of one name share their requests", v -> this.change.accept(list -> list.get(s).group = v.strip()));

		if (section.group.isEmpty()) {
			ui.text(19, y + 3, "Requests", 0xFF8B8B8B);
		}

		ui.text(115, y + 3, "x", Grey.DIM);
		ui.field("times " + s, 123, y, 40, times(section.multiplier), 8, "Multiplies every count", v -> {
			Integer m = times(v);

			if (m != null) {
				this.change.accept(list -> list.get(s).multiplier = m);
			}
		});
		ui.remove(SimScreen.INNER - 14, y, "Remove section " + (s + 1), () -> this.change.accept(list -> list.remove(s)));
		y += 16;
		int n = section.filters.size();

		for (int i = 0; i < n; i++) {
			int k = i;
			Requests.Filter r = section.filters.get(k);
			ui.icon(k % SimScreen.COLUMNS * 18, y + k / SimScreen.COLUMNS * 18, Icons.item(p, r.item, r.quality), SimScreen.count(Integer.toUnsignedLong(r.min)),
					Ui.tip(Icons.itemName(p, r.item, r.quality), asks(p, r), "Click to change, right-click to remove"), b -> {
						if (b == 1) {
							this.change.accept(list -> list.get(s).filters.remove(k));
						} else {
							ui.open(new Request(s, k));
						}
					});
		}

		ui.icon(n % SimScreen.COLUMNS * 18, y + n / SimScreen.COLUMNS * 18, Icons.ADD, null, Ui.tip("Request an item"), b -> ui.open(Picker.item(p, null,
				(item, q) -> this.change.accept(list -> list.get(s).filters.add(new Requests.Filter(item, q, p.item(item).stackSize(), Requests.NO_MAX))))));
		return y + (n / SimScreen.COLUMNS + 1) * 18 + 5;
	}

	private String asks(Protos p, Requests.Filter r) {
		return String.format(Locale.ROOT, "At least %,d", Integer.toUnsignedLong(r.min)) + (this.kind == HUB && r.from >= 0 ? ", from " + Icons.place(p, r.from) : "")
				+ (r.max == Requests.NO_MAX ? "" : String.format(Locale.ROOT, ", at most %,d", Integer.toUnsignedLong(r.max)));
	}

	/** One request, over the screen. */
	private final class Request implements Ui.Overlay {
		private static final int W = 168;
		private final int section;
		private final int at;
		private int left;
		private int top;
		private final int high = kind == HUB ? 118 : kind == PAD ? 68 : 84;

		Request(int section, int at) {
			this.section = section;
			this.at = at;
		}

		@Override
		public boolean covers(double x, double y) {
			return x >= this.left && x < this.left + W && y >= this.top && y < this.top + this.high;
		}

		private void set(Consumer<Requests.Filter> how) {
			Wanted.this.change.accept(list -> how.accept(list.get(this.section).filters.get(this.at)));
		}

		@Override
		public void build(Ui ui, Protos p) {
			List<Requests.Section> all = Wanted.this.now.get();

			if (this.section >= all.size() || this.at >= all.get(this.section).filters.size()) {
				ui.close();
				return;
			}

			Requests.Filter f = all.get(this.section).filters.get(this.at);
			String key = this.section + "." + this.at;
			this.left = (ui.screenWide - W) / 2;
			this.top = (ui.screenHigh - this.high) / 2;
			int x = this.left + 8;
			int y = this.top;
			ui.add(this.left, y, W, this.high, "", (g, px, py, hot) -> Grey.panel(g, px, py, W, this.high), null, List.of());
			ui.icon(x, y + 7, Icons.item(p, f.item, f.quality), null, Ui.tip("Another item"), b -> ui.open(Picker.item(p, null, (item, q) -> set(o -> {
				o.item = item;
				o.quality = q;
			}))));
			ui.fit(x + 23, y + 12, W - 58, Icons.itemName(p, f.item, f.quality), Grey.TEXT);
			ui.remove(this.left + W - 22, y + 7, "Close", ui::close);
			ui.text(x, y + 33, "At least", Grey.DIM);
			ui.number("min " + key, x + 50, y + 30, 60, Integer.toUnsignedLong(f.min), 0, 0xFFFFFFFEL, "At least this many", v -> set(o -> o.min = (int) v));
			y += this.high - 84;

			if (Wanted.this.kind == HUB) {
				hub(ui, p, f, key, x, y - 1);
			} else if (Wanted.this.kind == CHEST) {
				most(ui, f, key, x, y);
			}

			ui.button(x, y + 63, 70, "Remove", "Stop requesting it", () -> {
				ui.close();
				Wanted.this.change.accept(list -> list.get(this.section).filters.remove(this.at));
			});
		}

		private void most(Ui ui, Requests.Filter f, String key, int x, int y) {
			ui.text(x, y + 49, "At most", Grey.DIM);
			ui.field("max " + key, x + 50, y + 46, 60, f.max == Requests.NO_MAX ? "" : Integer.toUnsignedString(f.max), 12, "More than this is trash; empty for no limit", v -> {
				Long m = v.isBlank() ? Long.valueOf(0xFFFFFFFFL) : Ui.parse(v);

				if (m != null) {
					set(o -> o.max = (int) Math.clamp(m, 0, 0xFFFFFFFFL));
				}
			});
		}

		/** Where it may come from, and by whom. */
		private void hub(Ui ui, Protos p, Requests.Filter f, String key, int x, int y) {
			ui.text(x, y + 16, "From", Grey.DIM);
			ui.button(x + 50, y + 13, 102, f.from < 0 ? "Anywhere" : Icons.place(p, f.from), "Place it comes from", () -> ui.open(Picker.place(p, "Anywhere", to -> set(o -> o.from = to))));
			ui.toggle(x, y + 31, 76, "By rocket", f.rockets, "Silos of the place below may send it up", () -> set(o -> o.rockets = !o.rockets));
			ui.toggle(x + 78, y + 31, 78, "Platforms", f.platforms, "Other platforms at the same place may send it over", () -> set(o -> o.platforms = !o.platforms));
			ui.text(x, y + 49, "Load", Grey.DIM);
			ui.number("load " + key, x + 50, y + 46, 60, Integer.toUnsignedLong(f.load), 0, 0xFFFFFFFEL, "The least a rocket brings at once; 0 for a full one", v -> set(o -> o.load = (int) v));
		}
	}

	private static String times(int multiplier) {
		String s = String.format(Locale.ROOT, "%.2f", Integer.toUnsignedLong(multiplier) / 65536.0);
		return s.endsWith(".00") ? s.substring(0, s.length() - 3) : s;
	}

	private static @Nullable Integer times(String s) {
		try {
			double v = Double.parseDouble(s.strip());
			return v >= 0 && v < 65536 ? (int) Math.round(v * 65536) : null;
		} catch (NumberFormatException e) {
			return null;
		}
	}
}
