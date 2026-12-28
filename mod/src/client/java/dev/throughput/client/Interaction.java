package dev.throughput.client;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.screen.Grey;
import dev.throughput.client.screen.State;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.Action;
import dev.throughput.sim.OpenPayload;
import dev.throughput.sim.PlacePayload;
import dev.throughput.world.Bodies;
import dev.throughput.world.Gallery;
import dev.throughput.world.Obstacles;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.Scale;
import dev.throughput.world.Shore;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Volume;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.fabricmc.fabric.api.event.client.player.ClientPlayerBlockBreakEvents;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.renderer.rendertype.RenderTypes;
import net.minecraft.client.renderer.state.level.BlockOutlineRenderState;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.Shapes;
import org.jspecify.annotations.Nullable;

/**
 * Looking at machines and placing them. Reads the static cache, asks the server
 * for every change, and alters nothing itself. Client thread.
 */
public final class Interaction {
	private static final KeyMapping.Category KEYS = KeyMapping.Category.register(Throughput.id("factory"));
	public static final KeyMapping ROTATE = new KeyMapping("key.throughput.rotate", InputConstants.KEY_R, KEYS);
	public static final KeyMapping STATISTICS = new KeyMapping("key.throughput.statistics", InputConstants.KEY_P, KEYS);
	/** The key opened ours where the game's own would have opened, and whether the player has been told how to get that. */
	private static boolean othersMoved;
	private static boolean othersTold;
	private static final int CLEAR = 0xFFE0A030;
	private static final int BLOCKED = 0xFFC03028;
	/** Around the machine looked at: as faint as the game's own outline. */
	private static final int HOVER = 0x66000000;
	private static final int HOVER_STRONG = 0xFF57FFE1;

	/** Where the item in hand would be built. Centre in 1/256 tile; {@code y} is the lowest block. */
	public record Ghost(int proto, int quality, int x, int y, int z, int dir, int w, int d, int height, boolean clear) {
	}

	/** What the player is looking at, refreshed every tick. */
	private static @Nullable EntityDetail target;
	/** Turns given to the item in hand before placing it. */
	private static int turned;

	private Interaction() {
	}

	static void register() {
		KeyMappingHelper.registerKeyMapping(ROTATE);
		KeyMappingHelper.registerKeyMapping(STATISTICS);
		ClientTickEvents.START_CLIENT_TICK.register(Interaction::use);
		// The server leaves a field of ore where it is dug, so it does not flicker here either.
		ClientPlayerBlockBreakEvents.AFTER.register((level, player, pos, was) -> {
			if (was.getBlock() instanceof FieldBlock && !player.preventsBlockDrops()) {
				level.setBlock(pos, was, Block.UPDATE_ALL_IMMEDIATE);
			}
		});
		ClientTickEvents.END_CLIENT_TICK.register(Interaction::tick);
		HudElementRegistry.addLast(Throughput.id("target"), Interaction::hud);
		LevelRenderEvents.COLLECT_SUBMITS.register(Interaction::outline);
		LevelRenderEvents.BEFORE_BLOCK_OUTLINE.register(Interaction::hover);
		Throughput.placer = Interaction::place;
	}

	/** Null when the player is not looking at a machine. */
	public static @Nullable EntityDetail target() {
		return target;
	}

	/** The view of the core that only this class reads; see {@link #carriage}. */
	private static final int VIEW = 1;
	/** Half a carriage across, and its height, in tiles. */
	private static final double HALF_WIDTH = 1;
	private static final double HEIGHT = 2.6;
	private static final SectionFrame near = new SectionFrame();
	/** The carriage looked at, or -1. */
	private static int carriage = -1;

	/**
	 * Carriages move and so have no blocks. This finds the one under the crosshair
	 * from the core's own frame, unless a block is nearer.
	 */
	private static int carriage(Minecraft mc, ThroughputClient.View view) {
		if (mc.player == null || !(view.sim() instanceof LocalSimClient sim)
				|| view.sim().entities().stream().noneMatch(e -> e.entityClass() == Layout.CLASS_STOCK)) {
			return -1;
		}

		sim.host.setView(VIEW, view.surface(), Scale.chunk(mc.player.getBlockX()), Scale.chunk(mc.player.getBlockZ()), 1, 0);
		sim.host.copySections(VIEW, near);

		if (near.surface != view.surface()) {
			return -1;
		}

		// All of this in tiles, from the ground up.
		Vec3 at = mc.player.getEyePosition();
		Vec3 eye = new Vec3(Scale.tiles(at.x), Scale.tiles(at.y - view.y()), Scale.tiles(at.z));
		Vec3 look = mc.player.getLookAngle();
		double most = Scale.tiles(mc.player.blockInteractionRange()) + 1;

		if (mc.hitResult != null && mc.hitResult.getType() == HitResult.Type.BLOCK) {
			most = Math.min(most, Scale.tiles(mc.hitResult.getLocation().distanceTo(at)));
		}

		int found = -1;

		for (SectionFrame.Section s : near.sections) {
			for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
				SectionFrame.Carriage c = s.carriage(i);
				Protos.EntityProto p = view.sim().entity(c.proto());
				double far = p == null || c.height() > 0 ? Double.NaN : meets(eye, look, c, Math.max(p.w(), p.h()) / 2.0);

				if (far < most) {
					most = far;
					found = c.entity();
				}
			}
		}

