package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.Land;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import java.lang.reflect.Field;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockBehaviour;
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

	private static final List<Protos.ResourceProto> RESOURCES = List.of(new Protos.ResourceProto("stone", 0, false, 0), new Protos.ResourceProto("iron-ore", 1, false, 0),
			new Protos.ResourceProto("coal", 2, false, 0), new Protos.ResourceProto("crude-oil", -1, true, 300_000));

	private static final Map<Land.Ore, FieldBlock> FIELDS = new EnumMap<>(Land.Ore.class);

	/** Blocks that no registry knows, for that is closed here. */
	static {
		try {
			Field open = MappedRegistry.class.getDeclaredField("unregisteredIntrusiveHolders");
			Field frozen = MappedRegistry.class.getDeclaredField("frozen");
			open.setAccessible(true);
			frozen.setAccessible(true);
			open.set(BuiltInRegistries.BLOCK, new IdentityHashMap<>());
			frozen.set(BuiltInRegistries.BLOCK, false);

			for (Land.Ore ore : Land.Ore.values()) {
				FIELDS.put(ore, new FieldBlock(BlockBehaviour.Properties.of().setId(ResourceKey.create(Registries.BLOCK, Identifier.fromNamespaceAndPath("test", ore.resource))), ore));
			}

			open.set(BuiltInRegistries.BLOCK, null);
			frozen.set(BuiltInRegistries.BLOCK, true);
		} catch (ReflectiveOperationException e) {
			throw new AssertionError(e);
		}
	}

	private static BlockState field(Land.Ore ore, int rich) {
		return FIELDS.get(ore).defaultBlockState().setValue(FieldBlock.BASE, FieldBlock.Base.SAND).setValue(FieldBlock.RICH, rich);
	}

	@Test
	void aDrillOnAFieldMinesTheField() {
		int some = FieldBlock.amount(field(Land.Ore.COAL, 12));
		Map<BlockPos, BlockState> but = new HashMap<>();
		// One tile whole, one with a block dug out, one of another ore; and a vein below that is not asked for.
		but.put(new BlockPos(4, 40, 4), Blocks.IRON_ORE.defaultBlockState());

		for (int i = 0; i < 4; i++) {
			but.put(new BlockPos(i % 2, 63, i / 2), field(Land.Ore.COAL, 12));
			but.put(new BlockPos(2 + i % 2, 63, i / 2), i == 3 ? Blocks.AIR.defaultBlockState() : field(Land.Ore.COAL, 12));
			but.put(new BlockPos(i % 2, 63, 2 + i / 2), field(Land.Ore.IRON, 0));
		}

		assertEquals(List.of(new Action.OreTile(0, 0, 2, some), new Action.OreTile(1, 0, 2, some * 3 / 4), new Action.OreTile(0, 1, 1, 20)),
				Lode.below(new Ground(but), 64, 0, 0, 3, RESOURCES, (x, z) -> false));
		assertEquals(3, Lode.left(new Ground(but), 64, 1, 0));
		assertEquals(List.of(), Lode.below(new Ground(but), 64, 0, 0, 3, RESOURCES, (x, z) -> true), "all of it known, and still no vein");
		assertEquals(Blocks.SAND.defaultBlockState(), Lode.spent(field(Land.Ore.COAL, 12), "coal"));
		assertNull(Lode.spent(field(Land.Ore.COAL, 12), "iron-ore"));
	}

	@Test
	void aWellSaysHowMuchOfTheUsualItYields() {
		BlockState well = field(Land.Ore.OIL, FieldBlock.rich(100, 0));
		Map<BlockPos, BlockState> but = new HashMap<>();

		for (int i = 0; i < 4; i++) {
			but.put(new BlockPos(i % 2, 63, i / 2), well);
		}

		assertEquals(List.of(new Action.OreTile(0, 0, 3, FieldBlock.amount(well) * 3000)), Lode.below(new Ground(but), 64, 0, 0, 1, RESOURCES, (x, z) -> false));
	}

	@Test
	void theBlocksOfAFieldHoldWhatIsMeant() {
		for (int amount : new int[] {25, 160, 1234, 9999}) {
			double sum = 0;

			for (int i = 0; i < 1000; i++) {
				sum += FieldBlock.amount(field(Land.Ore.IRON, FieldBlock.rich(amount, i / 1000.0)));
			}

			assertEquals(1, sum / 1000 / amount, 0.02, "on average, for " + amount);
		}
	}

	/** By hand and without a sim to count: how many pieces a tile gives, taken over many. */
	@Test
	void aTileGivesByHandWhatItHolds() {
		for (int blocks = 1; blocks <= 4; blocks++) {
			for (int step : new int[] {0, 1, 7, 31}) {
				BlockState s = field(Land.Ore.IRON, step);
				double holds = FieldBlock.amount(s) * blocks / 4.0;
				double pieces = 0;

				while (s.getBlock() instanceof FieldBlock) {
					double chance = FieldBlock.chance(s, blocks);
					assertTrue(chance > 0 && chance <= 1);
					pieces += 1 / chance;
					s = FieldBlock.poorer(s);
				}

				assertEquals(holds, pieces, 1e-6 * holds, blocks + " blocks at step " + step);
				assertEquals(Blocks.SAND.defaultBlockState(), s);
			}
		}
	}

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
				Lode.below(level, 64, -2, -2, 5, RESOURCES, (x, z) -> false));
		assertEquals(List.of(new Action.OreTile(-1, 0, 1, 60)), Lode.below(level, 64, -2, -2, 5, RESOURCES, (x, z) -> x == 0),
				"what is known already stays as it is");
	}

	@Test
	void whereThereIsNoneItIsStone() {
		List<Action.OreTile> found = Lode.below(new Ground(Map.of()), 64, 10, 10, 3, RESOURCES, (x, z) -> false);
		assertEquals(9, found.size());
		assertTrue(found.stream().allMatch(t -> t.resource() == 0 && t.amount() > 0));
		assertEquals(List.of(), Lode.below(new Ground(Map.of()), 64, 10, 10, 3, List.of(), (x, z) -> false), "a factory that knows no stone");
	}

	@Test
	void whatIsWorkedOutTurnsToStone() {
		assertEquals(Blocks.STONE.defaultBlockState(), Lode.spent(Blocks.IRON_ORE.defaultBlockState(), "iron-ore"));
		assertEquals(Blocks.DEEPSLATE.defaultBlockState(), Lode.spent(Blocks.DEEPSLATE_IRON_ORE.defaultBlockState(), "iron-ore"));
		assertNull(Lode.spent(Blocks.COAL_ORE.defaultBlockState(), "iron-ore"));
		assertNull(Lode.spent(Blocks.STONE.defaultBlockState(), "stone"));
	}
}
