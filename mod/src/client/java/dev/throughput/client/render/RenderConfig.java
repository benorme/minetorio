package dev.throughput.client.render;

import net.minecraft.util.LightCoordsUtil;

/** Reach of the moving layer. Constants until there is a settings screen. */
final class RenderConfig {
	/** Sim chunks around the camera's own in which anything moves: 96 to 128 tiles. */
	static final int NEAR_CHUNKS = 3;
	/** The same for items on belts. */
	static final int ITEM_CHUNKS = 2;
	/** Freely turning parts (gears, fans, augers) are left out beyond this many tiles. */
	static final float SPIN_DISTANCE = 48;
	/** Items on belts are left out beyond this many tiles: a few pixels wide, and most of the work. */
	static final float ITEM_DISTANCE = 80;
	/** Up to here they are full size. */
	static final float ITEM_FULL = 56;
	static final float LABEL_DISTANCE = 64;
	static final int FULL_BRIGHT = LightCoordsUtil.pack(15, 15);

	private RenderConfig() {
	}
}
