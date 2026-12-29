package dev.throughput.sim;

import dev.throughput.Throughput;
import io.netty.buffer.ByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;

/**
 * What a player asks of their own hands. The answer is a {@link HandsPayload}.
 *
 * @param what {@link #MAKE}: {@code times} turns of recipe {@code which}; {@link #DROP}: {@code times} turns less of job {@code which}, or 0 for
 *             none of it; {@link #LOOK}: only tell
 */
public record HandPayload(int what, int which, int times) implements CustomPacketPayload {
	public static final int LOOK = 0;
	public static final int MAKE = 1;
	public static final int DROP = 2;
	public static final Type<HandPayload> TYPE = new Type<>(Throughput.id("hand"));
	public static final StreamCodec<ByteBuf, HandPayload> CODEC = StreamCodec.composite(ByteBufCodecs.VAR_INT, HandPayload::what, ByteBufCodecs.VAR_INT, HandPayload::which,
			ByteBufCodecs.VAR_INT, HandPayload::times, HandPayload::new);

	@Override
	public Type<HandPayload> type() {
		return TYPE;
	}
}
