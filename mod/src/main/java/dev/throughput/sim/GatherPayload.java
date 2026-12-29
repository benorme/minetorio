package dev.throughput.sim;

import dev.throughput.Throughput;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;

/** The key that gathers is down: whatever lies round the player, on belts and on the ground, goes into the bag. Sent again and again while it is. */
public record GatherPayload() implements CustomPacketPayload {
	public static final Type<GatherPayload> TYPE = new Type<>(Throughput.id("gather"));
	public static final StreamCodec<RegistryFriendlyByteBuf, GatherPayload> CODEC = StreamCodec.unit(new GatherPayload());

	@Override
	public Type<GatherPayload> type() {
		return TYPE;
	}
}
