package dev.throughput.nat;

import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.jspecify.annotations.Nullable;

/**
 * Land made up from a seed, by the core but without a world of it. The same settings give the same land, whenever and
 * in whatever order one asks; any thread may ask. Lengths are tiles, counted from where a player starts, and a rectangle
 * goes from {@code x0}, {@code z0} up to but not onto {@code x1}, {@code z1}.
 */
public final class Land {
	/** What lies in the ground, numbered as the core does. */
	public enum Ore {
		IRON("iron-ore"), COPPER("copper-ore"), COAL("coal"), STONE("stone"), URANIUM("uranium-ore"),
		/** Has wells and no tiles. */
		OIL("crude-oil");

		private static final Ore[] ALL = values();
		/** As the prototypes call it. */
		public final String resource;

		Ore(String resource) {
			this.resource = resource;
		}
	}

	/** Places to an area, the area of each and the content of a tile, in 1/256 of an ordinary map. No size or no frequency is none of it. */
	public record Dial(int frequency, int size, int richness) {
		public static final Dial USUAL = new Dial(256, 256, 256);
		public static final Dial NONE = new Dial(0, 0, 0);
	}

	/**
	 * {@code ores} and {@code least} are by {@link Ore}. No patch has its middle nearer to the start than its {@code least}, but for those
	 * a player begins with; 0 leaves it to the land, which puts none of them close by either. {@code generation} says whose
	 * numbers it is made with: a world goes on with those it was begun with, a new one takes {@link Layout#LAND_NEWEST}.
	 */
	public record Settings(long seed, List<Dial> ores, List<Integer> least, Dial water, Dial trees, Dial cliffs, Dial nests, int generation) {
		private static final List<Integer> ANYWHERE = Collections.nCopies(Layout.LAND_KINDS, 0);

		public Settings {
			ores = List.copyOf(ores);
			least = List.copyOf(least);

			if (ores.size() != Layout.LAND_KINDS || least.size() != Layout.LAND_KINDS) {
				throw new IllegalArgumentException(ores.size() + " kinds of ore, " + least.size() + " distances");
			}
		}

		public static Settings usual(long seed) {
			Dial d = Dial.USUAL;
			return new Settings(seed, Collections.nCopies(Layout.LAND_KINDS, d), ANYWHERE, d, d, d, d, Layout.LAND_NEWEST);
		}

		/** As the core takes them. */
		public byte[] bytes() {
			ByteBuffer b = ByteBuffer.allocate(Layout.LAND_SETTINGS).order(ByteOrder.LITTLE_ENDIAN).putLong(this.seed);
			List<Dial> dials = new ArrayList<>(this.ores);
			dials.addAll(List.of(this.water, this.trees, this.cliffs, this.nests));

			for (Dial d : dials) {
				for (int v : new int[] {d.frequency, d.size, d.richness}) {
					b.putShort((short) Math.clamp(v, 0, 0xFFFF));
				}
			}

			this.least.forEach(v -> b.putShort((short) Math.clamp(v, 0, 0xFFFF)));
			b.putShort((short) this.generation);
			return b.array();
		}

		/** The same, with none of an ore nearer than so many tiles. */
		public Settings withLeast(Ore ore, int tiles) {
			List<Integer> far = new ArrayList<>(this.least);
			far.set(ore.ordinal(), tiles);
			return new Settings(this.seed, this.ores, far, this.water, this.trees, this.cliffs, this.nests, this.generation);
		}

		/** The same, with the numbers of a world begun with those. */
		public Settings of(int generation) {
			return new Settings(this.seed, this.ores, this.least, this.water, this.trees, this.cliffs, this.nests, generation);
		}
	}

	/** Its middle, and how far from that anything of it is at most. {@code first}: one of those a player begins with. */
	public record Patch(long id, Ore ore, int x, int z, int reach, boolean first) {
	}

	/** Its middle, and what it yields in percent of a usual one. */
	public record Well(int x, int z, int percent) {
	}

