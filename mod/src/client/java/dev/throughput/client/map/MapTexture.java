package dev.throughput.client.map;

import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.renderpearl.api.GpuFormat;
import com.mojang.renderpearl.api.textures.FilterMode;
import com.mojang.renderpearl.api.textures.GpuSampler;
import com.mojang.renderpearl.api.textures.GpuTexture;
import com.mojang.renderpearl.api.textures.GpuTextureView;
import dev.throughput.nat.Layout;
import java.util.Arrays;
import org.jspecify.annotations.Nullable;

/**
 * The land round the player, a dot to a tile. The texture repeats: a chunk lies where its
 * number falls in it, and gives way to the next that falls there. Render thread.
 */
final class MapTexture implements AutoCloseable {
	/** Chunks across, and dots. */
	static final int CHUNKS = 12;
	static final int DOTS = CHUNKS * Layout.CHUNK;

	private final GpuTexture texture = RenderSystem.getDevice().createTexture("Throughput small map", GpuTexture.USAGE_COPY_DST | GpuTexture.USAGE_TEXTURE_BINDING,
			GpuFormat.RGBA8_UNORM, DOTS, DOTS, 1, 1);
	private final GpuTextureView view = RenderSystem.getDevice().createTextureView(this.texture);
	private final NativeImage patch = new NativeImage(Layout.CHUNK, Layout.CHUNK, false);
	private final long[] holds = new long[CHUNKS * CHUNKS];
	private final boolean[] filled = new boolean[CHUNKS * CHUNKS];

	private static int slot(int cx, int cz) {
		return Math.floorMod(cz, CHUNKS) * CHUNKS + Math.floorMod(cx, CHUNKS);
	}

	boolean holds(int cx, int cz) {
		int slot = slot(cx, cz);
		return this.filled[slot] && this.holds[slot] == Chart.key(cx, cz);
	}

	/** Null for land nobody has seen. */
	void put(int cx, int cz, byte @Nullable [] dots) {
		for (int i = 0; i < Layout.CHUNK * Layout.CHUNK; i++) {
			this.patch.setPixel(i % Layout.CHUNK, i / Layout.CHUNK, Colours.argb(dots == null ? Colours.UNSEEN : dots[i]));
		}

		int slot = slot(cx, cz);
		this.holds[slot] = Chart.key(cx, cz);
		this.filled[slot] = true;
		this.patch.writeToGpuTexture(RenderSystem.getDevice().createCommandEncoder(), this.texture, 0, 0, slot % CHUNKS * Layout.CHUNK, slot / CHUNKS * Layout.CHUNK);
	}

	/** Another world: nothing of it is there yet. */
	void clear() {
		Arrays.fill(this.filled, false);
	}

	GpuTextureView view() {
		return this.view;
	}

	static GpuSampler sampler() {
		return RenderSystem.getSamplerCache().getRepeat(FilterMode.NEAREST);
	}

	@Override
	public void close() {
		this.patch.close();
		this.view.close();
		this.texture.close();
	}
}
