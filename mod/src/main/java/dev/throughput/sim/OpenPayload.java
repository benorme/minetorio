package dev.throughput.sim;

import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import net.fabricmc.fabric.api.menu.v1.ExtendedMenuProvider;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;

/** Asks for the screen of something that has no block to click, such as a carriage. */
public record OpenPayload(int entity) implements CustomPacketPayload {
	public static final Type<OpenPayload> TYPE = new Type<>(Throughput.id("open"));
	public static final StreamCodec<RegistryFriendlyByteBuf, OpenPayload> CODEC = StreamCodec.composite(ByteBufCodecs.INT, OpenPayload::entity,
			OpenPayload::new);

	/** Server thread. */
	public static void handle(OpenPayload payload, ServerPlayer player) {
		SimHost host = SimHost.active();
		EntityDetail d = host == null || player.isSpectator() ? null : host.entity(payload.entity);
		Protos.EntityProto p = d == null ? null : host.protos().entity(d.entity().proto());

		if (p != null && host.mayTouch(player, payload.entity)) {
			player.openMenu(new Opener(new SimMenu.Target(payload.entity, d.entityClass()), Names.of(Names.Kind.ENTITY, p.name())));
		}
	}

	private record Opener(SimMenu.Target target, Component getDisplayName) implements ExtendedMenuProvider<SimMenu.Target> {
		@Override
		public SimMenu.Target getScreenOpeningData(ServerPlayer player) {
			return this.target;
		}

		@Override
		public AbstractContainerMenu createMenu(int containerId, Inventory inventory, Player player) {
			return new SimMenu(containerId, inventory, this.target);
		}
	}

	@Override
	public Type<OpenPayload> type() {
		return TYPE;
	}
}
