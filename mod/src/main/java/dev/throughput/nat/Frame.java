package dev.throughput.nat;

import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

/**
 * One render frame as three flat lists. A stopgap over {@link SectionFrame} for
 * readers that do not know sections yet: it copies every record in view, every
 * time, and leaves out robots.
 */
public final class Frame {
	final SectionFrame sections = new SectionFrame();
	private MemorySegment data = Arena.ofAuto().allocate(64 * 1024);

	public long tick;
	public int items;
	public int arms;
	public int anims;
	private long armBase;
	private long animBase;

	/** Lays the sections end to end. */
	void flatten() {
		SectionFrame f = this.sections;
		this.tick = f.tick;
		this.items = f.total(Layout.KIND_ITEMS);
		this.arms = f.total(Layout.KIND_ARMS);
		this.anims = f.total(Layout.KIND_ANIMS);
		this.armBase = (long) this.items * Layout.BELT_ITEM;
		this.animBase = this.armBase + (long) this.arms * Layout.ARM;
		long size = this.animBase + (long) this.anims * Layout.ANIM;

		if (size > this.data.byteSize()) {
			this.data = Arena.ofAuto().allocate(size * 2);
		}

		long o = 0;

		for (int kind = Layout.KIND_ITEMS; kind <= Layout.KIND_ANIMS; kind++) {
			for (SectionFrame.Section s : f.sections) {
				MemorySegment r = s.records(kind);
				MemorySegment.copy(r, 0, this.data, o, r.byteSize());
				o += r.byteSize();
			}
		}
	}

	public void clear() {
		this.tick = 0;
		this.items = this.arms = this.anims = 0;
		this.sections.clear();
	}

	private static long item(int i) {
		return (long) i * Layout.BELT_ITEM;
	}

	public int itemX(int i) {
		return this.data.get(Layout.I32, item(i));
	}

	public int itemZ(int i) {
		return this.data.get(Layout.I32, item(i) + 4);
	}

	/** Nominal, always {@code BELT_ITEM_Y}: the core knows no heights. */
	public int itemY(int i) {
		return this.data.get(Layout.U16, item(i) + 8);
	}

	public int itemId(int i) {
		return Short.toUnsignedInt(this.data.get(Layout.U16, item(i) + 10));
	}

	public int itemVx(int i) {
		return this.data.get(ValueLayout.JAVA_BYTE, item(i) + 14);
	}

	public int itemVz(int i) {
		return this.data.get(ValueLayout.JAVA_BYTE, item(i) + 15);
	}

	private long arm(int i) {
		return this.armBase + (long) i * Layout.ARM;
	}

	public int armEntity(int i) {
		return this.data.get(Layout.I32, arm(i));
	}

	public int armX(int i) {
		return this.data.get(Layout.I32, arm(i) + 4);
	}

	public int armZ(int i) {
		return this.data.get(Layout.I32, arm(i) + 8);
	}

	public int armRot(int i) {
		return Short.toUnsignedInt(this.data.get(Layout.U16, arm(i) + 12));
	}

	public int armExt(int i) {
		return Short.toUnsignedInt(this.data.get(Layout.U16, arm(i) + 14));
	}

	public int armItem(int i) {
		return Short.toUnsignedInt(this.data.get(Layout.U16, arm(i) + 16));
	}

	/** A {@code Layout.ARM_*}. */
	public int armState(int i) {
		return Byte.toUnsignedInt(this.data.get(ValueLayout.JAVA_BYTE, arm(i) + 20));
	}

	private long anim(int i) {
		return this.animBase + (long) i * Layout.ANIM;
	}

	public int animEntity(int i) {
		return this.data.get(Layout.I32, anim(i));
	}

	public int animState(int i) {
		return Byte.toUnsignedInt(this.data.get(ValueLayout.JAVA_BYTE, anim(i) + 4));
	}

	public int animProgress(int i) {
		return Byte.toUnsignedInt(this.data.get(ValueLayout.JAVA_BYTE, anim(i) + 5));
	}

	/** A {@code Layout.STATUS_*}, for lamps. */
	public int animStatus(int i) {
		return Byte.toUnsignedInt(this.data.get(ValueLayout.JAVA_BYTE, anim(i) + 6));
	}

	/** Speed its power allows, 255 for full. */
	public int animPower(int i) {
		return Byte.toUnsignedInt(this.data.get(ValueLayout.JAVA_BYTE, anim(i) + 7));
	}
}
