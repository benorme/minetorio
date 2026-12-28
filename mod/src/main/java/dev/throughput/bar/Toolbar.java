package dev.throughput.bar;

import dev.throughput.Throughput;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ItemStackTemplate;
import org.jspecify.annotations.Nullable;

/**
 * Changes a player's toolbar: the server moves what they carry and keeps the {@link Rows}, the client only asks.
 * Nothing here makes or takes away a thing, but in creative, where a row brings what is missing. Server thread.
 */
@SuppressWarnings("UnstableApiUsage")
public final class Toolbar {
	/** {@code turn}: so many rows on; {@code slot}: keep that slot for what is in it, or no longer. One of the two; -1 for no slot. */
	public record Ask(int turn, int slot) implements CustomPacketPayload {
		public static final Type<Ask> TYPE = new Type<>(Throughput.id("toolbar"));
		public static final StreamCodec<RegistryFriendlyByteBuf, Ask> CODEC = StreamCodec.composite(ByteBufCodecs.VAR_INT, Ask::turn, ByteBufCodecs.VAR_INT, Ask::slot, Ask::new);

		@Override
		public Type<Ask> type() {
			return TYPE;
		}
	}

	private Toolbar() {
	}

	public static void register() {
		PayloadTypeRegistry.serverboundPlay().register(Ask.TYPE, Ask.CODEC);
		ServerPlayNetworking.registerGlobalReceiver(Ask.TYPE, (ask, context) -> handle(ask, context.player()));
		ServerTickEvents.END_SERVER_TICK.register(server -> server.getPlayerList().getPlayers().forEach(Toolbar::tidy));
	}

	static void handle(Ask ask, ServerPlayer player) {
		// Of the dead nothing is left to move.
		if (player.isSpectator() || player.isDeadOrDying()) {
			return;
		}

		Rows rows = player.getAttachedOrElse(Rows.TYPE, Rows.NONE);

		if (ask.slot >= 0 && ask.slot < Rows.WIDE) {
			player.setAttached(Rows.TYPE, keep(rows, ask.slot, player.getInventory().getItem(ask.slot)));
		} else if (Math.floorMod(ask.turn, Rows.COUNT) != 0) {
			turn(player, rows, rows.now() + ask.turn);
		}
	}

	private static Rows keep(Rows rows, int slot, ItemStack stack) {
		Rows.Place kept = rows.kept(slot);
		// With something else in it, it is that from now on.
		boolean off = kept != null && (stack.isEmpty() || kept.takes(stack));
		return off || stack.isEmpty() ? rows.with(rows.now(), slot, null, false) : rows.with(rows.now(), slot, ItemStackTemplate.fromNonEmptyStack(stack, 1), true);
	}

	private static void turn(ServerPlayer player, Rows rows, int row) {
		List<ItemStack> bag = player.getInventory().getNonEquipmentItems();

		for (int s = 0; s < Rows.WIDE; s++) {
			if (rows.kept(s) == null) {
				ItemStack there = bag.get(s);
				rows = rows.with(rows.now(), s, there.isEmpty() ? null : ItemStackTemplate.fromNonEmptyStack(there, 1), false);
			}
		}

		rows = rows.at(row);
		List<Rows.@Nullable Place> places = new ArrayList<>();

		for (int s = 0; s < Rows.WIDE; s++) {
			places.add(rows.place(rows.now(), s));
		}

		Rows.lay(bag, ItemStack::isEmpty, wishes(places));

		for (int s = 0; s < Rows.WIDE; s++) {
			if (player.hasInfiniteMaterials() && bag.get(s).isEmpty() && places.get(s) != null) {
				bag.set(s, places.get(s).thing().create());
			}
		}

		player.setAttached(Rows.TYPE, rows);
		player.getInventory().setChanged();
		player.inventoryMenu.broadcastChanges();
	}

	private static List<@Nullable Predicate<ItemStack>> wishes(List<Rows.@Nullable Place> places) {
		List<@Nullable Predicate<ItemStack>> out = new ArrayList<>();
		places.forEach(p -> out.add(p == null ? null : p::takes));
		return out;
	}

	/** Not while the player moves things about. */
	private static void tidy(ServerPlayer player) {
		Rows rows = player.getAttached(Rows.TYPE);

		if (rows == null || player.isSpectator() || player.isDeadOrDying() || player.containerMenu != player.inventoryMenu || !player.inventoryMenu.getCarried().isEmpty()) {
			return;
		}

		List<Rows.@Nullable Place> kept = new ArrayList<>();
		boolean any = false;

		for (int s = 0; s < Rows.WIDE; s++) {
			Rows.Place p = rows.kept(s);
			kept.add(p);
			any |= p != null;
		}

		if (any && Rows.tidy(player.getInventory().getNonEquipmentItems(), ItemStack::isEmpty, wishes(kept), player.getInventory().getSelectedSlot())) {
			player.getInventory().setChanged();
			player.inventoryMenu.broadcastChanges();
		}
	}
}
