package dev.throughput.nat;

import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.List;
import org.jspecify.annotations.Nullable;

/**
 * One entity as a GUI shows it. A screen that knows nothing of its class can
 * still show {@code status}, the inventories, and every fact by its unit.
 *
 * @param entityClass a {@code Layout.CLASS_*}
 * @param state a {@code Layout.STATE_*, DRILL_*, LAB_*} or {@code ARM_*}, by class
 * @param progress of the current job, 0..65535
 * @param recipe -1 for none
 * @param energy a {@code Layout.ENERGY_*}
 * @param bonusProgress towards a free extra craft, basis points
 * @param clockRate speed its power network allows, 0..65535
 * @param craftLen time per craft at full power, in 1/2^20 tick
 * @param draw electric draw at full power, micro-joules per tick
 * @param status a {@code Layout.STATUS_*}, whatever the class
 */
public record EntityDetail(int surface, ChunkData.Entity entity, int entityClass, int state, int progress, int recipe, int recipeQuality,
		int energy, int bonusProgress, int cycles, int clockRate, int force, long craftLen, long draw, int status, List<Inventory> inventories,
		List<Fact> facts, List<Raw> parts) {
	/** A {@link Part} as sent. */
	public record Raw(int tag, byte[] bytes) {
	}

	/** {@code item} is -1 when empty; with a count of 0 the slot is reserved for it. */
	public record Slot(int item, int quality, int count, int filter) {
	}

	/** {@code flags} are {@code Layout.INV_*}. */
	public record Inventory(int role, int flags, int bar, List<Slot> slots) {
		public boolean is(int flag) {
			return (this.flags & flag) != 0;
		}
	}

	/** {@code key} is a {@code Layout.FACT_*}, {@code unit} a {@code Layout.UNIT_*}. */
	public record Fact(int key, int unit, long value) {
	}

	/** The first fact with this key, or {@code otherwise}. */
	public long fact(int key, long otherwise) {
		for (Fact f : this.facts) {
			if (f.key == key) {
				return f.value;
			}
		}

		return otherwise;
	}

	/** Decodes a part afresh, so the caller may change it; null if the core sent none. */
	public <T> @Nullable T part(Part<T> part) {
		for (Raw r : this.parts) {
			if (r.tag == part.tag()) {
				return part.read().apply(new Bytes.In(r.bytes));
			}
		}

		return null;
	}

	public boolean has(Part<?> part) {
		return this.parts.stream().anyMatch(r -> r.tag == part.tag());
	}

	/** The inventory with this {@code Layout.ROLE_*}, or null. */
	public @Nullable Inventory inventory(int role) {
		for (Inventory i : this.inventories) {
			if (i.role == role) {
				return i;
			}
		}

		return null;
	}

	private static int u8(MemorySegment s, long o) {
		return Byte.toUnsignedInt(s.get(ValueLayout.JAVA_BYTE, o));
	}

	private static int u16(MemorySegment s, long o) {
		return Short.toUnsignedInt(s.get(Layout.U16, o));
	}

	private static int id(MemorySegment s, long o) {
		int id = u16(s, o);
		return id == 0xFFFF ? -1 : id;
	}

	static EntityDetail parse(MemorySegment s) {
		Inventory[] inventories = new Inventory[u8(s, 39)];
		long o = u16(s, 0);

		for (int i = 0; i < inventories.length; i++) {
			Slot[] slots = new Slot[u16(s, o + 4)];
			long p = o + Layout.INVENTORY;

			for (int k = 0; k < slots.length; k++, p += Layout.SLOT) {
				slots[k] = new Slot(id(s, p), u8(s, p + 2), s.get(Layout.I32, p + 4), id(s, p + 8));
			}

			inventories[i] = new Inventory(u8(s, o), u8(s, o + 1), u16(s, o + 2), List.of(slots));
			o = p;
		}

		Fact[] facts = new Fact[u16(s, o)];
		o += 2;

		for (int i = 0; i < facts.length; i++, o += Layout.FACT) {
			facts[i] = new Fact(u16(s, o), u8(s, o + 2), s.get(Layout.I64, o + 4));
		}

		return new EntityDetail(u16(s, 2), ChunkData.Entity.read(s, 4), u8(s, 22), u8(s, 23), u16(s, 24), id(s, 26), u8(s, 28), u8(s, 29),
				u16(s, 30), s.get(Layout.I32, 32), u16(s, 36), u8(s, 38), s.get(Layout.I64, 40), s.get(Layout.I64, 48), u8(s, 56),
				List.of(inventories), List.of(facts), parts(s, o));
	}

	/** Parts from {@code o} to the end. */
	static List<Raw> parts(MemorySegment s, long o) {
		Raw[] parts = new Raw[o + 2 <= s.byteSize() ? u16(s, o) : 0];
		o += 2;

		for (int i = 0; i < parts.length; i++) {
			int len = s.get(Layout.I32, o + 2);
			parts[i] = new Raw(u16(s, o), s.asSlice(o + 6, len).toArray(ValueLayout.JAVA_BYTE));
			o += 6 + len;
		}

		return List.of(parts);
	}
}
