package dev.throughput.client.render;

import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.Vec3;

/**
 * Which of the game's chunks are near enough for lumps to stand on their ore and round
 * their wells. It is reckoned from a point that follows the player in steps, so going to
 * and fro changes nothing, and a step looks only at the chunks near its two ends. A
 * chunk's mesh is built again when the answer changes for ore that is in it.
 */
public final class Distance {
	/** In blocks. From further off, or from above, the drawing on the ground looks the same without. */
	public static final int USUAL = 32;
	/** So far that they stand everywhere. */
	public static final int NEVER = 1 << 20;
	private static final int STEP = 8;
	private static final int REACH = USUAL / 16 + 1;

	private static volatile int reach = USUAL;
	private static volatile Vec3 from = Vec3.ZERO;
	/** Meshes built again on this account so far. Client thread. */
	private static long rebuilt;

	private Distance() {
	}

	/** Whether they stand in a chunk. Any thread. */
	static boolean stands(int chunkX, int chunkZ) {
		return !beyond(from, reach, chunkX, chunkZ);
	}

	static boolean beyond(Vec3 from, int distance, int chunkX, int chunkZ) {
		double x = Math.max(0, Math.max(chunkX * 16 - from.x, from.x - chunkX * 16 - 16));
		double y = from.y - Surfaces.PART_Y;
		double z = Math.max(0, Math.max(chunkZ * 16 - from.z, from.z - chunkZ * 16 - 16));
		return x * x + y * y + z * z > (double) distance * distance;
	}

	/** One of the two distances, to compare them. All meshes have to be built again after it. */
	public static void set(int distance) {
		reach = distance;
	}

	public static long rebuilt() {
		return rebuilt;
	}

	/** Client thread, once a tick. */
	public static void follow(Minecraft mc) {
		Entity eye = mc.getCameraEntity();
		ThroughputClient.View view = ThroughputClient.view(mc.level);

		// In an ordinary world the ore is Minecraft's own.
		if (eye == null || view == null || !Surfaces.in(mc.level).isEmpty() || eye.position().distanceToSqr(from) < STEP * STEP) {
			return;
		}

		Vec3 old = from;
		Vec3 now = eye.position();
		// First, so that a mesh being built this moment is built again.
		from = now;
		int x = (int) Math.floor(now.x) >> 4;
		int z = (int) Math.floor(now.z) >> 4;
		int ox = (int) Math.floor(old.x) >> 4;
		int oz = (int) Math.floor(old.z) >> 4;

		for (int i = 0; i < (2 * REACH + 1) * (2 * REACH + 1); i++) {
			int dx = i % (2 * REACH + 1) - REACH;
			int dz = i / (2 * REACH + 1) - REACH;
			turn(mc.level, view, old, now, x + dx, z + dz);

			if (Math.abs(ox + dx - x) > REACH || Math.abs(oz + dz - z) > REACH) {
				turn(mc.level, view, old, now, ox + dx, oz + dz);
			}
		}
	}

	private static void turn(ClientLevel level, ThroughputClient.View view, Vec3 old, Vec3 now, int chunkX, int chunkZ) {
		if (beyond(old, reach, chunkX, chunkZ) != beyond(now, reach, chunkX, chunkZ) && level.getChunkSource().hasChunk(chunkX, chunkZ) && ore(view, chunkX, chunkZ)) {
			level.setSectionRangeDirty(chunkX, Surfaces.PART_Y >> 4, chunkZ, chunkX, Surfaces.PART_Y >> 4, chunkZ);
			rebuilt++;
		}
	}

	/** Whether there is ore in a chunk that nothing is built on. */
	private static boolean ore(ThroughputClient.View view, int chunkX, int chunkZ) {
		int x0 = Scale.tile(chunkX * 16);
		int z0 = Scale.tile(chunkZ * 16);
		SimClient.Statics s = view.statics().peek(view.surface(), x0 >> 5, z0 >> 5);

		if (s == null) {
			// Not at hand, so perhaps being meshed just now.
			return true;
		}

		int side = 16 / Scale.BLOCKS_PER_TILE;

		for (int i = 0; i < side * side; i++) {
			int at = ChunkData.index(x0 + i % side, z0 + i / side);

			if (s.coverage()[at] == 0 && s.ore()[at] != 0) {
				return true;
			}
		}

		return false;
	}
}
