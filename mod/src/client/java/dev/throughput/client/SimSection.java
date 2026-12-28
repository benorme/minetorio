package dev.throughput.client;

import dev.throughput.nat.Layout;
import dev.throughput.nat.SectionFrame;

/** What moves in one sim chunk. Kinds are {@code Layout.KIND_*}. */
public interface SimSection {
	int cx();

	int cz();

	/** Changes with any record of the kind. */
	int version(int kind);

	int count(int kind);

	int itemX(int i);

	int itemZ(int i);

	int itemId(int i);

	int itemVx(int i);

	int itemVz(int i);

	int armEntity(int i);

	int armRot(int i);

	int armExt(int i);

	int armItem(int i);

	/** A {@code Layout.ARM_*}. */
	int armState(int i);

	int animEntity(int i);

	int animState(int i);

	int animProgress(int i);

	/** Speed its power allows, 255 for full. */
	int animPower(int i);

	SectionFrame.Robot robot(int i);

	SectionFrame.Carriage carriage(int i);

	SectionFrame.Creature creature(int i);

	int creatureProto(int i);

	SectionFrame.Shot shot(int i);

	SectionFrame.Beam beam(int i);

	int signalEntity(int i);

	/** A {@code Layout.SIGNAL_*}. */
	int signalState(int i);

	/** A belt piece whose items have stood for a while. */
	int stallEntity(int i);

	/** The core's own. */
	record Native(SectionFrame.Section of) implements SimSection {
		@Override
		public int cx() {
			return this.of.cx;
		}

		@Override
		public int cz() {
			return this.of.cz;
		}

		@Override
		public int version(int kind) {
			return this.of.version(kind);
		}

		@Override
		public int count(int kind) {
			return this.of.count(kind);
		}

		@Override
		public int itemX(int i) {
			return this.of.i32(Layout.KIND_ITEMS, i, 0);
		}

		@Override
		public int itemZ(int i) {
			return this.of.i32(Layout.KIND_ITEMS, i, 4);
		}

		@Override
		public int itemId(int i) {
			return this.of.u16(Layout.KIND_ITEMS, i, 10);
		}

		@Override
		public int itemVx(int i) {
			return (byte) this.of.u8(Layout.KIND_ITEMS, i, 14);
		}

		@Override
		public int itemVz(int i) {
			return (byte) this.of.u8(Layout.KIND_ITEMS, i, 15);
		}

		@Override
		public int armEntity(int i) {
			return this.of.i32(Layout.KIND_ARMS, i, 0);
		}

		@Override
		public int armRot(int i) {
			return this.of.u16(Layout.KIND_ARMS, i, 12);
		}

		@Override
		public int armExt(int i) {
			return this.of.u16(Layout.KIND_ARMS, i, 14);
		}

		@Override
		public int armItem(int i) {
			return this.of.u16(Layout.KIND_ARMS, i, 16);
		}

		@Override
		public int armState(int i) {
			return this.of.u8(Layout.KIND_ARMS, i, 20);
		}

		@Override
		public int animEntity(int i) {
			return this.of.i32(Layout.KIND_ANIMS, i, 0);
		}

		@Override
		public int animState(int i) {
			return this.of.u8(Layout.KIND_ANIMS, i, 4);
		}

		@Override
		public int animProgress(int i) {
			return this.of.u8(Layout.KIND_ANIMS, i, 5);
		}

		@Override
		public int animPower(int i) {
			return this.of.u8(Layout.KIND_ANIMS, i, 7);
		}

		@Override
		public SectionFrame.Robot robot(int i) {
			return this.of.robot(i);
		}

		@Override
		public SectionFrame.Carriage carriage(int i) {
			return this.of.carriage(i);
		}

		@Override
		public SectionFrame.Creature creature(int i) {
			return this.of.creature(i);
		}

		@Override
		public int creatureProto(int i) {
			return this.of.creatureProto(i);
		}

		@Override
		public SectionFrame.Shot shot(int i) {
			return this.of.shot(i);
		}

		@Override
		public SectionFrame.Beam beam(int i) {
			return this.of.beam(i);
		}

		@Override
		public int signalEntity(int i) {
			return this.of.i32(Layout.KIND_SIGNALS, i, 0);
		}

		@Override
		public int signalState(int i) {
			return this.of.u8(Layout.KIND_SIGNALS, i, 4);
		}

		@Override
		public int stallEntity(int i) {
			return this.of.i32(Layout.KIND_STALLS, i, 0);
		}
	}
}
