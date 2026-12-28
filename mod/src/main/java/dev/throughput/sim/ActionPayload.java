package dev.throughput.sim;

import dev.throughput.Throughput;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;

/**
 * The only route from a client to the sim, in single-player too.
 *
 * @param cursor items move from or to the cursor of the open screen rather than
 *     the player's inventory
 */
public record ActionPayload(Action action, boolean cursor) implements CustomPacketPayload {
	public static final Type<ActionPayload> TYPE = new Type<>(Throughput.id("action"));
	public static final StreamCodec<RegistryFriendlyByteBuf, ActionPayload> CODEC = StreamCodec.composite(
			ByteBufCodecs.BYTE, p -> p.action.kind(),
			ByteBufCodecs.byteArray(Action.MAX_SETTINGS), p -> p.action.payload(),
			ByteBufCodecs.BOOL, ActionPayload::cursor,
			(kind, payload, cursor) -> new ActionPayload(new Action(kind, payload), cursor));

	@Override
	public Type<ActionPayload> type() {
		return TYPE;
	}
}
