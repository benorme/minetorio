package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.FluidState;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

/** Levels of ordinary worlds as surfaces, and what a drill finds below one. */
class SheetsTest {
	static {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	@AfterEach
	void unbind() {
		Surfaces.unbind();
	}

	private static void bind(String... names) {
		Surfaces.bind(Stream.of(names).map(n -> new Protos.SurfaceProto(n, 0, 0, 0, 0)).toList());
	}

	@Test
	void theNameOfASurfaceSaysWhereItIs() {
		bind("nauvis", "platform-3", Surfaces.name(Level.OVERWORLD, 71), Surfaces.name(Level.NETHER, -5), "surface-4", "a@b");
		assertEquals("throughput:surface_0", Surfaces.dimension(0).identifier().toString());
		assertEquals("throughput:space_1", Surfaces.dimension(1).identifier().toString());
		assertEquals(new Surfaces.Sheet(2, Level.OVERWORLD, 71), Surfaces.sheet(2));
		assertEquals(Level.OVERWORLD, Surfaces.dimension(2));
		assertEquals(List.of(Surfaces.PART_Y, 71, -5, Surfaces.PART_Y), List.of(Surfaces.partY(0), Surfaces.partY(2), Surfaces.partY(3), Surfaces.partY(4)));
		assertNull(Surfaces.sheet(4));
		assertNull(Surfaces.sheet(5), "not a dimension and a height");
	}

	@Test
	void nothingIsLeftOfAClosedFactory() {
		bind(Surfaces.name(Level.OVERWORLD, 71));
		Surfaces.unbind();
		assertNull(Surfaces.sheet(0));
	}

	/** A world that is stone but for some blocks. */
	private record Ground(Map<BlockPos, BlockState> but) implements BlockGetter {
		@Override
		public BlockState getBlockState(BlockPos pos) {
			return this.but.getOrDefault(pos.immutable(), Blocks.STONE.defaultBlockState());
		}

		@Override
		public BlockEntity getBlockEntity(BlockPos pos) {
			return null;
		}

		@Override
		public FluidState getFluidState(BlockPos pos) {
			return getBlockState(pos).getFluidState();
		}

		@Override
		public int getHeight() {
			return 128;
		}

		@Override
		public int getMinY() {
			return 0;
		}
	}

	private static final List<String> RESOURCES = List.of("stone", "iron-ore", "coal");

	@Test
	void aDrillFindsTheOreThereIsMostOf() {
		// Three of iron under two tiles, two of coal, and copper, of which this factory knows nothing.
		BlockGetter level = new Ground(Map.of(
				new BlockPos(0, 40, 0), Blocks.IRON_ORE.defaultBlockState(),
				new BlockPos(1, 3, 1), Blocks.DEEPSLATE_IRON_ORE.defaultBlockState(),
				new BlockPos(-1, 63, 0), Blocks.IRON_ORE.defaultBlockState(),
				new BlockPos(2, 20, 2), Blocks.COAL_ORE.defaultBlockState(),
				new BlockPos(3, 21, 2), Blocks.COAL_ORE.defaultBlockState(),
				new BlockPos(4, 20, 4), Blocks.COPPER_ORE.defaultBlockState(),
				new BlockPos(0, 64, 0), Blocks.IRON_ORE.defaultBlockState()));
		assertEquals(List.of(new Action.OreTile(-1, 0, 1, 60), new Action.OreTile(0, 0, 1, 120)),
				Lode.below(level, 64, -2, -2, 5, RESOURCES::indexOf, (x, z) -> false));
		assertEquals(List.of(new Action.OreTile(-1, 0, 1, 60)), Lode.below(level, 64, -2, -2, 5, RESOURCES::indexOf, (x, z) -> x == 0),
				"what is known already stays as it is");
	}

	@Test
	void whereThereIsNoneItIsStone() {
		List<Action.OreTile> found = Lode.below(new Ground(Map.of()), 64, 10, 10, 3, RESOURCES::indexOf, (x, z) -> false);
		assertEquals(9, found.size());
		assertTrue(found.stream().allMatch(t -> t.resource() == 0 && t.amount() > 0));
		assertEquals(List.of(), Lode.below(new Ground(Map.of()), 64, 10, 10, 3, n -> -1, (x, z) -> false), "a factory that knows no stone");
	}

	@Test
	void whatIsWorkedOutTurnsToStone() {
		assertEquals(Blocks.STONE.defaultBlockState(), Lode.spent(Blocks.IRON_ORE.defaultBlockState(), "iron-ore"));
		assertEquals(Blocks.DEEPSLATE.defaultBlockState(), Lode.spent(Blocks.DEEPSLATE_IRON_ORE.defaultBlockState(), "iron-ore"));
		assertNull(Lode.spent(Blocks.COAL_ORE.defaultBlockState(), "iron-ore"));
		assertNull(Lode.spent(Blocks.STONE.defaultBlockState(), "stone"));
	}
}
