package dev.throughput.sim;

import dev.throughput.Throughput;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;

/** Asks for a machine in an ordinary world, where the level it is to stand on may not be a surface of the core yet. */
public record PlacePayload(int y, int proto, int x, int z, byte dir, byte quality) implements CustomPacketPayload {
	public static final Type<PlacePayload> TYPE = new Type<>(Throughput.id("place"));
	public static final StreamCodec<RegistryFriendlyByteBuf, PlacePayload> CODEC = StreamCodec.composite(ByteBufCodecs.INT, PlacePayload::y,
			ByteBufCodecs.INT, PlacePayload::proto, ByteBufCodecs.INT, PlacePayload::x, ByteBufCodecs.INT, PlacePayload::z,
			ByteBufCodecs.BYTE, PlacePayload::dir, ByteBufCodecs.BYTE, PlacePayload::quality, PlacePayload::new);

	@Override
	public Type<PlacePayload> type() {
		return TYPE;
	}
}
