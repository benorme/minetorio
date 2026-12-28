package dev.throughput.sim;

import dev.throughput.Throughput;
import io.netty.buffer.ByteBuf;
import java.util.List;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;

/** What a player's hands are doing, and which force they belong to. Sent when it changes. */
public record HandsPayload(int force, List<Handiwork.Shown> jobs) implements CustomPacketPayload {
	public static final Type<HandsPayload> TYPE = new Type<>(Throughput.id("hands"));
	private static final StreamCodec<ByteBuf, Handiwork.Shown> JOB = StreamCodec.composite(ByteBufCodecs.VAR_INT, Handiwork.Shown::recipe, ByteBufCodecs.VAR_INT,
			Handiwork.Shown::left, ByteBufCodecs.VAR_INT, Handiwork.Shown::done, Handiwork.Shown::new);
	public static final StreamCodec<ByteBuf, HandsPayload> CODEC = StreamCodec.composite(ByteBufCodecs.VAR_INT, HandsPayload::force, JOB.apply(ByteBufCodecs.list(64)),
			HandsPayload::jobs, HandsPayload::new);

	@Override
	public Type<HandsPayload> type() {
		return TYPE;
	}
}
