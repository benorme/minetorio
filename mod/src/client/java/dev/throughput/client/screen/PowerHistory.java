package dev.throughput.client.screen;

import dev.throughput.client.SimClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.jspecify.annotations.Nullable;

/**
 * What the power networks looked at lately have been doing. The core reports
 * only the present, so this keeps asking after a network has been seen once and
 * remembers the answers; before that, nothing is known. Client thread.
 */
public final class PowerHistory {
	/** Power in micro-joules a tick, energy in micro-joules, {@code satisfied} in 1/65536. */
	public record Sample(long demand, long supply, long stored, long capacity, long satisfied) {
	}

	/** Client ticks between samples. */
	static final int EVERY = 10;
	static final int PER_MINUTE = 60 * 20 / EVERY;
	private static final int KEPT = 10 * PER_MINUTE;
	/** Networks followed at a time. */
	private static final int FOLLOWED = 3;

	private static final class Track {
		/** Something on the network to ask about. */
		int entity;
		final List<Sample> samples = new ArrayList<>();
	}

	/** By network, the one seen last at the end. */
	private static final Map<Integer, Track> tracks = new LinkedHashMap<>();
	private static @Nullable SimClient of;
	private static int clock;

	private PowerHistory() {
	}

	/** Every network an entity is on, with its state now. */
	static Map<Integer, Sample> now(EntityDetail d) {
		Map<Integer, Sample> out = new LinkedHashMap<>();
		List<EntityDetail.Fact> f = d.facts();

		for (int i = 0; i + 5 < f.size(); i++) {
			// Its five numbers follow it.
			if (f.get(i).key() == Layout.FACT_NETWORK && f.get(i).value() >= 0) {
				out.put((int) f.get(i).value(), new Sample(f.get(i + 2).value(), f.get(i + 3).value(), f.get(i + 4).value(), f.get(i + 5).value(), f.get(i + 1).value()));
			}
		}

		return out;
	}

	/** Starts following the networks of something on show. */
	static void follow(EntityDetail d) {
		for (int net : now(d).keySet()) {
			Track t = tracks.remove(net);
			t = t == null ? new Track() : t;
			t.entity = d.entity().id();
			tracks.put(net, t);
		}

		while (tracks.size() > FOLLOWED) {
			tracks.remove(tracks.keySet().iterator().next());
		}
	}

	/** Oldest first. */
	static List<Sample> of(int network) {
		Track t = tracks.get(network);
		return t == null ? List.of() : t.samples;
	}

	/** Every client tick. */
	public static void tick(@Nullable SimClient sim) {
		if (sim != of) {
			tracks.clear();
			of = sim;
		}

		if (sim == null || tracks.isEmpty() || net.minecraft.client.Minecraft.getInstance().isPaused() || ++clock % EVERY != 0) {
			return;
		}

		tracks.forEach((net, t) -> {
			EntityDetail d = sim.detail(t.entity);
			Sample s = d == null ? null : now(d).get(net);

			if (s != null) {
				t.samples.add(s);

				if (t.samples.size() > KEPT) {
					t.samples.removeFirst();
				}
			}
		});
	}
}
