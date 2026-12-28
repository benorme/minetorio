package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import java.util.HashSet;
import java.util.Set;
import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.FluidState;
import net.minecraft.world.level.material.Fluids;
import org.junit.jupiter.api.Test;

/** Fish are in the water, not on it, and off its bed. */
class SwimmerTest {
	static {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	private static final Protos.EntityProto FISH = new Protos.EntityProto("fish", 1, 1, 1, 0, 0, 0, 0);
	private static final BlockPos POS = new BlockPos(6, 65, -4);

	/** Water up to y 64, so deep, with a bank west of x = {@code bank}. */
	private record Lake(int deep, int bank) implements BlockGetter {
		@Override
		public BlockState getBlockState(BlockPos pos) {
			return pos.getY() > 64 ? Blocks.AIR.defaultBlockState() : getFluidState(pos).isEmpty() ? Blocks.SAND.defaultBlockState() : Blocks.WATER.defaultBlockState();
		}

		@Override
		public FluidState getFluidState(BlockPos pos) {
			return pos.getY() <= 64 && pos.getY() > 64 - this.deep && pos.getX() >= this.bank ? Fluids.WATER.defaultFluidState() : Fluids.EMPTY.defaultFluidState();
		}

		@Override
		public BlockEntity getBlockEntity(BlockPos pos) {
			return null;
		}

		@Override
		public int getHeight() {
			return 256;
		}

		@Override
		public int getMinY() {
			return 0;
		}
	}

	private static Swimmer in(BlockGetter lake, int id) {
		return Swimmer.of(lake, POS, new ChunkData.Entity(id, 0, 3 * 256 + 128, -2 * 256 + 128, 0, 0, 0), FISH, 3, -2);
	}

	/** The side of a box as long and as high as the fish that is drawn. */
	private static BakedTpModel.BakedQuad side() {
		float[] pos = {0.75f, 0.75f, 0.1f, 0.75f, 0.125f, 0.1f, 0.75f, 0.125f, 1.9f, 0.75f, 0.75f, 1.9f};
		return new BakedTpModel.BakedQuad(pos, new float[8], Direction.WEST, false, -1, null, null, false, true);
	}

	@Test
	void underTheSurfaceAndOffTheBed() {
		for (int deep = 1; deep < 6; deep++) {
			float[] p = in(new Lake(deep, -100), 7).place(side()).pos();

			for (int i = 1; i < 12; i += 3) {
				assertTrue(p[i] < -0.3f, "under the surface: " + p[i] + " in " + deep);
				assertTrue(p[i] > -deep + 0.05f, "off the bed: " + p[i] + " in " + deep);
			}

			assertEquals(deep == 1 ? -0.73f : -1.58f, (p[1] + p[4]) / 2, 0.01f);
		}
	}

	@Test
	void theBankIsNotTheBed() {
		assertEquals(Swimmer.DEEP, in(new Lake(5, POS.getX() + 1), 7).up());
		assertEquals(0, in(new Lake(0, 0), 7).up(), "on dry land it lies there");
	}

	@Test
	void eachItsOwnWay() {
		Set<Integer> ways = new HashSet<>();

		for (int id = 100; id < 116; id++) {
			Swimmer s = in(new Lake(5, -100), id);
			BakedTpModel.BakedQuad q = s.place(side());
			ways.add((int) Math.floor((Math.atan2(s.sin(), s.cos()) + Math.PI) / Math.TAU * 8));
			assertEquals(0.9, Math.hypot(q.pos()[0] - q.pos()[9], q.pos()[2] - q.pos()[11]), 1e-4, "half as long");

			// Lit from the side it looks to.
			float nx = -s.cos();
			float nz = -s.sin();
			assertTrue(nx * q.face().getStepX() + nz * q.face().getStepZ() > 0.7f, q.face() + " for " + nx + ", " + nz);
		}

		assertTrue(ways.size() >= 7, "sixteen in a row look " + ways.size() + " of 8 ways");
	}
}
