package dev.throughput.sim;

import dev.throughput.Throughput;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;

/** What the core said to an {@link AskPayload}: JSON, or if not {@code good} the reason why there is none. */
public record AnswerPayload(int id, boolean good, byte[] packed) implements CustomPacketPayload {
	/** The game takes no larger message to a client. */
	private static final int MOST = 1 << 20;
	/** What it may grow to when unpacked. */
	private static final int MOST_TEXT = 1 << 25;
	public static final Type<AnswerPayload> TYPE = new Type<>(Throughput.id("answer"));
	public static final StreamCodec<RegistryFriendlyByteBuf, AnswerPayload> CODEC = StreamCodec.composite(ByteBufCodecs.INT, AnswerPayload::id,
			ByteBufCodecs.BOOL, AnswerPayload::good, ByteBufCodecs.byteArray(MOST), AnswerPayload::packed, AnswerPayload::new);

	static AnswerPayload of(int id, boolean good, String text) {
		ByteArrayOutputStream out = new ByteArrayOutputStream();

		try (GZIPOutputStream zip = new GZIPOutputStream(out)) {
			zip.write(text.getBytes(StandardCharsets.UTF_8));
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		return out.size() > MOST - 64 ? of(id, false, "That is too much for one answer") : new AnswerPayload(id, good, out.toByteArray());
	}

	/** Takes a moment for a long one. Any thread. */
	public String text() {
		try (GZIPInputStream zip = new GZIPInputStream(new ByteArrayInputStream(this.packed))) {
			return new String(zip.readNBytes(MOST_TEXT), StandardCharsets.UTF_8);
		} catch (IOException e) {
			return "";
		}
	}

	@Override
	public Type<AnswerPayload> type() {
		return TYPE;
	}
}
