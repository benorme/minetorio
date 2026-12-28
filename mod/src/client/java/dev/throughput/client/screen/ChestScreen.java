package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Requests;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.function.Consumer;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import org.jspecify.annotations.Nullable;

/** All of a chest's slots and their limit, and what robots may bring to it. */
final class ChestScreen extends SimScreen {
	ChestScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected List<Page> pages(EntityDetail d, Protos p) {
		List<Page> out = new ArrayList<>();
		out.add(new Page("Contents", false, this::main));
		Part.LogisticChest c = d.part(Part.LOGISTIC_CHEST);

		if (c != null) {
			boolean asks = c.mode() == Part.LogisticChest.REQUESTER || c.mode() == Part.LogisticChest.BUFFER;
			out.add(asks ? new Page("Requests", true, this::requests) : new Page("Robots", false, this::robots));
		}

		return out;
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		EntityDetail.Inventory inv = d.inventory(Layout.ROLE_MAIN);
		EntityDetail.Inventory trash = d.inventory(Layout.ROLE_TRASH);

		if (inv != null) {
			storage(ui, inv, TOP, trash != null && !trash.slots().isEmpty() ? 3 : 4);
		}

		if (trash != null && !trash.slots().isEmpty()) {
			ui.text(LEFT, TOP + 84, roleName(Layout.ROLE_TRASH), Style.DIM);
			grid(trash, LEFT + INNER - 6 * 18, TOP + 79, 6, 0, 1);
		}
	}

	/** Slots with the limit past which machines may not fill them. Shared with wagons. */
	void storage(Ui ui, EntityDetail.Inventory inv, int y, int rows) {
		int n = inv.slots().size();
		ui.right(LEFT + INNER, 8, inv.slots().stream().filter(s -> s.count() > 0).count() + " / " + n + " slots", Style.DIM);
		storage(this, ui, inv, y, rows);
	}

	static void storage(SimScreen screen, Ui ui, EntityDetail.Inventory inv, int y, int rows) {
		int n = inv.slots().size();
		int all = (n + 11) / 12;
		int entity = screen.getMenu().entity;
		ui.rows("slots", LEFT, y, INNER + 8, rows * 18, 18, all, (row, at) -> screen.grid(inv, LEFT, at, 12, row, 1));
		int bar = y + rows * 18 + 3;
		ui.bar(LEFT, bar, INNER, 8, n == 0 ? 0 : inv.bar() / (double) n, 0xFF8A6A2A);

		// The gauge is a row of buttons, one per slot it can stop at.
		for (int i = 0; i < Math.min(n, INNER) && inv.is(Layout.INV_SETTINGS); i++) {
			int x0 = i * INNER / n;
			int to = i + 1 == inv.bar() ? i : i + 1;
			ui.add(LEFT + x0, bar, (i + 1) * INNER / n - x0, 8, "Limit machines to " + (i + 1) + " of", (g, px, py, hot) -> {
			}, b -> push(Action.setBar(entity, Layout.ROLE_MAIN, to)), Ui.tip("Limit machines to " + (i + 1) + " of " + n + " slots"));
		}

		ui.text(LEFT, bar + 11, inv.is(Layout.INV_SETTINGS) ? "Machines may fill " + inv.bar() + " of " + n + " slots" : "Has no limit to set", Style.DIM);
	}

	// ---- robots ----

	/** Providers and storage: what they are for, and the one item storage may be kept for. */
	private void robots(Ui ui, EntityDetail d, Protos p) {
		Part.LogisticChest c = d.part(Part.LOGISTIC_CHEST);
		ui.text(LEFT, TOP, Part.LogisticChest.MODES.get(c.mode()), Style.TEXT);

		if (c.mode() != Part.LogisticChest.STORAGE) {
			ui.text(LEFT, TOP + 14, c.mode() == 0 ? "Robots take everything away from it" : "Robots take from it what is asked for", Style.DIM);
			return;
		}

		ui.text(LEFT, TOP + 14, "Robots put here what has no other place", Style.DIM);
		ui.icon(LEFT, TOP + 30, c.filterItem() < 0 ? Icons.ADD : Icons.item(p, c.filterItem(), c.filterQuality() == 255 ? p.baseQuality : c.filterQuality()), null,
				Ui.tip("Storage filter", c.filterItem() < 0 ? "Takes anything" : "Only " + Icons.itemName(p, c.filterItem(), p.baseQuality)), b -> {
					if (b == 1) {
						push(Action.setStorageFilter(this.menu.entity, -1, 255));
					} else {
						ui.open(Picker.item(p, "Anything", (item, q) -> push(Action.setStorageFilter(this.menu.entity, item, item < 0 ? 255 : q))));
					}
				});
		ui.text(LEFT + 24, TOP + 35, c.filterItem() < 0 ? "Takes anything" : "Only " + Icons.itemName(p, c.filterItem(), p.baseQuality), Style.TEXT);

		if (c.filterItem() >= 0) {
			ui.toggle(LEFT, TOP + 54, 120, "Of any quality", c.filterQuality() == 255, "",
					() -> push(Action.setStorageFilter(this.menu.entity, c.filterItem(), c.filterQuality() == 255 ? p.baseQuality : 255)));
		}
	}

