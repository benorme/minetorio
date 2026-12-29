package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Requests;
import dev.throughput.nat.Schedule;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.List;
import java.util.Locale;
import java.util.function.Consumer;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.Items;
import org.jspecify.annotations.Nullable;

/** All of a chest's places, and below them what robots may bring to it or take. */
final class ChestScreen extends SimScreen {
	ChestScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected List<Page> pages(EntityDetail d, Protos p) {
		Page hub = new Page("Contents", Icons.NONE, false, this::main);
		return d.has(Part.SHIP) ? List.of(hub, new Page("Orders", Icons.own(Items.CLOCK), true, this::orders)) : List.of(hub);
	}

	@Override
	protected List<Tool> tools(EntityDetail d) {
		Part.Dock dock = d.part(Part.DOCK);
		Protos p = protos();
		Tool sort = sort(d, Layout.ROLE_MAIN, Layout.ROLE_TRASH);
		List<EntityDetail.Slot> held = d.inventory(Layout.ROLE_MAIN) == null ? List.of() : d.inventory(Layout.ROLE_MAIN).slots();

		if (p == null || dock == null || !dock.pad() || held.stream().allMatch(s -> s.count() == 0)) {
			return List.of(sort);
		}

		return List.of(sort, new Tool("Drop to " + Icons.place(p, dock.place()), Icons.own(Items.DROPPER), () -> this.ui.open(Picker.held(p, "Drop what?", held, this::drop))));
	}

	/** How many go down. A pod takes some stacks, and the core knows how many. */
	private void drop(int item, int quality) {
		int stack = protos().items.get(item).stackSize();
		List<String> names = stack == 1 ? List.of("As many as a pod takes", "One") : List.of("As many as a pod takes", "A stack of " + stack, "One");
		this.ui.open(Picker.name("How many?", names, null, n -> push(Action.dropCargo(this.menu.entity, -1, item, quality,
				n.equals("One") ? 1 : n.equals(names.getFirst()) ? Integer.MAX_VALUE : stack))));
	}

	// ---- the orders of the platform it is the hub of ----

	private Part.@Nullable Ship ship() {
		return this.detail == null ? null : this.detail.part(Part.SHIP);
	}

	private final OrdersPage orders = new OrdersPage() {
		@Override
		Schedule now() {
			return ship() == null ? new Schedule() : ship().schedule();
		}

		@Override
		int current() {
			return ship() == null ? 0 : ship().current();
		}

		@Override
		void change(Consumer<Orders> how) {
			edit(Part.SHIP, s -> Action.setPlatformSchedule(s.id(), s.schedule(), s.current()), s -> {
				Orders o = new Orders(s.schedule(), s.current());
				how.accept(o);
				return Action.setPlatformSchedule(s.id(), o.schedule, o.current);
			});
		}

		@Override
		void go(int stop) {
			push(Action.sendPlatform(ship().id(), now().stops.get(stop).place));
		}

		@Override
		String title(Protos p, Schedule.Stop s) {
			return Icons.place(p, s.place);
		}

		@Override
		Picker choose(Protos p, Consumer<Schedule.Stop> then) {
			return Picker.place(p, null, to -> {
				Schedule.Stop s = new Schedule.Stop("");
				s.place = to;
				then.accept(s);
			});
		}

		@Override
		boolean knows(Schedule.Kind kind) {
			return kind.platform >= 0;
		}
	};

	private void orders(Ui ui, EntityDetail d, Protos p) {
		Part.Ship s = d.part(Part.SHIP);
		String where = s.place() >= 0 ? "At " + Icons.place(p, s.place())
				: String.format(Locale.ROOT, "%.0f%% of the way to %s, %.0f km/s", s.done() / 42949672.96, Icons.place(p, s.ahead()), Math.abs(s.speed()) / 4294967296.0 * 60);
		this.orders.build(ui, p, s.name(), where, s.paused() ? "Paused" : "Automatic",
				s.paused() ? "Follow the orders" : "Stay where it is", () -> push(Action.setPlatformPaused(s.id(), !s.paused())));
	}

	// ---- what it holds ----

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		EntityDetail.Inventory inv = d.inventory(Layout.ROLE_MAIN);
		int y = inv == null ? 0 : storage(inv, 0) + 5;
		Part.LogisticChest c = d.part(Part.LOGISTIC_CHEST);
		Part.Dock dock = d.part(Part.DOCK);

		if (dock != null) {
			dock(ui, d, p, dock, y);
			return;
		} else if (c == null) {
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

	/** Of a hub or landing pad: what it asks for, and what has come and waits for room. */
	private void dock(Ui ui, EntityDetail d, Protos p, Part.Dock dock, int y) {
		y = blocks(held(d, Layout.ROLE_TRASH), y);

		if (!dock.waiting().isEmpty()) {
			ui.text(0, y, "Arrived, but there is no room", Grey.AMBER);
			y += 11;

			for (int i = 0; i < dock.waiting().size(); i++) {
				Requests.Filter w = dock.waiting().get(i);
				ui.icon(i % COLUMNS * 18, y + i / COLUMNS * 18, Icons.item(p, w.item, w.quality), count(Integer.toUnsignedLong(w.min)), Ui.tip(Icons.itemName(p, w.item, w.quality)), null);
			}

			y += (dock.waiting().size() - 1) / COLUMNS * 18 + 23;
		}

		if (dock.hub() && dock.place() >= 0 && !dock.pad()) {
			ui.fit(0, y, INNER, "To drop goods, build a landing pad below", Grey.DIM);
			y += 13;
		}

		ui.text(0, y, dock.hub() ? "Asks places and platforms for" : "Asks platforms above for", Grey.DIM);
		new Wanted(dock.hub() ? Wanted.HUB : Wanted.PAD, () -> {
			Part.Dock now = this.detail == null ? null : this.detail.part(Part.DOCK);
			return now == null ? List.of() : now.sections();
		}, how -> change(Part.DOCK, o -> Action.setSpaceRequests(this.menu.entity, o.sections()), o -> how.accept(o.sections()))).list(ui, p, y + 11);
	}

	// ---- requests ----

	/** What it asks for, section by section. */
	private final Wanted wanted = new Wanted(Wanted.CHEST, () -> {
		Part.LogisticChest c = this.detail == null ? null : this.detail.part(Part.LOGISTIC_CHEST);
		return c == null ? List.of() : c.sections();
	}, how -> change(Part.LOGISTIC_CHEST, c -> Action.setRequests(this.menu.entity, c.sections()), c -> how.accept(c.sections())));

	private void rules(Consumer<Requests.Rules> how) {
		change(Part.LOGISTIC_CHEST, c -> Action.setRequestRules(this.menu.entity, c.rules()), c -> how.accept(c.rules()));
	}

	private void requests(Ui ui, EntityDetail d, Protos p, Part.LogisticChest c, int y) {
		y = this.wanted.list(ui, p, y);
		Requests.Rules r = c.rules();
		ui.toggle(0, y, 88, "From buffers", r.fromBuffers, "Buffer chests may serve it", () -> rules(k -> k.fromBuffers = !k.fromBuffers));
		ui.toggle(90, y, 90, "Exact counts", r.exact, "Never bring more than asked for to fill a robot", () -> rules(k -> k.exact = !k.exact));
		ui.toggle(0, y + 14, INNER, "Trash what is not asked for", r.trashUnrequested, "Robots take it away", () -> rules(k -> k.trashUnrequested = !k.trashUnrequested));
		blocks(held(d, Layout.ROLE_TRASH), y + 30);
	}
}
