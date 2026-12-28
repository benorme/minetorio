package dev.throughput.test;

import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.Herd;
import dev.throughput.nat.Layout;
import it.unimi.dsi.fastutil.longs.Long2ObjectOpenHashMap;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.Minecraft;

/**
 * Creatures that no core knows of, to see and to measure what the core's will be drawn by: they walk in rings round a
 * tile, the sorts one within the other, and bite now and then. All of them walk all the time, which is the worst there is.
 */
final class MadeUpHerd implements Herd.Source {
	/** Sorts, how fast each walks in the core's units to a tick, and how much room one takes in tiles. */
	private static final String[] SORTS = {"small-biter", "small-spitter", "medium-biter", "medium-spitter", "big-biter", "big-spitter", "behemoth-biter", "behemoth-spitter"};
	private static final int[] PACE = {51, 47, 61, 42, 59, 38, 77, 38};
	private static final double[] ROOM = {1.2, 1.2, 1.6, 1.6, 2.6, 2.6, 4, 4};
	private static final int BITE = 35;

	private final int count;
	private final int tileX;
	private final int tileZ;
	private final double inner;
	private final Long2ObjectOpenHashMap<List<Herd.Creature>> chunks = new Long2ObjectOpenHashMap<>();
	private long tick = -1;

	MadeUpHerd(int count, int tileX, int tileZ, double inner) {
		this.count = count;
		this.tileX = tileX;
		this.tileZ = tileZ;
		this.inner = inner;
	}

	@Override
	public int version(int cx, int cz) {
		ThroughputClient.View view = ThroughputClient.view(Minecraft.getInstance().level);
		long now = view == null ? 0 : view.sim().frame().tick();

		if (now != this.tick) {
			this.tick = now;
			this.chunks.values().forEach(List::clear);
			walk(now);
		}

		return (int) now;
	}

	@Override
	public List<Herd.Creature> in(int cx, int cz) {
		return this.chunks.getOrDefault(key(cx, cz), List.of());
	}

	private static long key(int cx, int cz) {
		return (long) cx << 32 | cz & 0xFFFFFFFFL;
	}

	private void walk(long now) {
		double r = this.inner;
		int id = 0;

		for (int ring = 0; id < this.count; ring++) {
			int sort = ring % SORTS.length;
			int round = Math.max(1, (int) (2 * Math.PI * r / ROOM[sort]));

			for (int i = 0; i < round && id < this.count; i++, id++) {
				// Clockwise from north, as seen from above.
				double at = 2 * Math.PI * i / round + now * PACE[sort] / (r * Layout.FX);
				int x = (int) Math.round((this.tileX + r * Math.sin(at)) * Layout.FX);
				int z = (int) Math.round((this.tileZ - r * Math.cos(at)) * Layout.FX);
				boolean bites = (now / BITE + id) % 4 == 0;
				this.chunks.computeIfAbsent(key(x >> 13, z >> 13), k -> new ArrayList<>()).add(new Herd.Creature(id, SORTS[sort], x, z,
						(int) Math.round(PACE[sort] * Math.cos(at)), (int) Math.round(PACE[sort] * Math.sin(at)), (int) ((at / (2 * Math.PI) + 0.25) * 65536) & 0xFFFF,
						bites ? now % BITE / (float) BITE : 0, bites ? 1f / BITE : 0, 1));
			}

			r += ROOM[sort] + 0.6;
		}
	}
}
