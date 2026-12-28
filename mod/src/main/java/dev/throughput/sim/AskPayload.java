package dev.throughput.sim;

import dev.throughput.Throughput;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;

/** A question about the statistics, as {@code scripts/README.md} describes them. {@code id} comes back with the {@link AnswerPayload}. */
public record AskPayload(int id, String question) implements CustomPacketPayload {
	public static final Type<AskPayload> TYPE = new Type<>(Throughput.id("ask"));
	public static final StreamCodec<RegistryFriendlyByteBuf, AskPayload> CODEC = StreamCodec.composite(ByteBufCodecs.INT, AskPayload::id,
			ByteBufCodecs.stringUtf8(2000), AskPayload::question, AskPayload::new);

	@Override
	public Type<AskPayload> type() {
		return TYPE;
	}
}
