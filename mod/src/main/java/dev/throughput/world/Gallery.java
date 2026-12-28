package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Where everything stands in {@code throughput:gallery}, the dimension for
 * reviewing art without a core. Computed from the shipped models alone, so the
 * server's blocks and the client's pictures agree without talking.
 *
 * <p>From south to north: ground samples, belts with every item, every model in
 * every shape facing north, then every model turned east, south and west.
 */
public final class Gallery {
	public static final ResourceKey<Level> DIMENSION = ResourceKey.create(Registries.DIMENSION, Throughput.id("gallery"));
	private static final int WIDTH = 104;
	private static final int MARGIN = 24;
	public static final int BELT_LENGTH = 44;
	public static final int BELT_Z = 3;

	/** Text on the ground, in tiles; {@code x} is its centre, {@code z} its north edge. */
	public record Label(String text, float x, float z, int width) {
	}

	private static final Set<String> WILD = Set.of("nature", "wrecks", "fauna");

	private record Exhibit(int proto, int shape, int dir) {
	}

	private static Gallery instance;

	public final List<Protos.EntityProto> protos = new ArrayList<>();
	public final List<ChunkData.Entity> entities = new ArrayList<>();
	public final List<Label> labels = new ArrayList<>();
	private final Map<Long, Integer> covered = new HashMap<>();
	private final int north;

	public static synchronized Gallery get() {
		if (instance == null) {
			instance = new Gallery();
		}

		return instance;
	}

	private Gallery() {
		List<Exhibit> upright = new ArrayList<>();
		List<Exhibit> turned = new ArrayList<>();
		int belt = -1;

		// Tall things at the back.
		List<List<ModelInfo>> families = ModelInfo.families().values().stream()
				.map(f -> f.stream().map(ModelInfo::of).filter(m -> m != null).toList())
				.sorted(Comparator.comparingInt(f -> f.stream().mapToInt(ModelInfo::height).max().orElse(0))).toList();

		for (List<ModelInfo> family : families) {
			for (ModelInfo m : family) {
				int id = this.protos.size();
				boolean flat = m.shapeKey().equals("belt");
				belt = flat && belt < 0 ? id : belt;
				this.protos.add(new Protos.EntityProto(m.name(), m.w(), m.h(), m.height(),
						(flat ? Layout.PF_BELT : 0) | (m.arm() ? Layout.PF_ARM : 0) | (m.animated() ? Layout.PF_ANIMATED : 0), 0, 0, 0L));
				m.shapes().forEach(s -> upright.add(new Exhibit(id, s, 0)));

				// Turning a rock or a wreck proves nothing.
				if (WILD.contains(m.family())) {
					continue;
				}

				// A few in between, to check the sixteen-way turns.
				for (int dir = 1; dir < 4 && m.name().equals("steam-engine"); dir++) {
					turned.add(new Exhibit(id, 0, dir));
				}

				for (int dir = 4; dir < 16; dir += 4) {
					turned.add(new Exhibit(id, m.shapes().getLast(), dir));
				}
			}
		}

		// GroundMark from the track kit rather than from a model of their own.
		for (String track : List.of("straight-rail", "elevated-straight-rail", "track-curve")) {
			int size = track.equals("track-curve") ? 6 : 2;
			this.protos.add(new Protos.EntityProto(track, size, track.equals("track-curve") ? 6 : 8, 1, 0, 0, 0, 0));
			upright.add(new Exhibit(this.protos.size() - 1, 0, 0));
			upright.add(new Exhibit(this.protos.size() - 1, 0, 4));
			upright.add(new Exhibit(this.protos.size() - 1, 0, 2));
		}

		for (int i = 0; belt >= 0 && i < BELT_LENGTH; i++) {
			place(new Exhibit(belt, 0, 4), i - BELT_LENGTH / 2, BELT_Z);
		}

		for (int i = 0; i < Throughput.GROUND.size(); i++) {
			this.labels.add(new Label(Throughput.GROUND.get(i).getName().getString(), sampleX(i) + 2.5f, 11, 5));
		}

		int z = rows(turned, rows(upright, 0) - 2);
		this.north = z - MARGIN;
	}

