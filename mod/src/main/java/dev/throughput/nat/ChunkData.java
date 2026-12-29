package dev.throughput.nat;

import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import org.jspecify.annotations.Nullable;

/** Immutable tiles and static entities of one 32x32 sim chunk. */
public final class ChunkData {
	/**
	 * Position is the centre of the footprint as it lies on the tiles, in 1/256
	 * tile. A {@code span} above 0 replaces the footprint by a square that wide,
	 * for events about something whose exact outline is no longer known.
	 */
	public record Entity(int id, int proto, int x, int z, int dir, int quality, int shape, int span) {
		public Entity(int id, int proto, int x, int z, int dir, int quality, int shape) {
			this(id, proto, x, z, dir, quality, shape, 0);
		}

		public static Entity read(MemorySegment s, long o) {
			return new Entity(s.get(Layout.I32, o), Short.toUnsignedInt(s.get(Layout.U16, o + 4)), s.get(Layout.I32, o + 6),
					s.get(Layout.I32, o + 10), s.get(ValueLayout.JAVA_BYTE, o + 14), Byte.toUnsignedInt(s.get(ValueLayout.JAVA_BYTE, o + 15)),
					Short.toUnsignedInt(s.get(Layout.U16, o + 16)));
		}

		/** Quarter turns clockwise from north. */
		public int turns() {
			return (this.dir >> 2) & 3;
		}

		/** Only due east and west lie sideways; diagonals keep the north footprint. */
		private static boolean sideways(int dir) {
			return (dir & 7) == 4;
		}

		public int width(Protos.EntityProto p) {
			return this.span > 0 ? this.span : sideways(this.dir) ? p.h() : p.w();
		}

		public int depth(Protos.EntityProto p) {
			return this.span > 0 ? this.span : sideways(this.dir) ? p.w() : p.h();
		}

		/** Moves a position as built onto the tiles it covers, as the core does. */
		public Entity snapped(Protos.EntityProto p) {
			return new Entity(this.id, this.proto, snap(this.x, width(p)), snap(this.z, depth(p)), this.dir, this.quality, this.shape);
		}

		/** Covers any footprint up to {@code tiles} wide or deep around this centre. */
		public Entity widened(int tiles) {
			return new Entity(this.id, this.proto, this.x, this.z, this.dir, this.quality, this.shape, tiles + 2);
		}

		private static int snap(int c, int tiles) {
			int half = tiles * Layout.FX / 2;
			return Math.floorDiv(c - half + Layout.FX / 2, Layout.FX) * Layout.FX + half;
		}

		public int minX(Protos.EntityProto p) {
			return edge(this.x, width(p));
		}

		public int minZ(Protos.EntityProto p) {
			return edge(this.z, depth(p));
		}

		/** The first tile covered. What lies off the grid, as a crater's rim does, covers the tiles it would snap to. */
		private int edge(int c, int tiles) {
			return Math.floorDiv(c - tiles * Layout.FX / 2 + (this.span > 0 ? 0 : Layout.FX / 2), Layout.FX);
		}
	}

	/** What is left on one tile; {@code tile} is an {@link #index}. */
	public record Ore(int tile, int resource, int amount) {
	}

	/**
	 * A wire between two entities, positions being their centres in 1/256 tile and
	 * sides their connectors. {@code colour} is a {@code Layout.WIRE_*}. One that
	 * crosses into another chunk is in both, and {@code own} in one of them.
	 */
	public record Wire(int a, int b, int ax, int az, int bx, int bz, int aSide, int bSide, int colour, boolean own) {
	}

	/**
	 * A piece of track by its two ends, in 1/256 tile, with the directions out of
	 * it (0..15). {@code kind} is a {@code Layout.RAIL_*}. Every chunk a piece
	 * touches lists it.
	 */
	public record Rail(int entity, int ax, int az, int bx, int bz, int aDir, int bDir, boolean aHigh, boolean bHigh, int kind) {
	}

	/** What a train stop was painted, 0xRRGGBB. */
	public record Colour(int entity, int rgb) {
	}

	private static final Entity[] NONE = {};
	private static final Ore[] NO_ORE = {};
	private static final Wire[] NO_WIRES = {};
	private static final Rail[] NO_RAILS = {};
	private static final Colour[] NO_COLOURS = {};

	public final int cx;
	public final int cz;
	private final short @Nullable [] tiles;
	public final Entity[] entities;
	/** In tile order. */
	public final Ore[] ore;
	public final Wire[] wires;
	public final Rail[] rails;
	/** Only of those that were painted. */
	public final Colour[] colours;

