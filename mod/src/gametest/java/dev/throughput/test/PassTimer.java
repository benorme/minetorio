package dev.throughput.test;

import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.renderpearl.api.commands.GpuQueryPool;
import java.util.Arrays;
import java.util.OptionalLong;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import org.jspecify.annotations.Nullable;

/**
 * Times a part of the picture on the graphics chip: of the game's main pass the terrain
 * and all that moves, without sky, screens or handing the picture over; of the Alt view
 * its marks. The game's own timer covers the whole frame, waiting included. Render thread.
 */
public final class PassTimer {
	/** Around the marks of the Alt view, told by a mixin. */
	public static @Nullable PassTimer marks;

	private static final int SLOTS = 6;

	private final boolean[] asked = new boolean[SLOTS];
	private final long[] took = new long[1 << 16];
	private @Nullable GpuQueryPool pool;
	private int slot;
	private int count;

	static PassTimer ofTheWorld() {
		PassTimer t = new PassTimer();
		LevelRenderEvents.BEFORE_RENDER_PASS.register(c -> t.before());
		LevelRenderEvents.AFTER_RENDER_PASS.register(c -> t.after());
		return t;
	}

	public void before() {
		if (this.pool == null) {
			this.pool = RenderSystem.getDevice().createTimestampQueryPool(SLOTS * 2);
		}

		this.slot = (this.slot + 1) % SLOTS;

		// What was asked six pictures ago is there by now, or is given up.
		if (this.asked[this.slot]) {
			OptionalLong[] t = this.pool.getValues(this.slot * 2, 2);

			if (t[0].isPresent() && t[1].isPresent() && this.count < this.took.length) {
				this.took[this.count++] = (long) ((t[1].getAsLong() - t[0].getAsLong()) * (double) RenderSystem.getDevice().getDeviceInfo().timestampPeriod());
			}
		}

		RenderSystem.getDevice().createCommandEncoder().writeTimestamp(this.pool, this.slot * 2);
		this.asked[this.slot] = false;
	}

	public void after() {
		RenderSystem.getDevice().createCommandEncoder().writeTimestamp(this.pool, this.slot * 2 + 1);
		this.asked[this.slot] = true;
	}

	void clear() {
		this.count = 0;
		Arrays.fill(this.asked, false);
	}

	/** Milliseconds, sorted. */
	double[] sorted() {
		return Arrays.stream(this.took, 0, this.count).sorted().mapToDouble(t -> t / 1e6).toArray();
	}
}
