package dev.throughput.client.screen;

import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;
import com.google.gson.JsonParser;
import dev.throughput.sim.AnswerPayload;
import dev.throughput.sim.AskPayload;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.minecraft.util.Util;
import org.jspecify.annotations.Nullable;

/** Questions about the statistics on their way to the server and back; the same for a guest as for the host. Client thread. */
final class Asking {
	interface Then {
		/** {@code told} is null if there is no answer, and {@code why} says why. */
		void with(@Nullable JsonObject told, String why);
	}

	private static final Map<Integer, Then> open = new HashMap<>();
	private static int last;

	private Asking() {
	}

	static void register() {
		StatisticsScreen.register();
		ClientPlayNetworking.registerGlobalReceiver(AnswerPayload.TYPE, (answer, context) -> {
			Then then = open.remove(answer.id());

			if (then != null) {
				CompletableFuture.supplyAsync(() -> read(answer), Util.backgroundExecutor())
						.thenAcceptAsync(told -> then.with(told, told == null ? answer.text() : ""), context.client());
			}
		});
	}

	private static @Nullable JsonObject read(AnswerPayload a) {
		try {
			return a.good() ? JsonParser.parseString(a.text()).getAsJsonObject() : null;
		} catch (JsonParseException | IllegalStateException e) {
			return null;
		}
	}

	static boolean possible() {
		return ClientPlayNetworking.canSend(AskPayload.TYPE);
	}

	static void ask(String question, Then then) {
		if (possible()) {
			open.put(++last, then);
			ClientPlayNetworking.send(new AskPayload(last, question));
		} else {
			then.with(null, "This server has no factory");
		}
	}

	/** Nobody waits for them any more. */
	static void forget() {
		open.clear();
	}
}