	/** Packs exhibits into rows going north from {@code z}; returns the last row's edge. */
	private int rows(List<Exhibit> all, int z) {
		for (int i = 0; i < all.size();) {
			int width = 0;
			int depth = 0;
			int end = i;

			while (end < all.size() && width + width(all.get(end)) + 2 <= WIDTH) {
				width += width(all.get(end)) + 2;
				depth = Math.max(depth, depth(all.get(end)));
				end++;
			}

			int x = -width / 2 + 1;

			// Two clear tiles in front of each row for its labels.
			for (; i < end; i++) {
				Exhibit e = all.get(i);
				place(e, x, z - 2 - depth(e));
				ModelInfo info = ModelInfo.of(this.protos.get(e.proto).name());
				String shape = e.dir != 0 ? " " + ((e.dir & 3) == 0 ? "NESW".substring(e.dir / 4, e.dir / 4 + 1) : e.dir + "/16") : info != null && info.shapes().size() > 1
						? " #" + e.shape : "";
				this.labels.add(new Label(this.protos.get(e.proto).name() + shape, x + width(e) / 2f, z - 1.9f, width(e) + 1));
				x += width(e) + 2;
			}

			z -= depth + 2;
		}

		return z;
	}

	private int width(Exhibit e) {
		Protos.EntityProto p = this.protos.get(e.proto);
		return (e.dir & 7) != 4 ? p.w() : p.h();
	}

	private int depth(Exhibit e) {
		Protos.EntityProto p = this.protos.get(e.proto);
		return (e.dir & 7) != 4 ? p.h() : p.w();
	}

	private void place(Exhibit e, int x, int z) {
		int id = this.entities.size();
		int w = width(e);
		int d = depth(e);
		int cx = x * 256 + w * 128;
		int cz = z * 256 + d * 128;
		ModelInfo info = ModelInfo.of(this.protos.get(e.proto).name());
		// Looks are picked by place; shift the pick so that each is on show.
		int shape = info == null || info.variants() == 0 ? e.shape
				: Math.floorMod(e.shape - ModelInfo.variant(cx, cz, 0, info.variants()), info.variants());
		this.entities.add(new ChunkData.Entity(id, e.proto, cx, cz, e.dir, 0, shape));

		for (int i = 0; i < w * d; i++) {
			this.covered.put(BlockPos.asLong(x + i % w, 0, z + i / w), id);
		}
	}

	/** Where a model stands facing a way, for pointing a camera at it; null if it does not. */
	public ChunkData.Entity find(String name, int dir) {
		return this.entities.stream().filter(e -> e.dir() == dir && this.protos.get(e.proto()).name().equals(name))
				.findFirst().orElse(null);
	}

	/** Index of the entity over a tile, or -1. */
	public int at(int x, int z) {
		return this.covered.getOrDefault(BlockPos.asLong(x, 0, z), -1);
	}

	private static int sampleX(int i) {
		return (i * 2 - Throughput.GROUND.size()) * 3;
	}

	/** The ground under a block. */
	BlockState ground(int blockX, int blockZ) {
		int x = Scale.tile(blockX);
		int z = Scale.tile(blockZ);

		if (Math.abs(x) > WIDTH / 2 + MARGIN || z < this.north || z > 16 + MARGIN) {
			return Blocks.AIR.defaultBlockState();
		}

		for (int i = 0; z >= 6 && z < 11 && i < Throughput.GROUND.size(); i++) {
			if (x >= sampleX(i) && x < sampleX(i) + 5) {
				return Throughput.GROUND.get(i).defaultBlockState();
			}
		}

		return Throughput.GROUND.get(Math.abs(x) > WIDTH / 2 + 4 ? Layout.GROUND_PATH : Layout.GROUND_PAVED).defaultBlockState();
	}

	/** As {@link Tiles#stack}. */
	int stack(int blockX, int blockZ, BlockState[] out) {
		int id = at(Scale.tile(blockX), Scale.tile(blockZ));

		if (id < 0) {
			return 0;
		}

		ChunkData.Entity e = this.entities.get(id);
		return Tiles.stack(e, this.protos.get(e.proto()), blockX, blockZ, out);
	}
}
