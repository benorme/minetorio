package dev.throughput.client.map;

import dev.throughput.Names;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.State;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Seen;
import dev.throughput.world.Surfaces;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import net.minecraft.ChatFormatting;
import net.minecraft.client.Minecraft;
import net.minecraft.network.chat.Component;
import org.jspecify.annotations.Nullable;

/** What lies on the tile the pointer is on: a machine and what it does, ore and how much of it the whole field holds. Client thread. */
final class Pointed {
	/** Ticks until the land there is asked for again, and a field gone through again. */
	private static final int AGE = 20;
	private static final int FIELD_AGE = 200;
	/** So many bare tiles do not end a field: it is dug away in the middle first. */
	private static final int GAP = 2;
	/** The most chunks one field is followed through. */
	private static final int MOST = 400;

	private record Land(int cx, int cz, int asked, int surface, SimClient.Statics all) {
	}

	/** {@code whole} is false if it goes on where nobody has looked, or for too long. */
	private record Field(int resource, long sum, boolean whole, Map<Long, boolean[]> tiles) {
		boolean has(int resource, int x, int z) {
			boolean[] in = this.tiles.get(Chart.key(Math.floorDiv(x, Layout.CHUNK), Math.floorDiv(z, Layout.CHUNK)));
			return resource == this.resource && in != null && in[tile(x, z)];
		}
	}

	private final Chart chart;
	private int now;
	private int x;
	private int z;
	private @Nullable Land land;
	private boolean asking;
	private @Nullable Field field;
	private int fieldAsked;
	private boolean following;
	private @Nullable EntityDetail detail;

	Pointed(Chart chart) {
		this.chart = chart;
	}

	private static int tile(int x, int z) {
		return Math.floorMod(z, Layout.CHUNK) * Layout.CHUNK + Math.floorMod(x, Layout.CHUNK);
	}

	/** The surfaces that lie on this land: its own, or in one of the game's worlds those at their heights. */
	private int[] surfaces() {
		if (this.chart.where instanceof Integer own) {
			return new int[] {own};
		}

		Minecraft mc = Minecraft.getInstance();
		return mc.level == null || !mc.level.dimension().equals(this.chart.where) ? new int[0] : Surfaces.in(mc.level).stream().mapToInt(Surfaces.Sheet::surface).toArray();
	}

	/** Once a tick, with the tile the pointer is on. */
	void look(int x, int z) {
		this.now++;
		this.x = x;
		this.z = z;
		this.detail = null;
		int cx = Math.floorDiv(x, Layout.CHUNK);
		int cz = Math.floorDiv(z, Layout.CHUNK);
		SimClient sim = ThroughputClient.any();
		int[] surfaces = surfaces();

		if (sim == null || surfaces.length == 0 || !this.chart.known(cx, cz)) {
			this.land = null;
			return;
		}

		if (!this.asking && (this.land == null || this.land.cx != cx || this.land.cz != cz || this.now - this.land.asked >= AGE)) {
			int asked = this.now;
			this.asking = true;
			Chart.aside(() -> read(sim, surfaces, x, z, asked), l -> {
				this.asking = false;
				this.land = l;
			});
		}

		ChunkData.Entity on = on();

		if (on != null) {
			this.detail = sim.detail(on.id());
		}

		int ore = ore();

		if (ore >= 0 && !this.following && (this.field == null || !this.field.has(ore, x, z) || this.now - this.fieldAsked >= FIELD_AGE)) {
			int surface = this.land.surface;
			Seen seen = this.chart.seen();
			this.fieldAsked = this.now;
			this.following = true;
			Chart.aside(() -> follow(sim, surface, seen, ore, x, z), f -> {
				this.following = false;
				this.field = f;
			});
		}
	}

	private static Land read(SimClient sim, int[] surfaces, int x, int z, int asked) {
		int cx = Math.floorDiv(x, Layout.CHUNK);
		int cz = Math.floorDiv(z, Layout.CHUNK);
		Land last = null;

		for (int surface : surfaces) {
			last = new Land(cx, cz, asked, surface, sim.bare(surface, cx, cz));

			if (last.all.coverage()[tile(x, z)] != 0) {
				break;
			}
		}

		return last;
	}

	private boolean here() {
		return this.land != null && this.land.cx == Math.floorDiv(this.x, Layout.CHUNK) && this.land.cz == Math.floorDiv(this.z, Layout.CHUNK);
	}

	/** What stands there, or null. */
	ChunkData.@Nullable Entity on() {
		int at = here() ? this.land.all.coverage()[tile(this.x, this.z)] : 0;
		return at == 0 ? null : this.land.all.entities()[at - 1];
	}

