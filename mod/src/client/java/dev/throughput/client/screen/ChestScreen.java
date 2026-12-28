package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Requests;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.List;
import java.util.Locale;
import java.util.function.Consumer;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import org.jspecify.annotations.Nullable;

/** All of a chest's places, and below them what robots may bring to it or take. */
final class ChestScreen extends SimScreen {
	ChestScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	private static long used(EntityDetail.@Nullable Inventory inv) {
		return inv == null ? 0 : inv.slots().stream().filter(s -> s.count() > 0).count();
	}

	@Override
	protected String state(EntityDetail d) {
		EntityDetail.Inventory inv = d.inventory(Layout.ROLE_MAIN);
		long used = used(inv);
		return inv == null ? "" : used == 0 ? "Empty" : used == inv.slots().size() ? "Full" : used + " of " + inv.slots().size() + " used";
	}

	@Override
	protected int stateColor(EntityDetail d) {
		EntityDetail.Inventory inv = d.inventory(Layout.ROLE_MAIN);
		return used(inv) == 0 ? Grey.DIM : used(inv) == inv.slots().size() ? Grey.WAITS : Grey.GOES;
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		EntityDetail.Inventory inv = d.inventory(Layout.ROLE_MAIN);
		int y = inv == null ? 0 : storage(inv, 0) + 5;
		Part.LogisticChest c = d.part(Part.LOGISTIC_CHEST);

		if (c == null) {
			return;
		}

		switch (c.mode()) {
		case Part.LogisticChest.REQUESTER, Part.LogisticChest.BUFFER -> requests(ui, d, p, c, y);
		case Part.LogisticChest.STORAGE -> kept(ui, p, c, y);
		default -> ui.text(0, y, c.mode() == 0 ? "Robots take everything away" : "Robots take what is asked for", Grey.DIM);
		}
	}

	/** The one item a storage chest may be kept for. */
	private void kept(Ui ui, Protos p, Part.LogisticChest c, int y) {
		int item = c.filterItem();
		boolean any = c.filterQuality() == 255;
		String name = Icons.itemName(p, item, p.baseQuality);
		ui.icon(0, y, item < 0 ? Icons.ADD : Icons.item(p, item, any ? p.baseQuality : c.filterQuality()), null,
				Ui.tip("Storage filter", item < 0 ? "Robots put here what has no other place" : "Robots bring only " + name, "Click to choose, right-click to clear"), b -> {
					if (b == 1) {
						push(Action.setStorageFilter(this.menu.entity, -1, 255));
					} else {
						ui.open(Picker.item(p, "Anything", (to, q) -> push(Action.setStorageFilter(this.menu.entity, to, to < 0 ? 255 : q))));
					}
				});
		ui.fit(23, y + 5, INNER - 23, item < 0 ? "Kept for anything" : "Kept for " + name, Grey.TEXT);

		if (item >= 0) {
			ui.toggle(0, y + 22, 120, "Of any quality", any, "", () -> push(Action.setStorageFilter(this.menu.entity, item, any ? p.baseQuality : 255)));
		}
	}

	// ---- requests ----

	private void sections(Consumer<List<Requests.Section>> how) {
		change(Part.LOGISTIC_CHEST, c -> Action.setRequests(this.menu.entity, c.sections()), c -> how.accept(c.sections()));
	}

	private void rules(Consumer<Requests.Rules> how) {
		change(Part.LOGISTIC_CHEST, c -> Action.setRequestRules(this.menu.entity, c.rules()), c -> how.accept(c.rules()));
	}

	private void requests(Ui ui, EntityDetail d, Protos p, Part.LogisticChest c, int y) {
		for (int s = 0; s < c.sections().size(); s++) {
			y = section(ui, p, c.sections().get(s), s, y);
		}

		ui.button(0, y, 90, "Add a section", "", () -> sections(list -> list.add(new Requests.Section())));
		y += 19;
		Requests.Rules r = c.rules();
		ui.toggle(0, y, 88, "From buffers", r.fromBuffers, "Buffer chests may serve it", () -> rules(k -> k.fromBuffers = !k.fromBuffers));
		ui.toggle(90, y, 90, "Exact counts", r.exact, "Never bring more than asked for to fill a robot", () -> rules(k -> k.exact = !k.exact));
		ui.toggle(0, y + 14, INNER, "Trash what is not asked for", r.trashUnrequested, "Robots take it away", () -> rules(k -> k.trashUnrequested = !k.trashUnrequested));
		blocks(held(d, Layout.ROLE_TRASH), y + 30);
	}

