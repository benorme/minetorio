package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import java.util.Comparator;
import java.util.stream.Stream;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.jspecify.annotations.Nullable;

/**
 * Who stands where a machine is to go. As with the game's own blocks, nobody is built over: no place is
 * offered that somebody stands on, oneself included, and somebody else's is refused. Who builds and has
 * stepped onto it before it was there is set out beside the machine, as is anybody for a robot.
 */
public final class Bodies {
	/** What one walks onto without a jump, in blocks: belts and track are in nobody's way. */
	private static final double STEP = 0.6;
	/** Clear of the edge, so that rounding does not put them back in. */
	private static final double GAP = 0.05;

	private Bodies() {
	}

	/** The column over a block of the world, see {@link Volume}. */
	@FunctionalInterface
	interface Columns {
		long at(int x, int z);
	}

	/** Whether solid parts that stand on {@code y} over these blocks are where a body is. */
	static boolean in(AABB body, int y, int x0, int z0, int x1, int z1, Columns columns) {
		for (int z = Math.max(z0, Mth.floor(body.minZ)); z < Math.min(z1, Mth.ceil(body.maxZ)); z++) {
			for (int x = Math.max(x0, Mth.floor(body.minX)); x < Math.min(x1, Mth.ceil(body.maxX)); x++) {
				long column = columns.at(x, z);

				for (int up = Math.max(0, Mth.floor(body.minY) - y); up < Math.min(Volume.height(column), Mth.ceil(body.maxY) - y); up++) {
					int quarters = Volume.quarters(column, up);

					if (quarters > 0 && y + up + quarters / 4.0 > body.minY + STEP) {
						return true;
					}
				}
			}
		}

		return false;
	}

	private static boolean in(AABB body, int y, ChunkData.Entity e, Protos.EntityProto p) {
		Volume v = Volume.of(p);
		int x = Scale.block(e.minX(p));
		int z = Scale.block(e.minZ(p));
		return !PartBlock.swims(p) && !PartBlock.overridden(p) && in(body, y, x, z, x + Scale.block(e.width(p)), z + Scale.block(e.depth(p)), (bx, bz) -> v.column(e, p, bx, bz));
	}

	/** A player who is where a machine is to go, whoever builds it, or null: nothing is offered that would stand on somebody, or on oneself. */
	public static @Nullable Player at(Level level, int y, ChunkData.Entity e, Protos.EntityProto p) {
		return other(level, null, y, e, p);
	}

	/** Another player than the builder who is where a machine is to go, or null. The same on both sides, so that its outline tells. */
	public static @Nullable Player other(Level level, @Nullable Player builder, int y, ChunkData.Entity e, Protos.EntityProto p) {
		for (Player o : level.players()) {
			if (o != builder && !o.isSpectator() && in(o.getBoundingBox(), y, e, p)) {
				return o;
			}
		}

		return null;
	}

	/** Whether somebody is in the ground of a tile, as in a lake or a hole, and would be buried if it were filled. What lives in water does not count. */
	public static boolean buried(Level level, int tileX, int tileZ) {
		int x = Scale.block(tileX);
		int z = Scale.block(tileZ);
		AABB in = new AABB(x, Terrain.SOIL_Y, z, x + Scale.BLOCKS_PER_TILE, Surfaces.PART_Y - STEP, z + Scale.BLOCKS_PER_TILE);
		return !level.getEntitiesOfClass(LivingEntity.class, in, b -> !b.isSpectator() && !b.isPassenger() && !b.canBreatheUnderwater()).isEmpty();
	}

	/** Sets out whoever is where a machine has just been built, by a player or by a robot. Where nobody is, no animal is looked for. */
	public static void setOut(ServerLevel level, int y, ChunkData.Entity e, Protos.EntityProto p) {
		if (level.players().isEmpty()) {
			return;
		}

		int x = Scale.block(e.minX(p));
		int z = Scale.block(e.minZ(p));
		double top = y + Volume.of(p).top(e);
		AABB all = new AABB(x, y, z, x + Scale.block(e.width(p)), top, z + Scale.block(e.depth(p)));

		for (LivingEntity body : level.getEntitiesOfClass(LivingEntity.class, all, b -> !b.isSpectator() && !b.isPassenger() && in(b.getBoundingBox(), y, e, p))) {
			Vec3 to = beside(level, body, all);
			body.teleportTo(to.x, to.y, to.z);
		}
	}

	/** The nearest place at an edge with room and something to stand on; else on top. */
	private static Vec3 beside(ServerLevel level, LivingEntity body, AABB all) {
		double half = body.getBbWidth() / 2 + GAP;
		Vec3 at = body.position();
		boolean flies = body.isNoGravity() || body instanceof ServerPlayer player && player.getAbilities().flying;
		return Stream.of(new Vec3(all.minX - half, at.y, at.z), new Vec3(all.maxX + half, at.y, at.z), new Vec3(at.x, at.y, all.minZ - half),
						new Vec3(at.x, at.y, all.maxZ + half))
				.sorted(Comparator.comparingDouble(at::distanceToSqr))
				.filter(to -> {
					AABB there = body.getBoundingBox().move(to.subtract(at));
					return level.noCollision(body, there) && (flies || !level.noCollision(body, there.move(0, -STEP, 0)));
				})
				.findFirst().orElse(new Vec3(at.x, all.maxY, at.z));
	}
}
