package dev.throughput.sim;

import dev.throughput.Throughput;
import dev.throughput.bar.Rows;
import dev.throughput.bar.Toolbar;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import dev.throughput.world.Surfaces;
import java.util.HashMap;
import java.util.Map;
import java.util.function.Supplier;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;

/** Moves sim items in and out of Minecraft inventories. Server thread. */
final class PlayerPurse implements Ledger.Purse {
	private final PlayerIds players;
	private final Supplier<Protos> protos;

	PlayerPurse(PlayerIds players, Supplier<Protos> protos) {
		this.players = players;
		this.protos = protos;
	}

	/** What a Minecraft stack is to the core, or null if it is nothing to it. */
	Ledger.Stack read(ItemStack stack) {
		String name = Exchange.name(stack);
		int item = name == null ? -1 : this.protos.get().itemId(name);
		int quality = this.protos.get().qualityId(stack.get(Throughput.SIM_QUALITY));
		return item < 0 || quality < 0 ? null : new Ledger.Stack(item, quality, stack.getCount());
	}

	private int take(ItemStack from, int item, int quality, int max) {
		Ledger.Stack s = read(from);

		if (max <= 0 || s == null || s.item() != item || s.quality() != quality) {
			return 0;
		}

		int n = Math.min(max, s.count());
		from.shrink(n);
		return n;
	}

	/** All a player carries that the factory knows, of the usual quality, by item. */
	Map<Integer, Integer> stock(ServerPlayer player) {
		Map<Integer, Integer> out = new HashMap<>();
		Inventory inventory = player.getInventory();

		for (int i = 0; i < inventory.getContainerSize(); i++) {
			Ledger.Stack s = read(inventory.getItem(i));

			if (s != null && s.quality() == this.protos.get().baseQuality) {
				out.merge(s.item(), s.count(), Integer::sum);
			}
		}

		return out;
	}

	/** Removes up to {@code max} items and says how many there were. */
	int take(ServerPlayer player, int item, int quality, int max, boolean fromCursor) {
		if (fromCursor) {
			return player.containerMenu instanceof SimMenu ? take(player.containerMenu.getCarried(), item, quality, max) : 0;
		}

		Inventory inventory = player.getInventory();
		int had = 0;

		for (int s = 0; s < Rows.WIDE; s++) {
			Ledger.Stack there = read(inventory.getItem(s));
			had |= there != null && there.item() == item && there.quality() == quality ? 1 << s : 0;
		}

		// What is in hand goes first: it is what the player means.
		int n = take(inventory.getSelectedItem(), item, quality, max);

		for (int i = 0; i < inventory.getContainerSize() && n < max; i++) {
			n += take(inventory.getItem(i), item, quality, max - n);
		}

		for (int s = 0; s < Rows.WIDE; s++) {
			if ((had >> s & 1) == 1 && inventory.getItem(s).isEmpty()) {
				Toolbar.used(player, s, Throughput.stack(this.protos.get(), item, quality, 1));
			}
		}

		inventory.setChanged();
		return n;
	}

	@Override
	public boolean give(int id, Ledger.Stack stack, boolean toCursor) {
		ServerPlayer player = this.players.player(id);
		Protos p = this.protos.get();
		Protos.ItemProto item = p.item(stack.item());

		// What the dead are given is lost with them; it is owed until they stand again.
		if (player == null || player.isDeadOrDying()) {
			return false;
		}

		if (item == null) {
			Throughput.LOG.error("The core gave away an item it does not know: {}", stack);
			return true;
		}

		int left = stack.count();
		// In Minecraft's own worlds a plate in the hand is an ingot. Those of the factory's own have it as the factory does.
		Item minecraft = stack.quality() == p.baseQuality && Surfaces.of(player.level()) < 0 ? Exchange.minecraft(item.name()) : null;
		ItemStack one = minecraft != null ? new ItemStack(minecraft) : Throughput.stack(p, stack.item(), stack.quality(), 1);

		if (toCursor && player.containerMenu instanceof SimMenu menu) {
			ItemStack carried = menu.getCarried();

			if (carried.isEmpty() || ItemStack.isSameItemSameComponents(carried, one)) {
				int n = Math.min(left, one.getMaxStackSize() - carried.getCount());

				if (n > 0) {
					menu.setCarried(one.copyWithCount(carried.getCount() + n));
					left -= n;
				}
			}
		}

		Throughput.give(player, one, left);
		return true;
	}
}
