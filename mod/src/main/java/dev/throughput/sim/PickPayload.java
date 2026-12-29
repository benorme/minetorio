package dev.throughput.sim;

import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Tiles;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;
import java.util.stream.IntStream;
import net.minecraft.ChatFormatting;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.chat.Component;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.network.protocol.game.ClientboundSetHeldSlotPacket;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.ItemStack;

/**
 * Asks for what builds the thing pointed at: into the hand from wherever in the bag it is, in
 * creative from nowhere, and if there is none the player is told so. {@code entity} is -1 to
 * ask for what lays the floor of a tile, or mines the ore on it; or for {@code item}, if that is not -1, which something planned is built from.
 */
public record PickPayload(int entity, int surface, int x, int z, int item, int quality) implements CustomPacketPayload {
	public static final Type<PickPayload> TYPE = new Type<>(Throughput.id("pick"));
	public static final StreamCodec<RegistryFriendlyByteBuf, PickPayload> CODEC = StreamCodec.composite(ByteBufCodecs.INT, PickPayload::entity,
			ByteBufCodecs.INT, PickPayload::surface, ByteBufCodecs.INT, PickPayload::x, ByteBufCodecs.INT, PickPayload::z,
			ByteBufCodecs.INT, PickPayload::item, ByteBufCodecs.INT, PickPayload::quality, PickPayload::new);
	/** Blocks from which one may ask. Looking gives nothing away, so it is further than one can build. */
	public static final int FAR = 64;

	/** Server thread. */
	public static void handle(PickPayload ask, ServerPlayer player) {
		SimHost host = SimHost.active();

		if (host == null || player.isSpectator()) {
			return;
		}

		if (ask.item >= 0) {
			// It names nothing but what is in the player's own bag, so it matters not where they stand.
			if (ask.item < host.protos().items.size() && !take(player, host.protos(), List.of(ask.item), ask.quality)) {
				tell(player, "You have no " + Names.of(Names.Kind.ITEM, host.protos().item(ask.item).name()).getString() + " with you");
			}

			return;
		}

		EntityDetail d = ask.entity < 0 ? null : host.entity(ask.entity);
		int surface = d == null ? ask.surface : d.surface();
		double x = d == null ? ask.x + 0.5 : d.entity().x() / 256.0;
		double z = d == null ? ask.z + 0.5 : d.entity().z() / 256.0;

		if (d == null && ask.entity >= 0 || surface < 0 || surface >= host.protos().surfaces.size() || Surfaces.dimension(surface) != player.level().dimension()
				|| Math.hypot(Scale.blocks(x) - player.getX(), Scale.blocks(z) - player.getZ()) > FAR + 8) {
			return;
		}

		Protos protos = host.protos();
		Tiles ground = d == null ? host.chunk(surface, ask.x >> 5, ask.z >> 5) : null;
		int tile = ground == null ? Layout.TILE_NONE : ground.data().tile(ask.x, ask.z);
		// A floor hides the ore under it.
		boolean floor = tile < protos.tiles.size() && protos.tiles.get(tile).item() >= 0;
		List<Integer> items = floor ? List.of(protos.tiles.get(tile).item())
				: d == null ? miners(protos, ground.ore()[ChunkData.index(ask.x, ask.z)] - 1) : builders(protos, d.entity().proto());
		int quality = d == null ? protos.baseQuality : d.entity().quality();

		if (items.isEmpty()) {
			tell(player, d == null ? "Nothing mines that" : "Nothing builds " + named(protos.entity(d.entity().proto())));
		} else if (!take(player, protos, items, quality)) {
			tell(player, "You have no " + Names.of(Names.Kind.ITEM, protos.item(items.getFirst()).name()).getString() + " with you");
		}
	}

	private static String named(Protos.EntityProto p) {
		return Names.of(Names.Kind.ENTITY, p.name()).getString();
	}

