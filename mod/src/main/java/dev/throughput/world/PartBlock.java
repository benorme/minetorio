package dev.throughput.world;

import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimHost;
import java.util.Arrays;
import net.fabricmc.fabric.api.menu.v1.ExtendedMenuProvider;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.LevelReader;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.EnumProperty;
import net.minecraft.world.level.block.state.properties.IntegerProperty;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * Stands in every block of the tiles a sim entity covers. It holds no factory state: what is
 * here is always asked of the sim. {@code fill} only picks the collision box,
 * in quarters of a block, so players can walk along belts, and {@code look} the colour seen from afar.
 */
public final class PartBlock extends Block {
	/**
	 * None is for what can be pointed at but is in nobody's way. The two past a full block are of a
	 * splitter: one walks and rides over it at the height of the belts, through its low frame.
	 */
	public static final IntegerProperty FILL = IntegerProperty.create("fill", 0, 6);
	private static final int FRAME = 5;
	private static final int FRAME_TOP = 6;
	public static final EnumProperty<Look> LOOK = EnumProperty.create("look", Look.class);
	private static final float[] SHADE = {1, 1, 0.88f, 0.78f, 0.7f, 0.78f, 0.88f};
	private static final VoxelShape[] SHAPES = {Block.box(0, 0, 0, 16, 1, 16), Block.box(0, 0, 0, 16, 4, 16), Block.box(0, 0, 0, 16, 8, 16), Block.box(0, 0, 0, 16, 12, 16),
			Shapes.block(), Shapes.block(), Block.box(0, 0, 0, 16, 8, 16)};

	public PartBlock(Properties properties) {
		super(properties);
		registerDefaultState(this.stateDefinition.any().setValue(FILL, 4).setValue(LOOK, Look.plain()));
	}

	/** The states of one look, by fill less one. */
	static BlockState[] states(Look look) {
		BlockState[] out = new BlockState[4];

		for (int i = 0; i < out.length; i++) {
			out[i] = Throughput.PART.defaultBlockState().setValue(FILL, i + 1).setValue(LOOK, look);
		}

		return out;
	}

	/** The same for something without a body. */
	static BlockState[] bodiless(Look look) {
		BlockState[] out = new BlockState[4];
		Arrays.fill(out, Throughput.PART.defaultBlockState().setValue(FILL, 0).setValue(LOOK, look));
		return out;
	}

	/** What stands in a block of it, so many quarters full. */
	static BlockState state(BlockState[] states, Protos.EntityProto p, int fill, int up) {
		BlockState s = states[fill - 1];
		return !overridden(p) ? s : up > 0 ? s.setValue(FILL, FRAME_TOP) : fill > 2 ? s.setValue(FILL, FRAME) : s;
	}

	/** Whether one walks over it at the height of the belts, whatever stands up from it. */
	static boolean overridden(Protos.EntityProto p) {
		return p.is(Layout.PF_BELT) && p.variant() == Layout.BELT_SPLITTER;
	}

	/** Whether something lives under water. It has its place in the core on the surface, and is drawn below it. */
	public static boolean swims(Protos.EntityProto p) {
		return p.name().equals("fish");
	}

	@Override
	protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
		builder.add(FILL, LOOK);
	}

	@Override
	protected InteractionResult useWithoutItem(BlockState state, Level level, BlockPos pos, Player player, BlockHitResult hit) {
		SimHost host = SimHost.active();

		if (player instanceof ServerPlayer server && host != null) {
			ChunkData.Entity e = host.at(level, pos);
			Protos.EntityProto p = e == null ? null : host.protos().entity(e.proto());

			if (p != null && host.mayTouch(server, e.id())) {
				server.openMenu(new Opener(new SimMenu.Target(e.id(), p.entityClass()), Names.of(Names.Kind.ENTITY, p.name())));
			}
		}

		return host == null || !Surfaces.shown(level) ? InteractionResult.PASS : InteractionResult.SUCCESS;
	}

	/** Picking a machine gives what builds it. */
	@Override
	protected ItemStack getCloneItemStack(LevelReader level, BlockPos pos, BlockState state, boolean includeData) {
		SimHost host = SimHost.active();
		ChunkData.Entity e = host != null && level instanceof Level l ? host.at(l, pos) : null;

		if (e != null) {
			Protos protos = host.protos();

			for (int i = 0; i < protos.items.size(); i++) {
				if (protos.items.get(i).places() == e.proto()) {
					return Throughput.stack(protos, i, e.quality(), 1);
				}
			}
		}

		return ItemStack.EMPTY;
	}

	private record Opener(SimMenu.Target target, Component getDisplayName) implements ExtendedMenuProvider<SimMenu.Target> {
		@Override
		public SimMenu.Target getScreenOpeningData(ServerPlayer player) {
			return this.target;
		}

		@Override
		public AbstractContainerMenu createMenu(int containerId, Inventory inventory, Player player) {
			return new SimMenu(containerId, inventory, this.target);
		}
	}

	@Override
	protected VoxelShape getShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) {
		return SHAPES[state.getValue(FILL)];
	}

	@Override
	protected VoxelShape getCollisionShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) {
		int fill = state.getValue(FILL);
		return fill == 0 || fill == FRAME_TOP ? Shapes.empty() : fill == FRAME ? SHAPES[2] : super.getCollisionShape(state, level, pos, context);
	}

	/** A contact shadow, as deep as the thing is high. As a full block it would blacken the ground under open frames and wide ruins. */
	@Override
	protected float getShadeBrightness(BlockState state, BlockGetter level, BlockPos pos) {
		return SHADE[state.getValue(FILL)];
	}

	@Override
	protected boolean propagatesSkylightDown(BlockState state) {
		return true;
	}
}
