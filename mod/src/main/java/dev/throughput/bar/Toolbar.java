package dev.throughput.bar;

import dev.throughput.Throughput;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import net.fabricmc.fabric.api.attachment.v1.AttachmentRegistry;
import net.fabricmc.fabric.api.attachment.v1.AttachmentType;
import net.fabricmc.fabric.api.entity.event.v1.ServerLivingEntityEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ItemStackTemplate;
import org.jspecify.annotations.Nullable;

/**
 * Changes a player's toolbar: the server moves what they carry and keeps the {@link Rows}, the client only asks. Nothing here
 * makes or takes away a thing, but in Creative, where a row brings what is missing.
 */
@SuppressWarnings("UnstableApiUsage")
public final class Toolbar {
	/** The other row, {@code at} times: with two shown they change places, or else it is the next one. */
	public static final int OTHER = 0;
	/** So many rows on, or back. */
	public static final int STEP = 1;
	/** Row {@code at}. */
	public static final int ROW = 2;
	/** Shows row {@code at} over the one in hand, -1 for none. */
	public static final int ABOVE = 3;
	/** Place {@code at} of all ninety is for {@code thing}, or for nothing. */
	public static final int SET = 4;
	/** Slot {@code at} of the row in hand is for what is in it, or, if it is already for something, for nothing. */
	public static final int KEEP = 5;

	public record Ask(int what, int at, Optional<ItemStackTemplate> thing) implements CustomPacketPayload {
		public static final Type<Ask> TYPE = new Type<>(Throughput.id("toolbar"));
		public static final StreamCodec<RegistryFriendlyByteBuf, Ask> CODEC = StreamCodec.composite(ByteBufCodecs.VAR_INT, Ask::what, ByteBufCodecs.VAR_INT, Ask::at,
				ByteBufCodecs.optional(ItemStackTemplate.STREAM_CODEC), Ask::thing, Ask::new);

		@Override
		public Type<Ask> type() {
			return TYPE;
		}
	}

	/** The slot a player had in hand a tick ago. */
	private static final AttachmentType<Integer> HELD = AttachmentRegistry.create(Throughput.id("held_slot"));
	private static final Bag.Wish<ItemStack> EMPTY = s -> s.isEmpty() ? Bag.SAME : Bag.NO;

	private Toolbar() {
	}

	public static void register() {
		PayloadTypeRegistry.serverboundPlay().register(Ask.TYPE, Ask.CODEC);
		ServerPlayNetworking.registerGlobalReceiver(Ask.TYPE, (ask, context) -> handle(ask, context.player()));
		ServerTickEvents.END_SERVER_TICK.register(server -> server.getPlayerList().getPlayers().forEach(Toolbar::tick));
		// The things drop, the pictures of the factory's stay.
		ServerLivingEntityEvents.ALLOW_DEATH.register((entity, source, amount) -> {
			if (entity instanceof ServerPlayer player) {
				Rows rows = of(player);

				for (int s = 0; s < Rows.WIDE; s++) {
					rows = usedUp(player, rows, s, player.getInventory().getItem(s));
				}

				put(player, rows);
			}

			return true;
		});
	}

	/** Either side; on the client only the player's own are known. */
	public static Rows of(Player player) {
		return player.getAttachedOrElse(Rows.TYPE, Rows.NONE);
	}

	private static void put(ServerPlayer player, Rows rows) {
		if (!rows.equals(of(player))) {
			player.setAttached(Rows.TYPE, rows);
		}
	}

	private static Rows.Place place(ServerPlayer player, int at, ItemStack stack, boolean set) {
		return Rows.Place.of(at, ItemStackTemplate.fromNonEmptyStack(stack), set, player.registryAccess());
	}

	private static List<Bag.@Nullable Wish<ItemStack>> wishes(List<Rows.@Nullable Place> places) {
		List<Bag.@Nullable Wish<ItemStack>> out = new ArrayList<>();
		places.forEach(p -> out.add(p == null ? null : p::fit));
		return out;
	}

	private static void moved(ServerPlayer player) {
		player.getInventory().setChanged();
		player.containerMenu.broadcastChanges();
	}

