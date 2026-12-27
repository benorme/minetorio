package dev.throughput.client;

/** Everything that moves at one tick. Units are those of the C ABI's frame. */
public interface SimFrame {
	long tick();

	int items();

	int itemX(int i);

	int itemZ(int i);

	int itemY(int i);

	int itemId(int i);

	int itemVx(int i);

	int itemVz(int i);

	int arms();

	int armEntity(int i);

	int armRot(int i);

	int armExt(int i);

	int armItem(int i);

	int anims();

	int animEntity(int i);

	int animState(int i);

	int animProgress(int i);

	/** Heading of a gun in turns clockwise from north. The core has none yet. */
	default float aim(int entity) {
		return 0;
	}

	/** Tiles a vehicle or creature has moved. The core has none yet. */
	default float travel(int entity) {
		return 0;
	}
}
