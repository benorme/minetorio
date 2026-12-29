package dev.throughput.client;

import dev.throughput.client.render.Hologram;
import dev.throughput.client.render.PlanMesh;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Planned;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import dev.throughput.world.Volume;
import it.unimi.dsi.fastutil.ints.Int2ObjectOpenHashMap;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.jspecify.annotations.Nullable;

/**
 * What is to be built and taken away in the sim chunks round the player. A chunk is asked for once, and again only when an
 * event says that something else is planned there, so where nothing is being planned nothing is done, however much there is.
 * Client thread, where nothing else is said.
 */
public final class Plans {
	/** Chunks asked for at a time. */
	private static final int AT_ONCE = 16;
	private static final int MOST = 9;
	/** Ticks after which a chunk with many pieces is written anew at the earliest, while robots build there. */
	private static final int PAUSE = 10;
	private static final int MANY = 200;

	private static final class Place {
		final int cx;
		final int cz;
		Planned planned = Planned.NONE;
		/** By the {@link ChunkData#index} of each tile they cover here. */
		Int2ObjectOpenHashMap<List<Planned.Ghost>> on = new Int2ObjectOpenHashMap<>();
		boolean stale = true;
		int asked = -PAUSE;

		Place(int cx, int cz) {
			this.cx = cx;
			this.cz = cz;
		}
	}

	private static final ExecutorService READER = Executors.newSingleThreadExecutor(r -> {
		Thread t = new Thread(r, "Throughput plans");
		t.setDaemon(true);
		return t;
	});

	private static final Map<Long, Place> places = new HashMap<>();
	private static @Nullable SimClient sim;
	private static int surface;
	/** Counts what was shown one after the other, so that an answer for another is dropped. */
	private static int session;
	private static boolean busy;
	private static int now;
	private static long questions;

	private Plans() {
	}

	static void register() {
		ClientTickEvents.END_CLIENT_TICK.register(Plans::tick);
	}

	/** Chunks asked for so far. */
	public static long questions() {
		return questions;
	}

	/** Whether all that is in reach has been asked for and has come. */
	public static boolean settled() {
		return !busy && !places.isEmpty() && places.values().stream().noneMatch(p -> p.stale);
	}

	/** The event of a chunk in which something else is planned now. */
	static void changed(int surface, int cx, int cz) {
		Place p = surface == Plans.surface ? places.get(key(cx, cz)) : null;

		if (p != null) {
			p.stale = true;
		}
	}

	private static long key(int cx, int cz) {
		return (long) cx << 32 | cz & 0xFFFFFFFFL;
	}

	private static void tick(Minecraft mc) {
		ThroughputClient.View view = ThroughputClient.view(mc.level);

		if (view == null || view.sim().protos() == null || mc.getCameraEntity() == null) {
			if (sim != null) {
				forget();
				sim = null;
			}

			return;
		}

		if (view.sim() != sim || view.surface() != surface || PlanMesh.INSTANCE.outdated()) {
			forget();
			sim = view.sim();
			surface = view.surface();
		}

		now++;

		if (busy) {
			return;
		}

		Vec3 eye = mc.getCameraEntity().position();
		int cx = Scale.chunk((int) Math.floor(eye.x));
		int cz = Scale.chunk((int) Math.floor(eye.z));
		int reach = Math.min(MOST, mc.options.getEffectiveRenderDistance() / Scale.GAME_CHUNKS + 1);
		places.values().removeIf(p -> {
			boolean gone = far(p, cx, cz) > reach + 1;

			if (gone) {
				PlanMesh.INSTANCE.drop(p.cx, p.cz);
			}

			return gone;
		});

		for (int z = cz - reach; z <= cz + reach; z++) {
			for (int x = cx - reach; x <= cx + reach; x++) {
				if (!places.containsKey(key(x, z))) {
					places.put(key(x, z), new Place(x, z));
				}
			}
		}

		List<Place> due = null;

		for (Place p : places.values()) {
			if (p.stale && (p.planned.ghosts().length < MANY || now - p.asked >= PAUSE)) {
				due = due == null ? new ArrayList<>() : due;
				due.add(p);
			}
		}

		if (due != null) {
			due.sort(Comparator.comparingInt(p -> far(p, cx, cz)));
			ask(mc, view, due.subList(0, Math.min(due.size(), AT_ONCE)));
		}
	}