	// ---- what the player asks for ----

	/** Whatever comes, and whenever. Server thread. */
	public static void handle(Ask ask, ServerPlayer player) {
		// Of the dead nothing is left to move.
		if (player.isSpectator() || player.isDeadOrDying()) {
			return;
		}

		Rows rows = of(player);

		switch (ask.what) {
		case OTHER -> turn(player, rows, rows.above() < 0 ? rows.hand() + ask.at : (ask.at & 1) == 1 ? rows.above() : rows.hand());
		case STEP -> turn(player, rows, rows.hand() + ask.at);
		case ROW -> turn(player, rows, ask.at);
		case ABOVE -> put(player, rows.over(ask.at));
		case SET -> {
			if (ask.at >= 0 && ask.at < Rows.WIDE * Rows.COUNT) {
				set(player, rows, ask.at, ask.thing.orElse(null));
			}
		}
		case KEEP -> {
			if (ask.at >= 0 && ask.at < Rows.WIDE) {
				ItemStack there = player.getInventory().getItem(ask.at);
				Rows.Place was = rows.place(rows.hand(), ask.at);
				// With something else in a set slot, it is for that from now on.
				boolean off = there.isEmpty() || was != null && was.set() && was.takes(there);
				set(player, rows, rows.hand() * Rows.WIDE + ask.at, off ? null : ItemStackTemplate.fromNonEmptyStack(there));
			}
		}
		default -> {
		}
		}
	}

	private static void set(ServerPlayer player, Rows rows, int at, @Nullable ItemStackTemplate thing) {
		if (thing == null) {
			put(player, rows.without(at));
			return;
		}

		// It is drawn, and in Creative made: only of something the game could make.
		if (thing.create().isEmpty()) {
			return;
		}

		rows = rows.with(Rows.Place.of(at, thing, true, player.registryAccess()));
		put(player, rows);

		if (at / Rows.WIDE == rows.hand()) {
			List<ItemStack> bag = player.getInventory().getNonEquipmentItems();
			List<Rows.@Nullable Place> places = rows.row(rows.hand());
			int slot = at % Rows.WIDE;

			// The player has said so: what lies there goes, even out of their hand.
			if (!places.get(slot).takes(bag.get(slot)) && !Bag.bring(bag, wishes(places), slot, 0) && !bag.get(slot).isEmpty()) {
				Bag.away(bag, EMPTY, wishes(places), slot);
			}

			moved(player);
		}
	}

	private static void turn(ServerPlayer player, Rows rows, int to) {
		to = Math.floorMod(to, Rows.COUNT);

		if (to == rows.hand()) {
			return;
		}

		Inventory inventory = player.getInventory();
		List<ItemStack> bag = inventory.getNonEquipmentItems();
		ItemStack held = inventory.getSelectedItem();
		List<Rows.Place> left = new ArrayList<>();

		for (int s = 0; s < Rows.WIDE; s++) {
			Rows.Place was = rows.place(rows.hand(), s);
			ItemStack there = bag.get(s);

			// What only found no room elsewhere is not of this row.
			if (!there.isEmpty() && (was == null || !was.set()) && (rows.stuck() >> s & 1) == 0) {
				was = place(player, rows.hand() * Rows.WIDE + s, there, false);
				rows = rows.with(was);
			}

			if (was != null && was.mark() == 0) {
				left.add(was);
			}
		}

		boolean creative = player.hasInfiniteMaterials();

		// The bag would soon be full of what every row brings.
		for (int s = 0; creative && s < Rows.WIDE; s++) {
			ItemStack there = bag.get(s);

			if (again(left, there) && bag.subList(Rows.WIDE, bag.size()).stream().anyMatch(i -> ItemStack.isSameItemSameComponents(i, there))) {
				bag.set(s, ItemStack.EMPTY);
			}
		}

		rows = rows.take(to);
		List<Rows.@Nullable Place> places = rows.row(to);
		int stuck = Bag.lay(bag, EMPTY, wishes(places));

		for (int s = 0; s < Rows.WIDE; s++) {
			Rows.Place p = places.get(s);

			if (creative && (stuck >> s & 1) == 1 && again(left, bag.get(s))) {
				bag.set(s, ItemStack.EMPTY);
				stuck &= ~(1 << s);
			}

			if (creative && p != null && p.mark() == 0 && bag.get(s).isEmpty()) {
				bag.set(s, p.thing().create());
			}

			if (p != null && !p.set() && p.takes(bag.get(s))) {
				rows = rows.without(p.at());
			}
		}

		if (inventory.getSelectedItem() != held && player.isUsingItem() && player.getUsedItemHand() == InteractionHand.MAIN_HAND) {
			player.stopUsingItem();
		}

		put(player, rows.stuck(stuck));
		moved(player);
	}