	/** The resource there, or -1. */
	int ore() {
		return here() ? this.land.all.ore()[tile(this.x, this.z)] - 1 : -1;
	}

	// ---- a whole field ----

	/** On the map's own thread: from one tile to all that lie close to each other. */
	private static Field follow(SimClient sim, int surface, @Nullable Seen seen, int resource, int x0, int z0) {
		Map<Long, SimClient.Statics> read = new HashMap<>();
		Map<Long, boolean[]> in = new HashMap<>();
		ArrayDeque<int[]> todo = new ArrayDeque<>();
		long sum = 0;
		boolean whole = true;
		todo.add(new int[] {x0, z0});
		in.computeIfAbsent(Chart.key(Math.floorDiv(x0, Layout.CHUNK), Math.floorDiv(z0, Layout.CHUNK)), k -> new boolean[Layout.CHUNK * Layout.CHUNK])[tile(x0, z0)] = true;

		while (!todo.isEmpty()) {
			int[] at = todo.poll();

			for (int z = at[1] - GAP; z <= at[1] + GAP; z++) {
				for (int x = at[0] - GAP; x <= at[0] + GAP; x++) {
					int cx = Math.floorDiv(x, Layout.CHUNK);
					int cz = Math.floorDiv(z, Layout.CHUNK);
					long key = Chart.key(cx, cz);
					SimClient.Statics s = read.get(key);

					if (s == null) {
						if (seen != null && !seen.has(cx, cz) || read.size() >= MOST) {
							whole = false;
							continue;
						}

						Chart.rest();
						s = sim.bare(surface, cx, cz);
						read.put(key, s);
					}

					boolean[] mine = in.computeIfAbsent(key, k -> new boolean[Layout.CHUNK * Layout.CHUNK]);

					if (!mine[tile(x, z)] && s.ore()[tile(x, z)] == resource + 1) {
						mine[tile(x, z)] = true;
						todo.add(new int[] {x, z});
					}
				}
			}

			SimClient.Statics own = read.get(Chart.key(Math.floorDiv(at[0], Layout.CHUNK), Math.floorDiv(at[1], Layout.CHUNK)));
			sum += own == null || own.left() == null ? 0 : own.left()[tile(at[0], at[1])];
		}

		return new Field(resource, sum, whole, in);
	}

	// ---- in words ----

	List<Component> lines() {
		SimClient sim = ThroughputClient.any();
		List<Component> out = new ArrayList<>();

		if (sim == null) {
			return out;
		}

		Protos p = sim.protos();
		ChunkData.Entity on = on();
		Protos.EntityProto what = on == null ? null : sim.entity(on.proto());

		if (what != null) {
			out.add(Names.of(Names.Kind.ENTITY, what.name()));
		}

		if (what != null && this.detail != null) {
			if (this.detail.recipe() >= 0) {
				out.add(Component.literal("Makes ").append(Names.of(Names.Kind.RECIPE, p.recipes.get(this.detail.recipe()).name())).withStyle(ChatFormatting.GRAY));
			}

			State doing = State.of(this.detail);

			if (!doing.text().isEmpty()) {
				String how = this.detail.status() == Layout.STATUS_WORKING && this.detail.entityClass() == Layout.CLASS_CRAFTER ? " " + this.detail.progress() * 100 / 65536 + "%" : "";
				out.add(Component.literal(doing.text() + how).withColor(doing.color() & 0xFFFFFF));
			}
		}

		int ore = ore();

		if (ore >= 0) {
			Protos.ResourceProto r = p.resources.get(ore);
			int[] left = this.land.all.left();
			long here = left == null ? 0 : left[tile(this.x, this.z)];
			out.add(Names.of(Names.Kind.ENTITY, r.name()));
			out.add(Component.literal("Here: " + amount(r, here)).withStyle(ChatFormatting.GRAY));
			String all = this.field == null || !this.field.has(ore, this.x, this.z) ? "..." : (this.field.whole ? "" : "at least ") + amount(r, this.field.sum);
			out.add(Component.literal("Whole field: " + all).withStyle(ChatFormatting.GRAY));
		}

		return out;
	}

	/** What never runs out is told by how much it yields. */
	private static String amount(Protos.ResourceProto r, long n) {
		if (r.infinite()) {
			return String.format(Locale.ROOT, "%,d%%", n * 100 / Math.max(1, r.normal()));
		}

		return n < 100_000 ? String.format(Locale.ROOT, "%,d", n) : n < 1_000_000 ? n / 1000 + "k" : n < 1_000_000_000 ? String.format(Locale.ROOT, "%.2fM", Math.floor(n / 1e4) / 100)
				: String.format(Locale.ROOT, "%.2fG", Math.floor(n / 1e7) / 100);
	}
}