	private ChunkData(int cx, int cz, short[] tiles, Entity[] entities, Ore[] ore, Wire[] wires, Rail[] rails, Colour[] colours) {
		this.cx = cx;
		this.cz = cz;
		this.tiles = tiles;
		this.entities = entities;
		this.ore = ore;
		this.wires = wires;
		this.rails = rails;
		this.colours = colours;
	}

	/** A chunk of nothing but ground: 1024 tile ids, row by row, or null for one the core does not have. */
	public static ChunkData bare(int cx, int cz, short @Nullable [] tiles) {
		return new ChunkData(cx, cz, tiles, NONE, NO_ORE, NO_WIRES, NO_RAILS, NO_COLOURS);
	}

	static ChunkData parse(int cx, int cz, MemorySegment s) {
		int n = Layout.CHUNK * Layout.CHUNK;

		if (s.byteSize() < n * 2L + 4) {
			return bare(cx, cz, null);
		}

		short[] tiles = new short[n];
		MemorySegment.copy(s, Layout.U16, 0, tiles, 0, n);
		Entity[] entities = new Entity[s.get(Layout.I32, n * 2L)];

		for (int i = 0; i < entities.length; i++) {
			entities[i] = Entity.read(s, n * 2L + 4 + (long) i * Layout.ENTITY);
		}

		long o = n * 2L + 4 + (long) entities.length * Layout.ENTITY;
		Ore[] ore = new Ore[s.get(Layout.I32, o)];
		o += 4;

		for (int i = 0; i < ore.length; i++, o += Layout.ORE) {
			ore[i] = new Ore(Short.toUnsignedInt(s.get(Layout.U16, o)), Short.toUnsignedInt(s.get(Layout.U16, o + 2)),
					s.get(Layout.I32, o + 4));
		}

		Wire[] wires = new Wire[s.get(Layout.I32, o)];
		o += 4;

		for (int i = 0; i < wires.length; i++, o += Layout.WIRE) {
			wires[i] = new Wire(s.get(Layout.I32, o), s.get(Layout.I32, o + 4), s.get(Layout.I32, o + 8), s.get(Layout.I32, o + 12),
					s.get(Layout.I32, o + 16), s.get(Layout.I32, o + 20), s.get(ValueLayout.JAVA_BYTE, o + 24),
					s.get(ValueLayout.JAVA_BYTE, o + 25), s.get(ValueLayout.JAVA_BYTE, o + 26), s.get(ValueLayout.JAVA_BYTE, o + 27) != 0);
		}

		Rail[] rails = new Rail[s.get(Layout.I32, o)];
		o += 4;

		for (int i = 0; i < rails.length; i++, o += Layout.RAIL) {
			int high = s.get(ValueLayout.JAVA_BYTE, o + 22);
			rails[i] = new Rail(s.get(Layout.I32, o), s.get(Layout.I32, o + 4), s.get(Layout.I32, o + 8), s.get(Layout.I32, o + 12),
					s.get(Layout.I32, o + 16), s.get(ValueLayout.JAVA_BYTE, o + 20), s.get(ValueLayout.JAVA_BYTE, o + 21), (high & 1) != 0,
					(high & 2) != 0, s.get(ValueLayout.JAVA_BYTE, o + 23));
		}

		Colour[] colours = new Colour[s.get(Layout.I32, o)];
		o += 4;

		for (int i = 0; i < colours.length; i++, o += Layout.COLOUR) {
			colours[i] = new Colour(s.get(Layout.I32, o), s.get(Layout.I32, o + 4));
		}

		return new ChunkData(cx, cz, tiles, entities, ore, wires, rails, colours);
	}

	/** Tile id at a world tile inside this chunk. */
	public int tile(int x, int z) {
		return this.tiles == null ? Layout.TILE_NONE : Short.toUnsignedInt(this.tiles[index(x, z)]);
	}

	public static int index(int x, int z) {
		return (z & 31) * 32 + (x & 31);
	}

	/** Per tile, 1 + the index into {@link #entities} of what covers it, or 0. */
	public short[] coverage(Protos protos) {
		short[] grid = new short[Layout.CHUNK * Layout.CHUNK];
		int x0 = this.cx * 32;
		int z0 = this.cz * 32;

		for (int i = 0; i < this.entities.length; i++) {
			Entity e = this.entities[i];
			Protos.EntityProto p = protos.entity(e.proto());

			if (p == null) {
				continue;
			}

			int minX = e.minX(p);
			int minZ = e.minZ(p);

			for (int z = Math.max(minZ, z0); z < Math.min(minZ + e.depth(p), z0 + 32); z++) {
				for (int x = Math.max(minX, x0); x < Math.min(minX + e.width(p), x0 + 32); x++) {
					grid[index(x, z)] = (short) (i + 1);
				}
			}
		}

		return grid;
	}
}