	/** Whether one of these places makes the very same again. */
	private static boolean again(List<Rows.Place> places, ItemStack stack) {
		return !stack.isEmpty() && places.stream().anyMatch(p -> ItemStack.isSameItemSameComponents(p.thing().create(), stack));
	}

	// ---- what happens by itself ----

	private static void tick(ServerPlayer player) {
		Rows rows = of(player);
		int hand = player.getInventory().getSelectedSlot();
		Integer before = player.getAttached(HELD);

		if (before == null || before != hand) {
			player.setAttached(HELD, hand);
		}

		if (rows.places().isEmpty() && rows.stuck() == 0 || player.isSpectator() || player.isDeadOrDying()) {
			return;
		}

		List<ItemStack> bag = player.getInventory().getNonEquipmentItems();
		List<Rows.@Nullable Place> places = rows.row(rows.hand());
		boolean waits = false;
		boolean free = player.containerMenu.getCarried().isEmpty();
		int stuck = rows.stuck();

		for (int s = 0; s < Rows.WIDE; s++) {
			ItemStack there = bag.get(s);
			Rows.Place p = places.get(s);
			stuck &= there.isEmpty() ? ~(1 << s) : -1;

			if (p == null) {
				continue;
			}

			if (!p.set() && !there.isEmpty()) {
				// It is back, or the player has put something else there.
				rows = rows.without(p.at());
			} else if (!p.takes(there)) {
				waits = true;
			}
		}

		if (waits && free) {
			List<Bag.@Nullable Wish<ItemStack>> wishes = wishes(rows.row(rows.hand()));
			List<ItemStack> was = List.copyOf(bag.subList(0, Rows.WIDE));
			Bag.fill(bag, EMPTY, wishes, hand);

			if (before != null && before != hand && wishes.get(hand) != null && bag.get(hand).isEmpty()) {
				Bag.fetch(bag, wishes, hand);
			}

			for (int s = 0; s < Rows.WIDE; s++) {
				Rows.Place p = places.get(s);

				if (player.hasInfiniteMaterials() && p != null && p.mark() == 0 && bag.get(s).isEmpty()) {
					bag.set(s, p.thing().create());
				}

				if (p != null && !p.set() && !bag.get(s).isEmpty()) {
					rows = rows.without(p.at());
				}
			}

			for (int s = 0; s < Rows.WIDE; s++) {
				if (bag.get(s) != was.get(s)) {
					moved(player);
					break;
				}
			}
		}

		if (stuck != rows.stuck()) {
			rows = rows.stuck(stuck);
		}

		put(player, rows);
	}

	/** One of the factory's was used up out of a slot of the bar: the next stack takes its place, or its picture. Server thread. */
	public static void used(ServerPlayer player, int slot, ItemStack one) {
		Inventory inventory = player.getInventory();
		List<ItemStack> bag = inventory.getNonEquipmentItems();
		Rows rows = usedUp(player, of(player), slot, one);

		if (Bag.bring(bag, wishes(rows.row(rows.hand())), slot, Rows.WIDE)) {
			Rows.Place p = rows.place(rows.hand(), slot);
			rows = p.set() ? rows : rows.without(p.at());
		}

		put(player, rows);
	}

	private static Rows usedUp(ServerPlayer player, Rows rows, int slot, ItemStack one) {
		Rows.Place p = rows.place(rows.hand(), slot);
		return !one.is(Throughput.ITEM) || p != null && p.set() ? rows : rows.with(place(player, rows.hand() * Rows.WIDE + slot, one, false));
	}

