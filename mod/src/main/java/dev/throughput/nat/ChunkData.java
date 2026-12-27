package dev.throughput.nat;

import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

/** Immutable tiles and static entities of one 32x32 sim chunk. */
public final class ChunkData {
	/** Position is the footprint centre in 1/256 tile. */
	public record Entity(int id, int proto, int x, int z, int dir, int quality, int shape) {
		public static Entity read(MemorySegment s, long o) {
			return new Entity(s.get(Layout.I32, o), Short.toUnsignedInt(s.get(Layout.U16, o + 4)), s.get(Layout.I32, o + 6),
					s.get(Layout.I32, o + 10), s.get(ValueLayout.JAVA_BYTE, o + 14), s.get(ValueLayout.JAVA_BYTE, o + 15),
					Short.toUnsignedInt(s.get(Layout.U16, o + 16)));
		}

		/** Quarter turns clockwise from north. */
		public int turns() {
			return (this.dir >> 2) & 3;
		}

		public int width(Protos.EntityProto p) {
			return (turns() & 1) == 0 ? p.w() : p.h();
		}

		public int depth(Protos.EntityProto p) {
			return (turns() & 1) == 0 ? p.h() : p.w();
		}

		public int minX(Protos.EntityProto p) {
			return Math.floorDiv(this.x - width(p) * Layout.FX / 2, Layout.FX);
		}

		public int minZ(Protos.EntityProto p) {
			return Math.floorDiv(this.z - depth(p) * Layout.FX / 2, Layout.FX);
		}
	}

	private static final Entity[] NONE = {};

	public final int cx;
	public final int cz;
	private final short[] tiles;
	public final Entity[] entities;

	private ChunkData(int cx, int cz, short[] tiles, Entity[] entities) {
		this.cx = cx;
		this.cz = cz;
		this.tiles = tiles;
		this.entities = entities;
	}

	static ChunkData parse(int cx, int cz, MemorySegment s) {
		int n = Layout.CHUNK * Layout.CHUNK;

		if (s.byteSize() < n * 2L + 4) {
			return new ChunkData(cx, cz, null, NONE);
		}

		short[] tiles = new short[n];
		MemorySegment.copy(s, Layout.U16, 0, tiles, 0, n);
		Entity[] entities = new Entity[s.get(Layout.I32, n * 2L)];

		for (int i = 0; i < entities.length; i++) {
			entities[i] = Entity.read(s, n * 2L + 4 + (long) i * Layout.ENTITY);
		}

		return new ChunkData(cx, cz, tiles, entities);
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