	private static int far(Place p, int cx, int cz) {
		return Math.max(Math.abs(p.cx - cx), Math.abs(p.cz - cz));
	}

	/** Reads them aside, takes the shapes they need here, and writes the corners aside again. */
	private static void ask(Minecraft mc, ThroughputClient.View view, List<Place> due) {
		int mine = session;
		due.forEach(p -> {
			p.stale = false;
			p.asked = now;
		});
		busy = true;
		questions += due.size();
		READER.execute(() -> {
			Planned[] got = new Planned[due.size()];
			ChunkData.Entity[][] marked = new ChunkData.Entity[got.length][];

			try {
				for (int i = 0; i < got.length; i++) {
					got[i] = view.sim().planned(view.surface(), due.get(i).cx, due.get(i).cz);
					marked[i] = got[i].marked().length == 0 ? new ChunkData.Entity[0] : standing(view, due.get(i), got[i].marked());
				}
			} catch (RuntimeException e) {
				// The sim has closed.
				mc.execute(() -> busy = false);
				return;
			}

			mc.execute(() -> shape(mc, view, due, got, marked, mine));
		});
	}

	private static ChunkData.Entity[] standing(ThroughputClient.View view, Place p, int[] ids) {
		List<ChunkData.Entity> out = new ArrayList<>();
		java.util.Arrays.sort(ids);

		for (ChunkData.Entity e : view.statics().chunk(view.surface(), p.cx, p.cz).entities()) {
			if (java.util.Arrays.binarySearch(ids, e.id()) >= 0) {
				out.add(e);
			}
		}

		return out.toArray(ChunkData.Entity[]::new);
	}

	private static void shape(Minecraft mc, ThroughputClient.View view, List<Place> due, Planned[] got, ChunkData.Entity[][] marked, int mine) {
		if (mine != session) {
			busy = false;
			return;
		}

		PlanMesh.Plain plain = PlanMesh.plain();
		List<List<PlanMesh.Piece>> all = new ArrayList<>();
		boolean any = false;

		for (int i = 0; i < got.length; i++) {
			Place p = due.get(i);
			List<PlanMesh.Piece> pieces = new ArrayList<>();
			all.add(pieces);
			boolean was = !p.planned.isEmpty();
			p.planned = got[i];
			p.on = new Int2ObjectOpenHashMap<>();

			for (Planned.Ghost g : got[i].ghosts()) {
				Protos.EntityProto proto = view.sim().entity(g.entity().proto());

				if (proto == null) {
					continue;
				}

				cover(p, g, proto);

				// One that reaches over the edge is drawn by the chunk its middle is in.
				if (g.entity().x() >> 13 == p.cx && g.entity().z() >> 13 == p.cz) {
					pieces.add(PlanMesh.piece(proto, g.entity()));
				}
			}

			for (ChunkData.Entity e : marked[i]) {
				Protos.EntityProto proto = view.sim().entity(e.proto());

				if (proto != null && e.x() >> 13 == p.cx && e.z() >> 13 == p.cz) {
					pieces.add(PlanMesh.frame(proto, e, top(proto, e)));
				}
			}

			any |= was || !pieces.isEmpty();
		}

		if (!any) {
			busy = false;
			return;
		}

		READER.execute(() -> {
			ByteBuffer[] corners = new ByteBuffer[got.length];

			try {
				for (int i = 0; i < corners.length; i++) {
					corners[i] = PlanMesh.write(due.get(i).cx, due.get(i).cz, all.get(i), plain);
				}
			} finally {
				mc.execute(() -> {
					busy = false;

					for (int i = 0; mine == session && i < corners.length; i++) {
						Place p = due.get(i);

						if (places.get(key(p.cx, p.cz)) == p) {
							PlanMesh.INSTANCE.put(p.cx, p.cz, view.y(), corners[i]);
						}
					}
				});
			}
		});
	}