	/** Called when the player has moved things about by hand: a set slot is now for what they put there. Server thread. */
	public static void byHand(ServerPlayer player, List<ItemStack> before) {
		Rows rows = of(player);

		if (rows.equals(Rows.NONE)) {
			return;
		}

		int stuck = rows.stuck();

		for (int s = 0; s < Rows.WIDE; s++) {
			ItemStack now = player.getInventory().getItem(s);

			if (ItemStack.isSameItemSameComponents(now, before.get(s))) {
				continue;
			}

			stuck &= ~(1 << s);
			Rows.Place p = rows.place(rows.hand(), s);

			if (p != null && p.set() && !now.isEmpty() && !p.takes(now)) {
				rows = rows.with(place(player, p.at(), now, true));
			}
		}

		put(player, stuck == rows.stuck() ? rows : rows.stuck(stuck));
	}

	/** What lies in the bar, to compare with later; empty if this player has no rows. */
	public static List<ItemStack> bar(ServerPlayer player) {
		return of(player).equals(Rows.NONE) ? List.of() : player.getInventory().getNonEquipmentItems().subList(0, Rows.WIDE).stream().map(ItemStack::copy).toList();
	}

	// ---- where the game puts things; both sides, so that a click looks the same before and after the server has answered ----

	/** The empty slot of the bar that waits for this, or -1. */
	public static int waiting(Inventory inventory, ItemStack stack) {
		Rows rows = stack.isEmpty() ? Rows.NONE : of(inventory.player);

		for (Rows.Place p : rows.places()) {
			if (p.row() == rows.hand() && inventory.getItem(p.slot()).isEmpty() && p.takes(stack)) {
				return p.slot();
			}
		}

		return -1;
	}

	/** Whether an empty slot of the bar waits for something, but not for this. */
	public static boolean waitsForOther(Inventory inventory, int slot, ItemStack stack) {
		Rows rows = slot < 0 || slot >= Rows.WIDE ? Rows.NONE : of(inventory.player);
		Rows.Place p = rows.places().isEmpty() ? null : rows.place(rows.hand(), slot);
		return p != null && inventory.getItem(slot).isEmpty() && !p.takes(stack);
	}

	/** An empty place that waits for nothing else, or {@code own} if there is none. */
	public static int free(Inventory inventory, ItemStack stack, int own) {
		if (own >= 0 && waitsForOther(inventory, own, stack)) {
			List<ItemStack> bag = inventory.getNonEquipmentItems();

			for (int i = 0; i < bag.size(); i++) {
				if (bag.get(i).isEmpty() && !waitsForOther(inventory, i, stack)) {
					return i;
				}
			}
		}

		return own;
	}

	/** The slot to pick something into: the one that waits for it, or else no other's as long as there is one. */
	public static int pick(Inventory inventory, ItemStack stack, int own) {
		int slot = pickInto(inventory, stack, own);

		if (inventory.player instanceof ServerPlayer player) {
			// What only lay there makes room for what the player wants in this row.
			Rows rows = of(player);
			put(player, rows.stuck(rows.stuck() & ~(1 << slot)));
		}

		return slot;
	}

	private static int pickInto(Inventory inventory, ItemStack stack, int own) {
		int waiting = waiting(inventory, stack);

		if (waiting >= 0) {
			return waiting;
		}

		if (waitsForOther(inventory, own, stack)) {
			for (int k = 0; k < Rows.WIDE; k++) {
				int s = (inventory.getSelectedSlot() + k) % Rows.WIDE;

				if (inventory.getItem(s).isEmpty() && !waitsForOther(inventory, s, stack)) {
					return s;
				}
			}
		}

		return own;
	}

	/** The player whose bar this slot is of, if it is one, and has rows; else null. */
	public static @Nullable Inventory bar(Slot slot) {
		return slot.container instanceof Inventory i && slot.getContainerSlot() < Rows.WIDE && !of(i.player).places().isEmpty() ? i : null;
	}
}