		return found;
	}

	/** How far along {@code look} the box of a carriage is, or NaN if it is missed. */
	private static double meets(Vec3 eye, Vec3 look, SectionFrame.Carriage c, double half) {
		double turn = c.orientation() / 65536.0 * Math.TAU;
		// Its front points along (sin, -cos).
		double fx = Math.sin(turn);
		double fz = -Math.cos(turn);
		double dx = eye.x - c.x() / 256.0;
		double dz = eye.z - c.z() / 256.0;
		double[] from = {dx * fx + dz * fz, eye.y - HEIGHT / 2, dx * -fz + dz * fx};
		double[] way = {look.x * fx + look.z * fz, look.y, look.x * -fz + look.z * fx};
		double[] size = {half, HEIGHT / 2, HALF_WIDTH};
		double enter = 0;
		double leave = Double.MAX_VALUE;

		for (int i = 0; i < 3; i++) {
			if (Math.abs(way[i]) < 1e-9) {
				if (Math.abs(from[i]) > size[i]) {
					return Double.NaN;
				}

				continue;
			}

			double a = (-size[i] - from[i]) / way[i];
			double b = (size[i] - from[i]) / way[i];
			enter = Math.max(enter, Math.min(a, b));
			leave = Math.min(leave, Math.max(a, b));
		}

		return enter <= leave ? enter : Double.NaN;
	}

	/** Before the game handles the use key, which knows nothing of carriages. */
	/**
	 * Production statistics are on P, where players of factories look for them, and so are the game's own Other Players. As long as
	 * both share a key it opens ours, and with Shift the game's; nothing is taken from it on a server without a factory. This has
	 * to come before the game looks at its keys.
	 */
	private static void statistics(Minecraft mc) {
		KeyMapping theirs = mc.options.keyOtherPlayers;
		boolean shared = STATISTICS.same(theirs);

		while (STATISTICS.consumeClick()) {
			if (shared && (mc.hasShiftDown() || !StatisticsScreen.answered())) {
				continue;
			}

			while (shared && theirs.consumeClick()) {
				othersMoved |= mc.isMultiplayerServer();
			}

			mc.gui.setScreen(new StatisticsScreen());
		}

		if (othersMoved && !othersTold && mc.gui.screen() == null) {
			othersTold = true;
			mc.gui.chatListener().handleOverlay(Component.translatable("key.throughput.statistics.others", theirs.getTranslatedKeyMessage()));
		}
	}

	private static void use(Minecraft mc) {
		statistics(mc);

		if (carriage >= 0 && mc.gui.screen() == null && ghost(mc) == null) {
			while (mc.options.keyUse.consumeClick()) {
				ClientPlayNetworking.send(new OpenPayload(carriage));
			}
		}
	}

	private static void tick(Minecraft mc) {
		ThroughputClient.View view = ThroughputClient.view(mc.level);
		ChunkData.Entity e = null;

		if (view != null && mc.hitResult instanceof BlockHitResult hit && hit.getType() == BlockHitResult.Type.BLOCK
				&& mc.level.getBlockState(hit.getBlockPos()).is(Throughput.PART)) {
			e = ThroughputClient.entity(mc.level, hit.getBlockPos());
		}

		carriage = view == null ? -1 : carriage(mc, view);
		target = carriage >= 0 ? view.sim().detail(carriage) : e == null ? null : view.sim().detail(e.id());

		while (ROTATE.consumeClick()) {
			int step = mc.hasShiftDown() ? 12 : 4;

			if (ghost(mc) != null) {
				turned = turned + step & 15;
			} else if (target != null) {
				view.sim().push(Action.rotate(target.entity().id(), target.entity().dir() + step & 15));
			}
		}
	}

	/** The placement the player is aiming at, or null when holding nothing that builds. */
	public static @Nullable Ghost ghost(Minecraft mc) {
		return mc.player != null && mc.hitResult instanceof BlockHitResult ? ghost(mc, mc.player.getMainHandItem()) : null;
	}

	/** Where a builder points: unlike the game's own, this stops at the surface of water, or a pump would go where the lake bed is. */
	private static @Nullable BlockHitResult aim(Minecraft mc) {
		return mc.player.pick(mc.player.blockInteractionRange(), 1, !mc.player.isUnderWater()) instanceof BlockHitResult hit && hit.getType() == HitResult.Type.BLOCK ? hit : null;
	}

	private static @Nullable Ghost ghost(Minecraft mc, ItemStack stack) {
		SimClient sim = mc.level == null || mc.level.dimension() == Gallery.DIMENSION ? null : ThroughputClient.any();
		Protos protos = sim == null ? null : sim.protos();
		String name = stack.get(Throughput.SIM_ITEM);
		Protos.ItemProto item = protos == null || name == null ? null : protos.item(protos.itemId(name));
		Protos.EntityProto p = item == null ? null : protos.entity(item.places());

		BlockHitResult hit = p == null ? null : aim(mc);

		if (hit == null) {
			return null;
		}

		int dir = Math.floorMod(mc.player.getDirection().get2DDataValue() * 4 + 8 + turned, 16);
		boolean sideways = (dir & 7) == 4;
		int w = sideways ? p.h() : p.w();
		int d = sideways ? p.w() : p.h();
		int tx = Scale.tile(hit.getBlockPos().getX());
		int tz = Scale.tile(hit.getBlockPos().getZ());
		double aimX = Scale.tiles(hit.getLocation().x);
		double aimZ = Scale.tiles(hit.getLocation().z);

		// Against the side of a machine, build on the tile beside it.
		if (hit.getDirection().getAxis() != Direction.Axis.Y) {
			tx += hit.getDirection().getStepX();
			tz += hit.getDirection().getStepZ();
			aimX = tx + 0.5;
			aimZ = tz + 0.5;
		}

		int x = centre(tx, aimX, w);
		int z = centre(tz, aimZ, d);
		ChunkData.Entity e = new ChunkData.Entity(-1, item.places(), x, z, dir, 0, 0);
		int y = Surfaces.of(mc.level) >= 0 ? Surfaces.PART_Y : level(mc.level, hit);
		ThroughputClient.View view = ThroughputClient.view(mc.level, y);
		boolean clear = Obstacles.clear(mc.level, y, e, p, (px, pz) -> view != null && view.statics().peekAt(view.surface(), px, pz) != null);

		clear &= Bodies.other(mc.level, mc.player, y, e, p) == null;

		if (Surfaces.of(mc.level) < 0 && Shore.draws(p)) {
			clear &= Shore.wet(mc.level, y, e);
		}

		for (int cz = e.minZ(p); cz < e.minZ(p) + d; cz++) {
			for (int cx = e.minX(p); cx < e.minX(p) + w; cx++) {
				clear &= view == null || view.statics().peekAt(view.surface(), cx, cz) == null;
			}
		}

		return new Ghost(item.places(), Math.max(0, protos.qualityId(stack.get(Throughput.SIM_QUALITY))), x, y, z, dir, w, d, p.height(), clear);
	}

	/** In an ordinary world: the height a machine would stand on, pointed at like this. Beside a machine it is that machine's. */
	private static int level(Level level, BlockHitResult hit) {
		BlockPos pos = hit.getBlockPos();

		if (level.getBlockState(pos).is(Throughput.PART)) {
			int surface = Surfaces.at(level, pos.getY(), s -> ThroughputClient.any().chunk(s, Scale.chunk(pos.getX()), Scale.chunk(pos.getZ()))
					.coverage()[ChunkData.index(Scale.tile(pos.getX()), Scale.tile(pos.getZ()))] != 0);

			if (surface >= 0 && hit.getDirection() != Direction.UP) {
				return Surfaces.partY(surface);
			}
		}

		return level.getBlockState(pos).canBeReplaced() || hit.getDirection() != Direction.UP ? pos.getY() : pos.getY() + 1;
	}

	/** Odd widths centre on the tile, even ones on its edge nearest the aim. All in tiles. */
	private static int centre(int tile, double aim, int size) {
		return (size & 1) == 1 ? tile * 256 + 128 : (int) Math.round(aim) * 256;
	}

	private static boolean place(Player player, InteractionHand hand) {
		Minecraft mc = Minecraft.getInstance();
		if (player != mc.player || hand != InteractionHand.MAIN_HAND) {
			return false;
		}

		Ghost g = ghost(mc, player.getItemInHand(hand));

		if (g != null && Surfaces.of(mc.level) < 0) {
			ClientPlayNetworking.send(new PlacePayload(g.y, g.proto, g.x, g.z, (byte) g.dir, (byte) g.quality));
		} else if (g != null) {
			ThroughputClient.View view = ThroughputClient.view(mc.level);
			view.sim().push(Action.build(view.surface(), g.proto, g.x, g.z, g.dir, g.quality, 0));
		}

		return g != null;
	}

	/** One outline around the whole machine instead of one of its many blocks; true leaves it to the game. */
	private static boolean hover(LevelSubmitContext context, BlockOutlineRenderState block) {
		Minecraft mc = Minecraft.getInstance();
		ThroughputClient.View view = ThroughputClient.view(mc.level);
		ChunkData.Entity e = view == null || !mc.level.getBlockState(block.pos()).is(Throughput.PART) ? null
				: ThroughputClient.entity(mc.level, block.pos());
		Protos.EntityProto p = e == null ? null : view.sim().entity(e.proto());

		if (p == null) {
			// What is about to be built has an outline of its own.
			return ghost(mc) == null;
		}

		Vec3 cam = context.levelState().cameraRenderState.pos;
		var pose = context.poseStack();
		pose.pushPose();
		int y = Surfaces.partY(Math.max(0, Surfaces.at(mc.level, block.pos().getY(), s -> view.statics().peekAt(s, block.pos()) != null)));
		pose.translate(Scale.block(e.minX(p)) - cam.x, y - cam.y, Scale.block(e.minZ(p)) - cam.z);
		context.submitNodeCollector().submitShapeOutline(pose, Shapes.box(0, 0, 0, Scale.block(e.width(p)), Volume.of(p).top(e), Scale.block(e.depth(p))),
				RenderTypes.lines(), block.highContrast() ? HOVER_STRONG : HOVER, 3, block.isTranslucent());
		pose.popPose();
		return false;
	}

	private static void outline(LevelSubmitContext context) {
		Ghost g = ghost(Minecraft.getInstance());

		if (g == null) {
			return;
		}

		Vec3 cam = context.levelState().cameraRenderState.pos;
		var pose = context.poseStack();
		pose.pushPose();
		pose.translate(g.x * Scale.FX - Scale.blocks(g.w / 2.0) - cam.x, g.y - cam.y, g.z * Scale.FX - Scale.blocks(g.d / 2.0) - cam.z);
		// From here on in tiles.
		pose.scale(Scale.BLOCKS_PER_TILE, Scale.BLOCKS_PER_TILE, Scale.BLOCKS_PER_TILE);
		int color = g.clear ? CLEAR : BLOCKED;
		context.submitNodeCollector().submitShapeOutline(pose, Shapes.box(0.02, 0.02, 0.02, g.w - 0.02, g.height, g.d - 0.02),
				RenderTypes.lines(), color, 3, true);
		// A bar along the front edge shows which way it will face.
		double[] front = switch (g.dir >> 2) {
		case 0 -> new double[] {0.2, 0.06, g.w - 0.2, 0.2};
		case 1 -> new double[] {g.w - 0.2, 0.2, g.w - 0.06, g.d - 0.2};
		case 2 -> new double[] {0.2, g.d - 0.2, g.w - 0.2, g.d - 0.06};
		default -> new double[] {0.06, 0.2, 0.2, g.d - 0.2};
		};
		context.submitNodeCollector().submitShapeOutline(pose, Shapes.box(front[0], 0.02, front[1], front[2], 0.12, front[3]),
				RenderTypes.lines(), color, 3, true);
		pose.popPose();
	}

	/** Name and state of what the player looks at, at the top of the screen. */
	/** What {@link #doing} is the state of. */
	private static @Nullable EntityDetail told;
	private static State doing;

	private static void hud(GuiGraphicsExtractor out) {
		Minecraft mc = Minecraft.getInstance();
		EntityDetail d = target;
		SimClient sim = ThroughputClient.sim();
		Protos.EntityProto p = d == null || sim == null ? null : sim.entity(d.entity().proto());

		if (p == null || mc.gui.screen() != null) {
			return;
		}

		Component name = Names.of(Names.Kind.ENTITY, p.name());

		if (d != told) {
			told = d;
			doing = State.of(d);
		}

		String state = doing.text();

		if (d.status() == Layout.STATUS_WORKING && d.entityClass() == Layout.CLASS_CRAFTER) {
			state += " " + d.progress() * 100 / 65536 + "%";
		}

		int w = 24 + mc.font.width(name) + (state.isEmpty() ? 0 : 10 + mc.font.width(state));
		int x = (out.guiWidth() - w) / 2;
		Grey.panel(out, x, 5, w, 20);
		Grey.dot(out, x + 7, 11, doing.color());
		out.text(mc.font, name, x + 17, 11, Grey.TEXT, false);
		out.text(mc.font, state, x + 27 + mc.font.width(name), 11, Grey.DIM, false);
	}
}
