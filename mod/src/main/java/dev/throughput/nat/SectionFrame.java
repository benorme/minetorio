package dev.throughput.nat;

import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import org.jspecify.annotations.Nullable;

/**
 * What moves in view, one {@link Section} per sim chunk. Updating it copies only
 * the records that changed since the last update, so a reader that keeps what it
 * made of a section has to look again only when {@link Section#version} moved.
 */
public final class SectionFrame {
	/** One chunk. The object stays the same while the chunk is in view. */
	public static final class Section {
		private static final MemorySegment NOTHING = MemorySegment.ofArray(new byte[0]);

		public final int cx;
		public final int cz;
		/** Changes with any of its records. */
		public int version;
		/** {@code Layout.SECTION_*}, and bit {@code 1 << kind} if records of that kind move. */
		public int flags;
		private final int[] versions = new int[Layout.KINDS];
		private final int[] counts = new int[Layout.KINDS];
		private final MemorySegment[] records = new MemorySegment[Layout.KINDS];

		private Section(int cx, int cz) {
			this.cx = cx;
			this.cz = cz;
			java.util.Arrays.fill(this.records, NOTHING);
		}

		/** Version of one kind of record, a {@code Layout.KIND_*}. */
		public int version(int kind) {
			return this.versions[kind];
		}

		public int count(int kind) {
			return this.counts[kind];
		}

		/** Whether some record of the kind will be different next tick. */
		public boolean moves(int kind) {
			return (this.flags >> kind & 1) != 0;
		}

		/** All records of a kind, packed as {@code layout.rs} describes them. */
		public MemorySegment records(int kind) {
			return this.records[kind].asSlice(0, (long) this.counts[kind] * SIZE[kind]);
		}

		/** A field of record {@code i} by its offset in the record. */
		public int i32(int kind, int i, int offset) {
			return this.records[kind].get(Layout.I32, (long) i * SIZE[kind] + offset);
		}

		public int i16(int kind, int i, int offset) {
			return this.records[kind].get(Layout.U16, (long) i * SIZE[kind] + offset);
		}

		public int u16(int kind, int i, int offset) {
			return i16(kind, i, offset) & 0xFFFF;
		}

		public int u8(int kind, int i, int offset) {
			return this.records[kind].get(ValueLayout.JAVA_BYTE, (long) i * SIZE[kind] + offset) & 0xFF;
		}

		public Carriage carriage(int i) {
			int k = Layout.KIND_CARRIAGES;
			return new Carriage(i32(k, i, 0), i32(k, i, 4), i32(k, i, 8), i32(k, i, 12), u16(k, i, 16), i16(k, i, 18), u16(k, i, 20),
					u8(k, i, 22), u8(k, i, 23), i16(k, i, 24), i16(k, i, 26), i16(k, i, 28), i32(k, i, 32));
		}

		public Robot robot(int i) {
			int k = Layout.KIND_ROBOTS;
			return new Robot(i32(k, i, 0), i32(k, i, 4), i32(k, i, 8), i32(k, i, 12), i32(k, i, 16), i16(k, i, 20), i16(k, i, 22),
					u16(k, i, 24), u16(k, i, 26), u8(k, i, 28), u8(k, i, 29), u8(k, i, 30), u8(k, i, 31));
		}

		public Creature creature(int i) {
			int k = Layout.KIND_CREATURES;
			return new Creature(i32(k, i, 0), u8(k, i, 6), u16(k, i, 4), u8(k, i, 7), i32(k, i, 8), i32(k, i, 12), i16(k, i, 16), i16(k, i, 18),
					u16(k, i, 20), u8(k, i, 22), u8(k, i, 23), u16(k, i, 24), u16(k, i, 26));
		}

		public int creatureProto(int i) {
			return u16(Layout.KIND_CREATURES, i, 4);
		}

		public Shot shot(int i) {
			int k = Layout.KIND_SHOTS;
			return new Shot(i32(k, i, 0), u16(k, i, 28), u8(k, i, 30), i32(k, i, 4), i32(k, i, 8), i32(k, i, 12), i32(k, i, 16), i32(k, i, 20),
					i32(k, i, 24));
		}

		public Beam beam(int i) {
			int k = Layout.KIND_BEAMS;
			return new Beam(u16(k, i, 20), i32(k, i, 0), i32(k, i, 4), i32(k, i, 8), i32(k, i, 12), i32(k, i, 16));
		}
	}

	/**
	 * A carriage, by its middle in 1/256 tile. {@code train} is its first carriage,
	 * {@code orientation} where its own front points (65536 a turn, 0 north),
	 * {@code speed} towards that front, {@code height} 0 to 255 for elevated.
	 * {@code front} and {@code back} are how the track runs under its two joints,
	 * clockwise from its orientation, {@code tilt} how much its front points up.
	 * {@code colour} is 0xRRGGBB, or -1 if nobody painted it.
	 */
	public record Carriage(int entity, int train, int x, int z, int orientation, int speed, int proto, int height, int quality, int front, int back,
			int tilt, int colour) {
	}