	/** Its heading, and a place for each thing it asks for and one more. */
	private int section(Ui ui, Protos p, Requests.Section section, int s, int y) {
		ui.toggle(0, y + 2, 13, "Section " + (s + 1), section.active, section.active ? "In force; click to suspend it" : "Suspended",
				() -> sections(list -> list.get(s).active = !list.get(s).active));
		ui.field("group " + s, 15, y, 96, section.group, 60, "Group: sections of one name share their requests", v -> sections(list -> list.get(s).group = v.strip()));

		if (section.group.isEmpty()) {
			ui.text(19, y + 3, "Requests", 0xFF8B8B8B);
		}

		ui.text(115, y + 3, "x", Grey.DIM);
		ui.field("times " + s, 123, y, 40, times(section.multiplier), 8, "Multiplies every count", v -> {
			Integer m = times(v);

			if (m != null) {
				sections(list -> list.get(s).multiplier = m);
			}
		});
		ui.remove(INNER - 14, y, "Remove section " + (s + 1), () -> sections(list -> list.remove(s)));
		y += 16;
		int n = section.filters.size();

		for (int i = 0; i < n; i++) {
			int k = i;
			Requests.Filter r = section.filters.get(k);
			ui.icon(k % COLUMNS * 18, y + k / COLUMNS * 18, Icons.item(p, r.item, r.quality), count(Integer.toUnsignedLong(r.min)),
					Ui.tip(Icons.itemName(p, r.item, r.quality), asks(r), "Click to change, right-click to remove"), b -> {
						if (b == 1) {
							sections(list -> list.get(s).filters.remove(k));
						} else {
							ui.open(new Request(s, k));
						}
					});
		}

		ui.icon(n % COLUMNS * 18, y + n / COLUMNS * 18, Icons.ADD, null, Ui.tip("Request an item"), b -> ui.open(Picker.item(p, null,
				(item, q) -> sections(list -> list.get(s).filters.add(new Requests.Filter(item, q, p.item(item).stackSize(), Requests.NO_MAX))))));
		return y + (n / COLUMNS + 1) * 18 + 5;
	}

	private static String asks(Requests.Filter r) {
		return String.format(Locale.ROOT, "At least %,d", Integer.toUnsignedLong(r.min))
				+ (r.max == Requests.NO_MAX ? "" : String.format(Locale.ROOT, ", at most %,d", Integer.toUnsignedLong(r.max)));
	}

	/** One request, over the screen. */
	private final class Request implements Ui.Overlay {
		private static final int W = 168;
		private static final int H = 84;
		private final int section;
		private final int at;
		private int left;
		private int top;

		Request(int section, int at) {
			this.section = section;
			this.at = at;
		}

		@Override
		public boolean covers(double x, double y) {
			return x >= this.left && x < this.left + W && y >= this.top && y < this.top + H;
		}

		private void set(Consumer<Requests.Filter> how) {
			sections(list -> how.accept(list.get(this.section).filters.get(this.at)));
		}

		@Override
		public void build(Ui ui, Protos p) {
			Part.LogisticChest c = ChestScreen.this.detail.part(Part.LOGISTIC_CHEST);

			if (c == null || this.section >= c.sections().size() || this.at >= c.sections().get(this.section).filters.size()) {
				ui.close();
				return;
			}

			Requests.Filter f = c.sections().get(this.section).filters.get(this.at);
			String key = this.section + "." + this.at;
			this.left = (ui.screenWide - W) / 2;
			this.top = (ui.screenHigh - H) / 2;
			int x = this.left + 8;
			int y = this.top;
			ui.add(this.left, y, W, H, "", (g, px, py, hot) -> Grey.panel(g, px, py, W, H), null, List.of());
			ui.icon(x, y + 7, Icons.item(p, f.item, f.quality), null, Ui.tip("Another item"), b -> ui.open(Picker.item(p, null, (item, q) -> set(o -> {
				o.item = item;
				o.quality = q;
			}))));
			ui.fit(x + 23, y + 12, W - 58, Icons.itemName(p, f.item, f.quality), Grey.TEXT);
			ui.remove(this.left + W - 22, y + 7, "Close", ui::close);
			ui.text(x, y + 33, "At least", Grey.DIM);
			ui.number("min " + key, x + 50, y + 30, 60, Integer.toUnsignedLong(f.min), 0, 0xFFFFFFFEL, "At least this many", v -> set(o -> o.min = (int) v));
			ui.text(x, y + 49, "At most", Grey.DIM);
			ui.field("max " + key, x + 50, y + 46, 60, f.max == Requests.NO_MAX ? "" : Integer.toUnsignedString(f.max), 12, "More than this is trash; empty for no limit", v -> {
				Long m = v.isBlank() ? Long.valueOf(0xFFFFFFFFL) : Ui.parse(v);

				if (m != null) {
					set(o -> o.max = (int) Math.clamp(m, 0, 0xFFFFFFFFL));
				}
			});
			ui.button(x, y + 63, 70, "Remove", "Stop requesting it", () -> {
				ui.close();
				sections(list -> list.get(this.section).filters.remove(this.at));
			});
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
