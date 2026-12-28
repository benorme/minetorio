package dev.throughput.client;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.client.render.AltIcons;
import dev.throughput.nat.Marks;
import dev.throughput.world.Scale;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.world.phys.Vec3;
import org.jspecify.annotations.Nullable;

/**
 * Whether what machines are set to is laid over the picture, and when the core is
 * asked for it again. Nothing is asked while it is off. While it is on there is an
 * upper bound: on a slow computer the pictures get older, not the belts slower.
 * Client thread.
 */
public final class AltView {
	public static final KeyMapping KEY = new KeyMapping("key.throughput.alt_view", InputConstants.KEY_LALT, Interaction.ROTATE.getCategory());
	/** Sim chunks round the camera's own that are shown; what is further off would be too small to see. */
	private static final int REACH = 3;
	/** Chunks asked for in a tick of the game's: a hundred a second at most. */
	private static final int AT_ONCE = 5;
	/**
	 * Ticks until a chunk is asked for again though no event told of a change in it, near and
	 * far: there is none for what comes and goes in chests, tanks and turrets.
	 */
	private static final int NEAR_AGE = 10;
	private static final int FAR_AGE = 80;
	private static final int TRAIN_AGE = 20;

	private static final class Place {
		final int cx;
		final int cz;
		long sum;
		boolean stale = true;
		int asked;

		Place(int cx, int cz) {
			this.cx = cx;
			this.cz = cz;
		}
	}

	private static final ExecutorService READER = Executors.newSingleThreadExecutor(r -> {
		Thread t = new Thread(r, "Throughput marks");
		t.setDaemon(true);
		return t;
	});

	private static boolean on;
	private static final Map<Long, Place> places = new HashMap<>();
	private static @Nullable SimClient sim;
	private static int surface;
	/** Counts what was shown one after the other, so that an answer for another is dropped. */
	private static int session;
	private static boolean busy;
	private static int now;
	private static int trainsAsked;
	private static long trainsSum;
	private static long questions;

	private AltView() {
	}

	static void register() {
		KeyMappingHelper.registerKeyMapping(KEY);
		ClientTickEvents.END_CLIENT_TICK.register(AltView::tick);
	}

	public static boolean on() {
		return on;
	}

	public static void set(boolean is) {
		on = is;
	}

	/** Chunks and trains asked for so far. */
	public static long questions() {
		return questions;
	}

	/** Whether all that is in reach has been asked for and has come. */
	public static boolean settled() {
		return !busy && !places.isEmpty() && places.values().stream().noneMatch(p -> p.stale);
	}

	/** Something with its north-west corner on this tile was built, taken away or set differently. */
	static void changed(int surface, int x, int z) {
		Place p = surface == AltView.surface ? places.get(key(x >> 5, z >> 5)) : null;

		if (p != null) {
			p.stale = true;
		}
	}

	private static long key(int cx, int cz) {
		return (long) cx << 32 | cz & 0xFFFFFFFFL;
	}

	private static void tick(Minecraft mc) {
		while (KEY.consumeClick()) {
			on = !on;
		}

		ThroughputClient.View view = on ? ThroughputClient.view(mc.level) : null;

		if (view == null || mc.getCameraEntity() == null) {
			if (sim != null) {
				forget();
				sim = null;
			}

			return;
		}

		if (view.sim() != sim || view.surface() != surface || AltIcons.INSTANCE.outdated()) {
			forget();
			sim = view.sim();
			surface = view.surface();
		}

		now++;
		Vec3 eye = mc.getCameraEntity().position();
		int cx = Scale.chunk((int) Math.floor(eye.x));
		int cz = Scale.chunk((int) Math.floor(eye.z));
		places.values().removeIf(p -> {
			boolean gone = far(p, cx, cz) > REACH + 1;

			if (gone) {
				AltIcons.INSTANCE.drop(p.cx, p.cz);
			}

			return gone;
		});

		for (int z = cz - REACH; z <= cz + REACH; z++) {
			for (int x = cx - REACH; x <= cx + REACH; x++) {
				if (!places.containsKey(key(x, z))) {
					places.put(key(x, z), new Place(x, z));
				}
			}
		}

		if (!busy && !mc.isPaused()) {
			ask(mc, view, cx, cz);
		}
	}

	private static int far(Place p, int cx, int cz) {
		return Math.max(Math.abs(p.cx - cx), Math.abs(p.cz - cz));
	}

	/** One round of questions, and none before the last is answered. */
	private static void ask(Minecraft mc, ThroughputClient.View view, int cx, int cz) {
		List<Place> due = new ArrayList<>(places.values().stream()
				.filter(p -> p.stale || now - p.asked >= (far(p, cx, cz) <= 1 ? NEAR_AGE : FAR_AGE))
				.sorted(Comparator.comparing((Place p) -> !p.stale).thenComparing(p -> far(p, cx, cz)).thenComparing(p -> p.asked))
				.limit(AT_ONCE).toList());
		int[] trains = now - trainsAsked >= TRAIN_AGE ? AltIcons.INSTANCE.carriages() : new int[0];

		if (due.isEmpty() && trains.length == 0) {
			return;
		}

		int mine = session;
		long known = trainsSum;
		long[] sums = due.stream().mapToLong(p -> p.sum).toArray();
		due.forEach(p -> {
			p.stale = false;
			p.asked = now;
		});
		busy = true;
		questions += due.size() + (trains.length > 0 ? 1 : 0);

		if (trains.length > 0) {
			trainsAsked = now;
		}

		READER.execute(() -> {
			Marks[] got = new Marks[due.size()];
			Marks moving = null;

			try {
				for (int i = 0; i < got.length; i++) {
					got[i] = view.sim().marks(view.surface(), due.get(i).cx, due.get(i).cz, sums[i]);
				}

				moving = trains.length == 0 ? null : view.sim().marks(trains, known);
			} finally {
				Marks cars = moving;
				mc.execute(() -> {
					busy = false;

					if (mine != session) {
						return;
					}

					for (int i = 0; i < got.length; i++) {
						Place p = due.get(i);

						if (got[i] != null && places.get(key(p.cx, p.cz)) == p) {
							p.sum = got[i].sum();
							AltIcons.INSTANCE.put(view, p.cx, p.cz, got[i]);
						}
					}

					if (cars != null) {
						trainsSum = cars.sum();
						AltIcons.INSTANCE.trains(view, cars);
					}
				});
			}
		});
	}

	private static void forget() {
		session++;
		trainsSum = 0;
		places.clear();
		AltIcons.INSTANCE.clear();
	}
}