	/**
	 * A robot in the air. Positions in 1/256 tile, {@code to} being the end of its
	 * leg; velocity in the same unit per tick; {@code cargo} is NO_ITEM for none.
	 */
	public record Robot(int id, int x, int z, int toX, int toZ, int vx, int vz, int item, int cargo, int cargoQuality, int cargoCount,
			int kind, int state) {
	}

	/**
	 * A creature. {@code body} is used again after a death, then with another
	 * {@code life}, 0 to 255; one below 0 only stands there to be looked at, without the rest of its row.
	 * Position in 1/256 tile, velocity in the same unit per tick,
	 * {@code facing} 65536 a turn from north clockwise, {@code state} a
	 * {@code Layout.CREATURE_*}, {@code health} 1 to 255 for whole. While it strikes, {@code next} is
	 * the low half of the tick of its next blow and {@code pause} the ticks from one to the next.
	 */
	public record Creature(int body, int life, int proto, int force, int x, int z, int vx, int vz, int facing, int state, int health, int next, int pause) {
	}

	/**
	 * A projectile in the air, on a straight line between its ends. {@code depart}
	 * and {@code arrive} are the low halves of ticks.
	 */
	public record Shot(int id, int spec, int force, int fromX, int fromZ, int toX, int toZ, int depart, int arrive) {
		/** How much of its way is behind it at {@code tick}, 0 to 1. */
		public float progress(long tick, float partial) {
			int whole = Math.max(1, this.arrive - this.depart);
			return Math.clamp(((int) tick - this.depart + partial) / whole, 0F, 1F);
		}
	}

	/** A shot that hit at once, fired in {@code tick}, the low half of one. */
	public record Beam(int spec, int fromX, int fromZ, int toX, int toZ, int tick) {
		/** Whether it was fired after {@code seen}, the tick of the last frame read. */
		public boolean since(long seen) {
			return this.tick - (int) seen > 0;
		}
	}

	private static final int[] SIZE = {Layout.BELT_ITEM, Layout.ARM, Layout.ANIM, Layout.ROBOT, Layout.CARRIAGE, Layout.SIGNAL, Layout.STALL, Layout.CREATURE,
			Layout.SHOT, Layout.BEAM, 1, 1};

	final MemorySegment ptrOut = Arena.ofAuto().allocate(ValueLayout.ADDRESS);
	final MemorySegment lenOut = Arena.ofAuto().allocate(ValueLayout.JAVA_INT);

	public long tick;
	public int surface = -1;
	/** Chunks around the centre, for arms and machines and for belt items. */
	public int near;
	public int itemRadius;
	/** North to south, west to east; {@code 2 * near + 1} to a row. */
	public Section[] sections = {};
	/** Bytes copied by the last update. */
	public long copied;

	public void clear() {
		this.tick = 0;
		this.surface = -1;
		this.sections = new Section[0];
	}

	/** The section of a chunk, or null out of view. */
	public @Nullable Section at(int cx, int cz) {
		if (this.sections.length == 0) {
			return null;
		}

		int side = 2 * this.near + 1;
		int x = cx - this.sections[0].cx;
		int z = cz - this.sections[0].cz;
		return x < 0 || z < 0 || x >= side || z >= side ? null : this.sections[z * side + x];
	}

	public int total(int kind) {
		int n = 0;

		for (Section s : this.sections) {
			n += s.counts[kind];
		}

		return n;
	}

	void update(MemorySegment src) {
		int surface = Short.toUnsignedInt(src.get(Layout.U16, 64));
		int near = Short.toUnsignedInt(src.get(Layout.U16, 66));
		int n = src.byteSize() < Layout.FRAME_HEADER ? 0 : src.get(Layout.I32, 56);
		Section[] next = new Section[n];
		this.copied = 0;

		for (int i = 0; i < n; i++) {
			long e = Layout.FRAME_HEADER + (long) i * Layout.SECTION;
			int cx = src.get(Layout.I32, e);
			int cz = src.get(Layout.I32, e + 4);
			Section old = surface == this.surface ? at(cx, cz) : null;
			Section s = old != null ? old : new Section(cx, cz);
			s.flags = src.get(Layout.I32, e + 12);

			if (old == null || s.version != src.get(Layout.I32, e + 8)) {
				s.version = src.get(Layout.I32, e + 8);
				copy(src, e + 16, s);
			}

			next[i] = s;
		}

		this.sections = next;
		this.surface = surface;
		this.near = near;
		this.itemRadius = Short.toUnsignedInt(src.get(Layout.U16, 68));
		this.tick = src.get(Layout.I64, 0);
	}

	private void copy(MemorySegment src, long entry, Section s) {
		for (int k = 0; k < Layout.KINDS; k++, entry += 12) {
			int version = src.get(Layout.I32, entry);

			// A section just made has version 0, which the core never uses.
			if (version != s.versions[k]) {
				int count = src.get(Layout.I32, entry + 8);
				long size = (long) count * SIZE[k];

				if (s.records[k].byteSize() < size) {
					s.records[k] = MemorySegment.ofArray(new byte[(int) (size + size / 4)]);
				}

				MemorySegment.copy(src, Integer.toUnsignedLong(src.get(Layout.I32, entry + 4)), s.records[k], 0, size);
				s.counts[k] = count;
				s.versions[k] = version;
				this.copied += size;
			}
		}
	}
}