	/** 32 by 32 tiles, row by row. {@code kinds} are the numbers of {@link Ore} plus one, or 0. */
	public record Ground(byte[] kinds, int[] amounts, List<Well> wells) {
		public @Nullable Ore ore(int tile) {
			return this.kinds[tile] == 0 ? null : Ore.ALL[this.kinds[tile] - 1];
		}
	}

	private static final int TILES = Layout.CHUNK * Layout.CHUNK;
	/** Room for so many patches or wells at first. */
	private static final int SOME = 16;

	private interface Call {
		int into(MemorySegment out);
	}

	private final Native core = NativeWorld.library();
	private final MemorySegment settings;
	private final int[] reach = new int[Layout.LAND_KINDS];
	private final List<Integer> least;

	public Land(Settings s) {
		this.settings = MemorySegment.ofArray(s.bytes());
		this.least = s.least;
		checked(this.core.landReach(this.settings, MemorySegment.ofArray(this.reach)));
	}

	/** The most that {@link Patch#reach} is for one of these. */
	public int reach(Ore ore) {
		return this.reach[ore.ordinal()];
	}

	/** As the settings have it: none of these has its middle nearer to the start, but for the one a player begins with. */
	public int least(Ore ore) {
		return this.least.get(ore.ordinal());
	}

	/** Those that may reach into a rectangle. */
	public List<Patch> patches(int x0, int z0, int x1, int z1) {
		MemorySegment m = records(Layout.LAND_PATCH, out -> this.core.landPatches(this.settings, x0, z0, x1, z1, out));
		List<Patch> out = new ArrayList<>();

		for (long o = 0; o < m.byteSize(); o += Layout.LAND_PATCH) {
			out.add(new Patch(m.get(Layout.I64, o), Ore.ALL[m.get(ValueLayout.JAVA_BYTE, o + 20)], m.get(Layout.I32, o + 8), m.get(Layout.I32, o + 12),
					m.get(Layout.I32, o + 16), m.get(ValueLayout.JAVA_BYTE, o + 21) != 0));
		}

		return out;
	}

	/**
	 * One patch alone, whatever else lies there. {@code amounts} gets what is in each tile of the rectangle, row by row, 0 where it has
	 * nothing; the wells of it in the rectangle come back.
	 */
	public List<Well> patch(Patch p, int x0, int z0, int x1, int z1, int[] amounts) {
		if (amounts.length < (x1 - x0) * (z1 - z0)) {
			throw new IllegalArgumentException("Too small for the rectangle");
		}

		return wells(out -> this.core.landPatch(this.settings, p.id, x0, z0, x1, z1, MemorySegment.ofArray(amounts), out));
	}

	/** Everything in a sim chunk. Where patches meet, a tile belongs to the richer. */
	public Ground chunk(int cx, int cz) {
		byte[] kinds = new byte[TILES];
		int[] amounts = new int[TILES];
		return new Ground(kinds, amounts, wells(out -> this.core.landChunk(this.settings, cx, cz, MemorySegment.ofArray(kinds), MemorySegment.ofArray(amounts), out)));
	}

	private List<Well> wells(Call call) {
		MemorySegment m = records(Layout.LAND_WELL, call);

		if (m.byteSize() == 0) {
			return List.of();
		}

		List<Well> out = new ArrayList<>();

		for (long o = 0; o < m.byteSize(); o += Layout.LAND_WELL) {
			out.add(new Well(m.get(Layout.I32, o), m.get(Layout.I32, o + 4), m.get(Layout.I32, o + 8)));
		}

		return out;
	}

	private MemorySegment records(int size, Call call) {
		for (int room = SOME;; room *= 4) {
			MemorySegment out = MemorySegment.ofArray(new byte[room * size]);
			int n = call.into(out);

			if (n != Layout.E_SMALL) {
				return out.asSlice(0, checked(n));
			}
		}
	}

	private int checked(int n) {
		if (n < 0) {
			throw new IllegalArgumentException(this.core.lastError());
		}

		return n;
	}
}
