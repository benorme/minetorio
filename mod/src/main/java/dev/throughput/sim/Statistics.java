package dev.throughput.sim;

import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.minecraft.server.level.ServerPlayer;

/**
 * Answers questions about the statistics. The core may have to finish a tick first, and
 * writing an answer down takes a moment, so a thread of its own does it and the game never waits.
 */
public final class Statistics {
	/** Questions of one player that may wait at a time; a screen asks two. */
	private static final int WAITING = 6;
	private static final ExecutorService READER = Executors.newSingleThreadExecutor(r -> {
		Thread t = new Thread(r, "Throughput statistics");
		t.setDaemon(true);
		t.setPriority(Thread.NORM_PRIORITY - 1);
		return t;
	});
	private static final Map<UUID, Integer> waiting = new ConcurrentHashMap<>();

	private Statistics() {
	}

	/** Server thread. */
	public static void asked(ServerPlayer player, AskPayload ask) {
		Consumer<AnswerPayload> back = a -> {
			// Gone in the meantime.
			if (ServerPlayNetworking.canSend(player, AnswerPayload.TYPE)) {
				ServerPlayNetworking.send(player, a);
			}
		};
		SimHost host = SimHost.active();
		UUID who = player.getUUID();

		if (host == null) {
			back.accept(AnswerPayload.of(ask.id(), false, "No factory is open"));
		} else if (waiting.merge(who, 1, Integer::sum) > WAITING) {
			done(who);
			back.accept(AnswerPayload.of(ask.id(), false, "Too many questions at once"));
		} else {
			String force = host.force(player);
			READER.execute(() -> {
				try {
					back.accept(answer(host, ask, force));
				} finally {
					done(who);
				}
			});
		}
	}

	private static void done(UUID who) {
		waiting.computeIfPresent(who, (k, n) -> n > 1 ? n - 1 : null);
	}

	/** Everybody sees the figures of their own force. */
	private static AnswerPayload answer(SimHost host, AskPayload ask, String force) {
		try {
			return AnswerPayload.of(ask.id(), true, host.statistics(ask.question() + "&force=" + URLEncoder.encode(force, StandardCharsets.UTF_8)));
		} catch (IllegalArgumentException e) {
			return AnswerPayload.of(ask.id(), false, String.valueOf(e.getMessage()));
		}
	}
}