	private static void tell(ServerPlayer player, String what) {
		player.sendOverlayMessage(Component.literal(what).withStyle(ChatFormatting.GOLD));
	}

	/** Items that build an entity. Bent and raised track is laid from the plain piece. */
	static List<Integer> builders(Protos protos, int proto) {
		List<Integer> own = items(protos, i -> protos.items.get(i).places() == proto);
		Protos.EntityProto p = protos.entity(proto);

		if (!own.isEmpty() || p == null || p.entityClass() != Layout.CLASS_TRACK) {
			return own;
		}

		List<Integer> track = new ArrayList<>(items(protos, i -> {
			Protos.EntityProto built = protos.entity(protos.items.get(i).places());
			return built != null && built.entityClass() == Layout.CLASS_TRACK;
		}));
		// Of those that lay track, the plain one has the shortest piece.
		track.sort(Comparator.comparingInt(i -> protos.entity(protos.items.get(i).places()).w() * protos.entity(protos.items.get(i).places()).h()));
		return track.isEmpty() ? track : track.subList(0, 1);
	}

	/** Items that build what mines a resource, the plainest first. What wells up never ends and is drawn from under the machine alone. */
	static List<Integer> miners(Protos protos, int resource) {
		if (resource < 0 || resource >= protos.resources.size()) {
			return List.of();
		}

		boolean well = protos.resources.get(resource).infinite();
		List<Integer> drills = new ArrayList<>(items(protos, i -> {
			Protos.EntityProto p = protos.entity(protos.items.get(i).places());
			return p != null && p.entityClass() == Layout.CLASS_DRILL && p.variant() == 1 == well;
		}));
		// The common drill is three tiles wide; then the wider ones, and those that burn coal last.
		drills.sort(Comparator.comparingInt(i -> {
			int w = protos.entity(protos.items.get(i).places()).w();
			return w < 3 ? 100 - w : w;
		}));
		return drills;
	}

	private static List<Integer> items(Protos protos, Predicate<Integer> which) {
		return IntStream.range(0, protos.items.size()).boxed().filter(which).toList();
	}

	/** Puts the first of these that the player has into the hand, best of the very quality; false if there is none and none may be made. */
	private static boolean take(ServerPlayer player, Protos protos, List<Integer> items, int quality) {
		Inventory bag = player.getInventory();
		int slot = -1;

		for (int i = 0; i < items.size() && slot < 0; i++) {
			slot = find(bag, Throughput.stack(protos, items.get(i), quality, 1), true);
			slot = slot >= 0 ? slot : player.hasInfiniteMaterials() ? -1 : find(bag, Throughput.stack(protos, items.get(i), quality, 1), false);
		}

		if (slot >= 0 && Inventory.isHotbarSlot(slot)) {
			bag.setSelectedSlot(slot);
		} else if (slot >= 0) {
			bag.pickSlot(slot);
		} else if (player.hasInfiniteMaterials()) {
			bag.addAndPickItem(Throughput.stack(protos, items.getFirst(), quality, 1));
		} else {
			return false;
		}

		player.connection.send(new ClientboundSetHeldSlotPacket(bag.getSelectedSlot()));
		player.inventoryMenu.broadcastChanges();
		return true;
	}

	/** The slot in hand first, then the bar, then the bag. */
	private static int find(Inventory bag, ItemStack one, boolean exactly) {
		for (int i = -1; i < Inventory.INVENTORY_SIZE; i++) {
			int slot = i < 0 ? bag.getSelectedSlot() : i;
			ItemStack s = bag.getItem(slot);

			if (s.is(Throughput.ITEM) && one.get(Throughput.SIM_ITEM).equals(s.get(Throughput.SIM_ITEM))
					&& (!exactly || Objects.equals(one.get(Throughput.SIM_QUALITY), s.get(Throughput.SIM_QUALITY)))) {
				return slot;
			}
		}

		return -1;
	}

	@Override
	public Type<PickPayload> type() {
		return TYPE;
	}
}