	private void sections(Consumer<List<Requests.Section>> how) {
		change(Part.LOGISTIC_CHEST, c -> Action.setRequests(this.menu.entity, c.sections()), c -> how.accept(c.sections()));
	}

	private void rules(Consumer<Requests.Rules> how) {
		change(Part.LOGISTIC_CHEST, c -> Action.setRequestRules(this.menu.entity, c.rules()), c -> how.accept(c.rules()));
	}

	/** {@code filter} is -1 for a section's heading and the number of filters for the place to add one. */
	private record Line(int section, int filter) {
	}

	private void requests(Ui ui, EntityDetail d, Protos p) {
		Part.LogisticChest c = d.part(Part.LOGISTIC_CHEST);
		Requests.Rules r = c.rules();
		int y = TOP;
		ui.toggle(LEFT, y, 106, "From buffers", r.fromBuffers, "Buffer chests may serve it", () -> rules(k -> k.fromBuffers = !k.fromBuffers));
		ui.toggle(LEFT + 108, y, 106, "Exact counts", r.exact, "Never bring more than asked for to fill a robot", () -> rules(k -> k.exact = !k.exact));
		ui.toggle(LEFT, y + 12, 200, "Send away what is not requested", r.trashUnrequested, "", () -> rules(k -> k.trashUnrequested = !k.trashUnrequested));
		ui.line(LEFT, y + 25, INNER);
		List<Line> lines = new ArrayList<>();

		for (int i = 0; i < c.sections().size(); i++) {
			for (int k = -1; k <= c.sections().get(i).filters.size(); k++) {
				lines.add(new Line(i, k));
			}
		}

		lines.add(new Line(-1, -1));
		int top = y + 30;
		ui.rows("requests", LEFT, top, INNER, FULL_BOTTOM - top, 20, lines.size(), (i, at) -> line(ui, p, c.sections(), lines.get(i), at));
	}

	private void line(Ui ui, Protos p, List<Requests.Section> all, Line l, int y) {
		int s = l.section;
		int k = l.filter;

		if (s < 0) {
			ui.button(LEFT, y + 4, 90, "Add a section", "", () -> sections(list -> list.add(new Requests.Section())));
			return;
		}

		Requests.Section section = all.get(s);

		if (k < 0) {
			ui.toggle(LEFT, y + 6, 14, "Section " + (s + 1), section.active, section.active ? "In force; click to suspend it" : "Suspended",
					() -> sections(list -> list.get(s).active = !list.get(s).active));
			ui.field("group " + s, LEFT + 14, y + 4, 92, section.group, 60, "Group: sections of one name share their requests",
					v -> sections(list -> list.get(s).group = v.strip()));

			if (section.group.isEmpty()) {
				ui.text(LEFT + 18, y + 6, "No group", Style.DIM);
			}

			ui.text(LEFT + 112, y + 6, "times", Style.DIM);
			ui.field("times " + s, LEFT + 140, y + 4, 40, times(section.multiplier), 8, "Multiplies every count", v -> {
				Integer m = times(v);

				if (m != null) {
					sections(list -> list.get(s).multiplier = m);
				}
			});
			ui.button(LEFT + 192, y + 4, 14, "x", "Remove section " + (s + 1), () -> sections(list -> list.remove(s)));
		} else if (k == section.filters.size()) {
			ui.icon(LEFT + 14, y, Icons.ADD, null, Ui.tip("Request an item"),
					b -> ui.open(Picker.item(p, null, (item, q) -> sections(list -> list.get(s).filters.add(new Requests.Filter(item, q, p.item(item).stackSize(), Requests.NO_MAX))))));
		} else {
			Requests.Filter f = section.filters.get(k);
			String name = Icons.itemName(p, f.item, f.quality);
			ui.icon(LEFT + 14, y, Icons.item(p, f.item, f.quality), null, Ui.tip(name, "Click for another item"),
					b -> ui.open(Picker.item(p, null, (item, q) -> sections(list -> {
						list.get(s).filters.get(k).item = item;
						list.get(s).filters.get(k).quality = q;
					}))));
			ui.fit(LEFT + 36, y + 5, 58, name, Style.TEXT);
			ui.number("min " + s + "." + k, LEFT + 97, y + 3, 40, Integer.toUnsignedLong(f.min), 0, 0xFFFFFFFEL, "At least this many",
					v -> sections(list -> list.get(s).filters.get(k).min = (int) v));
			ui.text(LEFT + 140, y + 5, "to", Style.DIM);
			ui.field("max " + s + "." + k, LEFT + 152, y + 3, 38, f.max == Requests.NO_MAX ? "" : Integer.toUnsignedString(f.max), 12, "More than this is sent away; empty for no limit", v -> {
				Long m = v.isBlank() ? Long.valueOf(0xFFFFFFFFL) : Ui.parse(v);

				if (m != null) {
					sections(list -> list.get(s).filters.get(k).max = (int) Math.clamp(m, 0, 0xFFFFFFFFL));
				}
			});
			ui.button(LEFT + 192, y + 3, 14, "x", "Stop requesting " + name, () -> sections(list -> list.get(s).filters.remove(k)));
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
