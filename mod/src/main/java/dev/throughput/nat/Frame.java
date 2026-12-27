package dev.throughput.nat;

import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

/** A reusable copy of one render frame with typed access to its records. */
public final class Frame {
	final MemorySegment ptrOut = Arena.ofAuto().allocate(ValueLayout.ADDRESS);
	final MemorySegment lenOut = Arena.ofAuto().allocate(ValueLayout.JAVA_INT);
	private MemorySegment data = Arena.ofAuto().allocate(64 * 1024);

	public long tick;
	public int items;
	public int arms;
	public int anims;
	private long armBase;
	private long animBase;

	void set(MemorySegment src) {
		if (src.byteSize() > this.data.byteSize()) {
			this.data = Arena.ofAuto().allocate(src.byteSize() * 2);
		}

		MemorySegment.copy(src, 0, this.data, 0, src.byteSize());
		this.tick = this.data.get(Layout.I64, 0);
		this.items = this.data.get(Layout.I32, 8);
		this.arms = this.data.get(Layout.I32, 12);
		this.anims = this.data.get(Layout.I32, 16);
		this.armBase = Layout.FRAME_HEADER + (long) this.items * Layout.BELT_ITEM;
		this.animBase = this.armBase + (long) this.arms * Layout.ARM;
	}

	public void clear() {
		this.tick = 0;
		this.items = this.arms = this.anims = 0;
	}

	private static long item(int i) {
		return Layout.FRAME_HEADER + (long) i * Layout.BELT_ITEM;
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