	private static void cover(Place p, Planned.Ghost g, Protos.EntityProto proto) {
		int x0 = Math.max(g.entity().minX(proto), p.cx * 32);
		int z0 = Math.max(g.entity().minZ(proto), p.cz * 32);
		int x1 = Math.min(g.entity().minX(proto) + g.entity().width(proto), p.cx * 32 + 32);
		int z1 = Math.min(g.entity().minZ(proto) + g.entity().depth(proto), p.cz * 32 + 32);

		for (int z = z0; z < z1; z++) {
			for (int x = x0; x < x1; x++) {
				p.on.computeIfAbsent(ChunkData.index(x, z), k -> new ArrayList<>(1)).add(g);
			}
		}
	}

	private static float top(Protos.EntityProto p, ChunkData.Entity e) {
		float solid = (float) Volume.of(p).top(e);
		return Volume.of(p).natural() ? solid : Math.max(solid, Hologram.top(p));
	}

	/** How high one reaches, in blocks: something flat is still this much to aim at. */
	static float top(Protos.EntityProto p) {
		return Math.max(0.25f, Hologram.top(p));
	}

	/** What is planned on a tile, as last heard. */
	static List<Planned.Ghost> on(int x, int z) {
		Place p = places.get(key(x >> 5, z >> 5));
		List<Planned.Ghost> found = p == null ? null : p.on.get(ChunkData.index(x, z));
		return found == null ? List.of() : found;
	}

	/** Whether anything is planned near a place in tiles, so that nobody looks for it where there is nothing. */
	private static boolean near(double x, double z) {
		for (int i = 0; i < 4; i++) {
			Place p = places.get(key((int) Math.floor(x + (i & 1) * 16 - 8) >> 5, (int) Math.floor(z + (i >> 1) * 16 - 8) >> 5));

			if (p != null && p.planned.ghosts().length > 0) {
				return true;
			}
		}

		return false;
	}

	/** Something planned that is pointed at, and how far off, in blocks. */
	record Aimed(Planned.Ghost ghost, Protos.EntityProto proto, double far) {
	}

	/** The nearest one along a line of sight, which is at most a few tiles long: only what is planned on the tiles below it is looked at. */
	static @Nullable Aimed along(Vec3 eye, Vec3 end) {
		ThroughputClient.View view = ThroughputClient.view(Minecraft.getInstance().level);

		if (view == null || view.sim() != sim || view.surface() != surface || !near(Scale.tiles(eye.x), Scale.tiles(eye.z))) {
			return null;
		}

		Aimed[] best = {null};
		int seen = (int) Math.ceil(eye.distanceTo(end));
		Consumer<Planned.Ghost> look = g -> {
			Protos.EntityProto p = view.sim().entity(g.entity().proto());

			if (p == null || best[0] != null && best[0].ghost == g) {
				return;
			}

			AABB box = box(g.entity(), p, view.y());
			Vec3 at = box.contains(eye) ? null : box.clip(eye, end).orElse(null);

			if (at != null && (best[0] == null || at.distanceTo(eye) < best[0].far)) {
				best[0] = new Aimed(g, p, at.distanceTo(eye));
			}
		};

		// Half a tile from one look to the next, and the tiles beside each, so that no corner is passed by.
		for (int i = 0; i <= seen; i++) {
			Vec3 at = eye.lerp(end, (double) i / Math.max(1, seen));
			int x = (int) Math.floor(Scale.tiles(at.x) - 0.5);
			int z = (int) Math.floor(Scale.tiles(at.z) - 0.5);

			for (int k = 0; k < 4; k++) {
				on(x + (k & 1), z + (k >> 1)).forEach(look);
			}
		}

		return best[0];
	}

	static AABB box(ChunkData.Entity e, Protos.EntityProto p, int y) {
		int x = Scale.block(e.minX(p));
		int z = Scale.block(e.minZ(p));
		return new AABB(x, y, z, x + Scale.block(e.width(p)), y + top(p), z + Scale.block(e.depth(p)));
	}

	private static void forget() {
		session++;
		places.clear();
		PlanMesh.INSTANCE.clear();
	}
}
