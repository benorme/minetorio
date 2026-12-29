package dev.throughput.client.map;

import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.renderpearl.api.GpuFormat;
import com.mojang.renderpearl.api.textures.GpuTexture;
import com.mojang.renderpearl.api.textures.GpuTextureView;
import dev.throughput.nat.Layout;
import java.util.ArrayDeque;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.function.Consumer;
import org.jspecify.annotations.Nullable;

/**
 * The picture of the big map, cut into squares of so many dots. A dot is a tile, or from further away a square of 2, 4 and up
 * to 32 of them: whatever fits the zoom, so that a window never needs more than a few dozen. Render thread.
 */
final class Pages implements AutoCloseable {
	static final int DOTS = 256;
	/** The furthest: a dot for a whole chunk. */
	static final int FURTHEST = 5;
	/** Those last seen, at a quarter of a megabyte each. */
	private static final int KEPT = 128;
	/** What filling them may take of a frame, and how many go to the graphics chip in one. */
	private static final long PATIENCE = 1_500_000;
	private static final int SENT = 8;

	private record Place(int level, int x, int z) {
	}

	static final class Page {
		private final int level;
		private final NativeImage dots = new NativeImage(DOTS, DOTS, false);
		private final GpuTexture texture = RenderSystem.getDevice().createTexture("Throughput map", GpuTexture.USAGE_COPY_DST | GpuTexture.USAGE_TEXTURE_BINDING,
				GpuFormat.RGBA8_UNORM, DOTS, DOTS, 1, 1);
		final GpuTextureView view = RenderSystem.getDevice().createTextureView(this.texture);
		private final ArrayDeque<Chart.Land> todo = new ArrayDeque<>();
		private boolean dirty = true;
		private int seen;

		private Page(int level) {
			this.level = level;
			this.dots.fillRect(0, 0, DOTS, DOTS, Colours.argb(Colours.UNSEEN));
		}

		private void put(Chart.Land l, byte[] tiles) {
			int per = 1 << this.level;
			int n = Layout.CHUNK / per;
			int left = Math.floorMod(l.cx * n, DOTS);
			int top = Math.floorMod(l.cz * n, DOTS);

			for (int z = 0; z < n; z++) {
				for (int x = 0; x < n; x++) {
					this.dots.setPixel(left + x, top + z, per == 1 ? Colours.argb(tiles[z * Layout.CHUNK + x]) : mean(tiles, x * per, z * per, per));
				}
			}

			this.dirty = true;
		}

		private static int mean(byte[] tiles, int x0, int z0, int per) {
			int r = 0;
			int g = 0;
			int b = 0;
			int n = 0;

			for (int z = z0; z < z0 + per; z++) {
				for (int x = x0; x < x0 + per; x++) {
					byte dot = tiles[z * Layout.CHUNK + x];
					int c = Colours.argb(dot);
					int w = Colours.weight(dot);
					r += w * (c >> 16 & 255);
					g += w * (c >> 8 & 255);
					b += w * (c & 255);
					n += w;
				}
			}

			return 0xFF000000 | r / n << 16 | g / n << 8 | b / n;
		}

		private void close() {
			this.dots.close();
			this.view.close();
			this.texture.close();
		}
	}

	private final Chart chart;
	private final Consumer<Chart.Land> news = this::put;
	private final Map<Place, Page> pages = new HashMap<>();
	/** Where there is any land at all. */
	private final Set<Place> there = new HashSet<>();
	private int frame;

	Pages(Chart chart) {
		this.chart = chart;
		chart.lands().stream().filter(l -> l.dots != null).forEach(this::note);
		chart.news.add(this.news);
	}

	Chart chart() {
		return this.chart;
	}

	/** Tiles across a page. */
	static int tiles(int level) {
		return DOTS << level;
	}

	private static Place place(int level, Chart.Land l) {
		int across = tiles(level) / Layout.CHUNK;
		return new Place(level, Math.floorDiv(l.cx, across), Math.floorDiv(l.cz, across));
	}

	private void note(Chart.Land l) {
		for (int level = 0; level <= FURTHEST; level++) {
			this.there.add(place(level, l));
		}
	}

	private void put(Chart.Land l) {
		note(l);

		for (int level = 0; level <= FURTHEST; level++) {
			Page p = this.pages.get(place(level, l));

			if (p != null) {
				fill(p, l);
			}
		}
	}

	/** Rims and marks are few tiles wide, and from far away only dirt. */
	private void fill(Page p, Chart.Land l) {
		p.put(l, p.level <= 2 ? this.chart.drawn(l) : l.dots);
	}

	/** One that lies in the window, or null if nothing is known there; it fills over the next frames. */
	@Nullable Page page(int level, int x, int z) {
		Place at = new Place(level, x, z);

		if (!this.there.contains(at)) {
			return null;
		}

		Page p = this.pages.computeIfAbsent(at, k -> {
			Page made = new Page(level);
			int across = tiles(level) / Layout.CHUNK;

			if (across * across < this.chart.lands().size()) {
				for (int i = 0; i < across * across; i++) {
					add(made, this.chart.land(x * across + i % across, z * across + i / across));
				}
			} else {
				this.chart.lands().stream().filter(l -> Math.floorDiv(l.cx, across) == x && Math.floorDiv(l.cz, across) == z).forEach(l -> add(made, l));
			}

			return made;
		});
		p.seen = this.frame;
		return p;
	}

	private static void add(Page p, Chart.@Nullable Land l) {
		if (l != null && l.dots != null) {
			p.todo.add(l);
		}
	}

	/** Once a frame, when all pages in the window have been asked for. */
	void work() {
		long until = System.nanoTime() + PATIENCE;
		int sent = 0;

		for (Page p : this.pages.values()) {
			if (p.seen != this.frame) {
				continue;
			}

			while (!p.todo.isEmpty() && System.nanoTime() < until) {
				Chart.Land l = p.todo.poll();
				fill(p, l);
			}

			if (p.dirty && sent < SENT) {
				p.dirty = false;
				sent++;
				p.dots.writeToGpuTexture(RenderSystem.getDevice().createCommandEncoder(), p.texture, 0, 0, 0, 0);
			}
		}

		if (this.pages.size() > KEPT) {
			this.pages.entrySet().stream().filter(e -> e.getValue().seen != this.frame).sorted(Comparator.comparingInt(e -> e.getValue().seen)).limit(this.pages.size() - KEPT).toList()
					.forEach(e -> this.pages.remove(e.getKey()).close());
		}

		this.frame++;
	}

	/** Whether nothing in the window waits to be drawn; after {@link #work}. */
	boolean settled() {
		return this.pages.values().stream().noneMatch(p -> p.seen == this.frame - 1 && (p.dirty || !p.todo.isEmpty()));
	}

	int count() {
		return this.pages.size();
	}

	@Override
	public void close() {
		this.chart.news.remove(this.news);
		this.pages.values().forEach(Page::close);
		this.pages.clear();
	}
}
