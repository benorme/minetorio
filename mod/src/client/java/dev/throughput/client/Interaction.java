package dev.throughput.client;

import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.math.Axis;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.render.Hologram;
import dev.throughput.client.render.WireGuide;
import dev.throughput.client.screen.Grey;
import dev.throughput.client.screen.State;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Planned;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.Action;
import dev.throughput.sim.OpenPayload;
import dev.throughput.sim.PickPayload;
import dev.throughput.world.Carriage;
import dev.throughput.world.Cliff;
import dev.throughput.world.Dig;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.Reach;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.TrackPlan;
import dev.throughput.world.Volume;
import java.util.Arrays;
import java.util.List;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.fabricmc.fabric.api.event.client.player.ClientPlayerBlockBreakEvents;
import net.fabricmc.fabric.api.event.player.AttackBlockCallback;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.renderer.rendertype.RenderTypes;
import net.minecraft.client.renderer.state.level.BlockOutlineRenderState;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.Shapes;
import org.jspecify.annotations.Nullable;

/**
 * Looking at machines, and the outlines of them and of what is about to be built
 * ({@link Placing}). Reads the static cache, asks the server for every change, and
 * alters nothing itself. Client thread.
 */
public final class Interaction {
	static final KeyMapping.Category KEYS = KeyMapping.Category.register(Throughput.id("factory"));
	public static final KeyMapping ROTATE = new KeyMapping("key.throughput.rotate", InputConstants.KEY_R, KEYS);
	public static final KeyMapping STATISTICS = new KeyMapping("key.throughput.statistics", InputConstants.KEY_P, KEYS);
	/** The key opened ours where the game's own would have opened, and whether the player has been told how to get that. */
	private static boolean othersMoved;
	private static boolean othersTold;
	private static final int CLEAR = 0xFF7CC8FF;
	private static final int BLOCKED = 0xFFC03028;
	/** What has been asked for and is not there yet. */
	private static final int ASKED = 0x807CC8FF;
	/** Around the machine looked at: fainter than the game's own outline, as it is so much larger. The owner's wish 37. */
	private static final int HOVER = 0x59000000;
	private static final float HOVER_WIDTH = 2;
	private static final int HOVER_STRONG = 0xFF57FFE1;

	/** What the player is looking at, refreshed every tick. */
	private static @Nullable EntityDetail target;

	private Interaction() {
	}

	static void register() {
		KeyMappingHelper.registerKeyMapping(ROTATE);
		KeyMappingHelper.registerKeyMapping(STATISTICS);
		Wiring.register();
		CopySettings.register();
		ClientTickEvents.START_CLIENT_TICK.register(Interaction::use);
		// The server leaves a field of ore where it is dug, so it does not flicker here either.
		ClientPlayerBlockBreakEvents.AFTER.register((level, player, pos, was) -> {
			if ((was.getBlock() instanceof FieldBlock || Dig.seen.test(level, pos)) && !player.preventsBlockDrops()) {
				level.setBlock(pos, was, Block.UPDATE_ALL_IMMEDIATE);
			}
		});
		ClientTickEvents.END_CLIENT_TICK.register(Interaction::tick);
		HudElementRegistry.addLast(Throughput.id("target"), Interaction::hud);
		HudElementRegistry.addLast(Throughput.id("ore"), OreLabel::hud);
		HudElementRegistry.addLast(Throughput.id("wire"), Wiring::hud);
		LevelRenderEvents.COLLECT_SUBMITS.register(Interaction::outline);
		LevelRenderEvents.COLLECT_SUBMITS.register(WireGuide::submit);
		LevelRenderEvents.BEFORE_BLOCK_OUTLINE.register(Interaction::hover);
		AttackBlockCallback.EVENT.register(Flooring::attack);
		Throughput.placer = Placing::place;
		Dig.seen = (level, pos) -> {
			ThroughputClient.View v = ThroughputClient.view(level);
			int ore = v == null || pos.getY() != v.y() - 1 ? -1 : v.statics().ore(v.surface(), Scale.tile(pos.getX()), Scale.tile(pos.getZ()));
			return ore >= 0 && Dig.byHand(v.sim().protos().resources.get(ore));
		};
	}

	/** Null when the player is not looking at a machine. */
	public static @Nullable EntityDetail target() {
		return target;
	}

	/** Half a carriage across, and its height, in tiles. */
	private static final double HALF_WIDTH = 1;
	private static final double HEIGHT = 2.6;
	/** The carriage looked at, or -1. */
	private static int carriage = -1;

	/**
	 * Carriages move and so have no blocks. This finds the one under the crosshair
	 * from the core's own frame, unless a block is nearer.
	 */
	private static int carriage(Minecraft mc, ThroughputClient.View view) {
		SectionFrame near = mc.player == null ? null : Trains.near(view);

		if (near == null) {
			return -1;
		}

		// All of this in tiles, from the ground up.
		Vec3 at = mc.player.getEyePosition();
		Vec3 eye = new Vec3(Scale.tiles(at.x), Scale.tiles(at.y - view.y()), Scale.tiles(at.z));
		Vec3 look = mc.player.getLookAngle();
		double most = Scale.tiles(Reach.far(mc.player)) + 1;

		BlockHitResult before = Reach.first(mc.player, mc.player, 1);

		if (before.getType() == HitResult.Type.BLOCK) {
			most = Math.min(most, Scale.tiles(before.getLocation().distanceTo(at)));
		}

		int found = -1;

		for (SectionFrame.Section s : near.sections) {
			for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
				SectionFrame.Carriage c = s.carriage(i);
				Protos.EntityProto p = view.sim().entity(c.proto());
				double far = p == null ? Double.NaN : meets(eye, look, Trains.at(c, view), view.y(), Math.max(p.w(), p.h()) / 2.0);

				if (far < most) {
					most = far;
					found = c.entity();
				}
			}
		}

		return found;
	}

	/** How far along {@code look} the box of a carriage is, or NaN if it is missed. */
	private static double meets(Vec3 eye, Vec3 look, Carriage.Place at, int ground, double half) {
		// Its front points along (sin, -cos).
		double fx = at.sin();
		double fz = -at.cos();
		double dx = eye.x - Scale.tiles(at.x());
		double dz = eye.z - Scale.tiles(at.z());
		double[] from = {dx * fx + dz * fz, eye.y - Scale.tiles(at.y() - ground) - HEIGHT / 2, dx * -fz + dz * fx};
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
		rotate(mc);
		Gathering.tick(mc);
		CopySettings.begin(mc);
		Wiring.begin(mc);
		PlanHand.begin(mc);
		Placing.begin(mc);
		Flooring.begin(mc);

		if (carriage >= 0 && mc.gui.screen() == null && ghost(mc) == null) {
			while (mc.options.keyUse.consumeClick()) {
				ClientPlayNetworking.send(new OpenPayload(carriage));
			}
		}
	}

	/**
	 * The pick key on anything of ours: also on carriages and bent track, which the game knows no
	 * block of, on ore, and on things further off than one can reach. False leaves it to the game.
	 */
	public static boolean pick(Minecraft mc) {
		ThroughputClient.View view = mc.player == null || mc.player.isSpectator() ? null : ThroughputClient.view(mc.level);

		if (view == null || view.sim().protos() == null) {
			return false;
		}

		if (PlanHand.pick(mc)) {
			return true;
		}

		int entity = carriage;
		int x = 0;
		int z = 0;

		if (entity < 0) {
			HitResult seen = mc.hitResult != null && mc.hitResult.getType() != HitResult.Type.MISS ? mc.hitResult : mc.player.pick(PickPayload.FAR, 1, false);

			if (!(seen instanceof BlockHitResult hit) || hit.getType() != HitResult.Type.BLOCK) {
				return false;
			}

			BlockPos pos = hit.getBlockPos();
			x = Scale.tile(pos.getX());
			z = Scale.tile(pos.getZ());
			entity = mc.level.getBlockState(pos).is(Throughput.PART) ? ThroughputClient.id(mc.level, pos) : -1;

			if (entity < 0 && (Surfaces.of(mc.level) < 0 || !mc.level.getBlockState(pos).is(Throughput.LAID) && view.statics().ore(view.surface(), x, z) < 0)) {
				return false;
			}
		}

		// What is picked comes into the hand, so a wire that lay over the slot goes.
		Wiring.putAway();
		ClientPlayNetworking.send(new PickPayload(entity, view.surface(), x, z, -1, 0));
		ChunkData.Entity e = entity < 0 ? null : view.statics().peekAt(view.surface(), x, z);
		Protos.EntityProto p = e == null || e.id() != entity ? null : view.sim().entity(e.proto());

		if (p != null && p.is(Layout.PF_FACES)) {
			// The next one is to stand like it.
			Placing.face(mc, e.dir());
		}

		return true;
	}

	private static void tick(Minecraft mc) {
		ThroughputClient.View view = ThroughputClient.view(mc.level);
		int on = -1;

		if (view != null && mc.hitResult instanceof BlockHitResult hit && hit.getType() == BlockHitResult.Type.BLOCK
				&& mc.level.getBlockState(hit.getBlockPos()).is(Throughput.PART)) {
			on = ThroughputClient.id(mc.level, hit.getBlockPos());
		}

		carriage = view == null ? -1 : carriage(mc, view);
		target = carriage >= 0 ? view.sim().detail(carriage) : on < 0 ? null : view.sim().detail(on);

		CopySettings.tick(mc);
		Wiring.tick(mc);
		PlanHand.tick(mc);
		Placing.tick(mc);
		Flooring.tick(mc);
		Beyond.tick(mc, looked());
		OreLabel.tick(mc, target != null || covered());
	}

	/** What is looked at for its own sake. With a wire in hand one looks for an end, and what else a machine does would lie over that. */
	private static @Nullable EntityDetail looked() {
		return covered() ? null : target;
	}

	/** Whether a wire lies over what is in the slot, or settings are carried: what is there is then neither shown, turned nor built. */
	static boolean covered() {
		return Wiring.kind() != null || CopySettings.holding();
	}

	/** The machine turned last, the way it was asked to face, and when. What is known of it is a few ticks old, so the next press goes on from here. */
	private static int turned = -1;
	private static int turnedTo;
	private static int turnedAt;
	/** After so many ticks it is known whether it did. */
	private static final int TOLD = 20;

	/**
	 * The rotate key, for what is in hand or else what is looked at. The game gives a press to every
	 * bind on the same key: one that turned something is used up, so that it does not also do what
	 * another mod has there, such as loading a shader pack again. Before those look.
	 */
	private static void rotate(Minecraft mc) {
		while (ROTATE.consumeClick()) {
			int step = mc.hasShiftDown() ? 12 : 4;
			ThroughputClient.View view = ThroughputClient.view(mc.level);

			if (!Placing.turn(mc, step) && !Flooring.turn(mc)) {
				if (target == null || view == null) {
					continue;
				}

				int entity = target.entity().id();
				int since = mc.player.tickCount - turnedAt;
				turnedTo = (entity == turned && since >= 0 && since < TOLD ? turnedTo : target.entity().dir()) + step & 15;
				turned = entity;
				turnedAt = mc.player.tickCount;
				view.sim().push(Action.rotate(entity, turnedTo));
			}

			for (KeyMapping other : mc.options.keyMappings) {
				if (other != ROTATE && other.same(ROTATE)) {
					other.consumeClick();
				}
			}
		}
	}

	/** Whether a carriage is under the crosshair. */
	static boolean overCarriage() {
		return carriage >= 0;
	}

	/** The carriage under the crosshair, or -1. */
	static int carriage() {
		return carriage;
	}

	/** What a click would build now, or null when it would build nothing. */
	/** The track that a click would lay now, piece after piece; none if none is being laid. */
	public static List<TrackPlan.Piece> track(Minecraft mc) {
		return Laying.on() ? Laying.way(mc, ThroughputClient.sim().protos()) : List.of();
	}

	public static Placing.@Nullable Ghost ghost(Minecraft mc) {
		return Placing.ghost(mc);
	}

	/** For tests: what the shapes before one builds take, in the middle of so many times: of a tick, and aside when all round has to be gathered anew. */
	public static String cost(Minecraft mc) {
		long[] same = new long[2000];
		long[] anew = new long[60];

		for (int i = 0; i < same.length; i++) {
			long t = System.nanoTime();
			Beyond.tick(mc, target);
			OreLabel.tick(mc, target != null);
			same[i] = System.nanoTime() - t;
		}

		for (int i = 0; i < anew.length; i++) {
			long t = System.nanoTime();
			Beyond.again(ThroughputClient.any().protos());
			anew[i] = System.nanoTime() - t;
		}

		Arrays.sort(same);
		Arrays.sort(anew);
		return same[1000] / 1000.0 + " us a tick, " + anew[30] / 1000.0 + " us anew, at most " + anew[59] / 1000.0 + ", shown " + Arrays.toString(Beyond.shown());
	}

	/** For tests: how many tiles of each {@code Layout.AREA_*} of what stands round here are shown, and turrets for their range. */
	public static int[] areas() {
		return Beyond.shown();
	}

	/** For tests: whether those are of what stands there now. */
	public static boolean settled() {
		return Beyond.settled();
	}

	/** For tests: how much of the shape of what is in hand is to be seen, from 0 to 1. */
	public static float presence() {
		return Placing.presence();
	}

	/** For tests: what is said of the ore under the crosshair, or null. */
	public static @Nullable String ore() {
		return OreLabel.text();
	}

	/** One outline around the whole machine instead of one of its many blocks; true leaves it to the game. */
	private static boolean hover(LevelSubmitContext context, BlockOutlineRenderState block) {
		Minecraft mc = Minecraft.getInstance();
		ThroughputClient.View view = ThroughputClient.view(mc.level);
		ChunkData.Entity e = view == null || !mc.level.getBlockState(block.pos()).is(Throughput.PART) ? null
				: ThroughputClient.entity(mc.level, block.pos());

		if (e == null && target != null && target.entityClass() == Layout.CLASS_TRACK && mc.level.getBlockState(block.pos()).is(Throughput.PART)) {
			e = target.entity();
		}

		Protos.EntityProto p = e == null ? null : view.sim().entity(e.proto());

		// With a wire in hand the end that is meant has an outline, and with settings the machine.
		if (p != null && (CopySettings.holding() || Wiring.kind() != null && Wiring.place() != null)) {
			return false;
		}

		// What is about to be built has an outline of its own, and there is never more than one. While one digs it is that of what one digs.
		if (ghost(mc) != null && !Placing.digs()) {
			return false;
		}

		if (p == null) {
			return Flooring.spot(mc) == null;
		}

		Vec3 cam = context.levelState().cameraRenderState.pos;
		var pose = context.poseStack();
		pose.pushPose();
		Volume v = Volume.of(p);
		Cliff cliff = v.cliff();
		int y = Surfaces.partY(Math.max(0, Surfaces.at(mc.level, block.pos().getY(), s -> view.statics().peekAt(s, block.pos()) != null)));
		pose.translate((cliff == null ? Scale.block(e.minX(p)) : cliff.first(e.x())) - cam.x, y - cam.y,
				(cliff == null ? Scale.block(e.minZ(p)) : cliff.first(e.z())) - cam.z);
		context.submitNodeCollector().submitShapeOutline(pose, Shapes.box(0, 0, 0, cliff == null ? Scale.block(e.width(p)) : cliff.side(), height(p, e),
				cliff == null ? Scale.block(e.depth(p)) : cliff.side()),
				RenderTypes.linesTranslucent(), block.highContrast() ? HOVER_STRONG : HOVER, block.highContrast() ? 3 : HOVER_WIDTH, block.isTranslucent());
		pose.popPose();
		return false;
	}

	/** Of the box round a machine: over all one sees of it, and all that is solid. Rocks and trees differ from one to the next. */
	private static double height(Protos.EntityProto p, ChunkData.Entity e) {
		double solid = Volume.of(p).top(e);
		return Volume.of(p).natural() ? solid : Math.max(solid, Hologram.top(p));
	}

	private static void outline(LevelSubmitContext context) {
		Minecraft mc = Minecraft.getInstance();
		Placing.Ghost g = ghost(mc);

		// Track has a way of its own to show what is laid next.
		if (!Placing.track(mc, context) && g != null && !Placing.digs()) {
			outline(mc, context, g, g.clear() ? Hologram.Tone.CLEAR : Hologram.Tone.BLOCKED, Placing.presence());
		}

		Placing.eachAsked(a -> outline(mc, context, a, Hologram.Tone.ASKED, 1));
		PlanHand.outline(context);
		Beyond.draw(mc, context, g, looked());
		int stripes = Flooring.stripes(mc);
		Vec3 cam = context.levelState().cameraRenderState.pos;
		Flooring.each(mc, (x, z, tone) -> {
			var pose = context.poseStack();
			pose.pushPose();
			pose.translate(Scale.block(x) - cam.x, Surfaces.PART_Y - cam.y, Scale.block(z) - cam.z);
			Hologram.tile(context.submitNodeCollector(), pose, stripes, tone);
			context.submitNodeCollector().submitShapeOutline(pose, Shapes.box(0.03, 0.02, 0.03, Scale.BLOCKS_PER_TILE - 0.03, 0.021, Scale.BLOCKS_PER_TILE - 0.03),
					RenderTypes.lines(), color(tone), 2, true);
			pose.popPose();
		});
	}

	private static int color(Hologram.Tone tone) {
		return tone == Hologram.Tone.BLOCKED ? BLOCKED : tone == Hologram.Tone.ASKED ? ASKED : CLEAR;
	}

	/** What is to be built, in its own shape, so much of it as {@code seen} says, and round it the ground it will take. */
	private static void outline(Minecraft mc, LevelSubmitContext context, Placing.Ghost g, Hologram.Tone tone, float seen) {
		SimClient sim = ThroughputClient.any();
		Protos.EntityProto p = sim == null ? null : sim.entity(g.proto());

		if (p == null) {
			return;
		}

		Vec3 cam = context.levelState().cameraRenderState.pos;
		var pose = context.poseStack();
		Hologram.submit(context.submitNodeCollector(), pose, g.x() * Scale.FX - cam.x, g.y() + 0.01 - cam.y, g.z() * Scale.FX - cam.z, p, g.dir(),
				Scale.block((g.dir() & 7) == 4 ? g.d() : g.w()), Scale.block((g.dir() & 7) == 4 ? g.w() : g.d()), tone, seen);
		pose.pushPose();

		if ((g.dir() & 3) == 0) {
			pose.translate(Scale.block(g.minX()) - cam.x, g.y() - cam.y, Scale.block(g.minZ()) - cam.z);
		} else {
			// A carriage on slanting track.
			pose.translate(g.x() * Scale.FX - cam.x, g.y() - cam.y, g.z() * Scale.FX - cam.z);
			pose.rotateDegrees(Axis.YP, -22.5f * g.dir());
			pose.translate(-Scale.block(g.w()) / 2.0, 0, -Scale.block(g.d()) / 2.0);
		}

		context.submitNodeCollector().submitShapeOutline(pose, Shapes.box(0.03, 0.02, 0.03, Scale.block(g.w()) - 0.03, 0.021, Scale.block(g.d()) - 0.03),
				RenderTypes.linesTranslucent(), color(tone), 2, true);
		pose.popPose();
	}

	/** What {@link #doing} is the state of. */
	private static @Nullable EntityDetail told;
	private static State doing;

	/** Name and state of what the player looks at, at the top of the screen. */
	private static void hud(GuiGraphicsExtractor out) {
		Minecraft mc = Minecraft.getInstance();
		SimClient sim = ThroughputClient.sim();
		Planned.Ghost planned = PlanHand.aimed();
		Component plan = planned == null || sim == null || mc.gui.screen() != null ? null : PlanHand.state(mc);

		if (plan != null) {
			label(out, mc, Names.of(Names.Kind.ENTITY, sim.entity(planned.entity().proto()).name()), plan.getString(), PLANNED);
			return;
		}

		EntityDetail d = target;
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

		label(out, mc, name, state, doing.color());
	}

	/** The dot before the name of something planned. */
	private static final int PLANNED = 0xFF7CC8FF;

	private static void label(GuiGraphicsExtractor out, Minecraft mc, Component name, String state, int dot) {
		int w = 24 + mc.font.width(name) + (state.isEmpty() ? 0 : 10 + mc.font.width(state));
		int x = (out.guiWidth() - w) / 2;
		Grey.panel(out, x, 5, w, 20);
		Grey.dot(out, x + 7, 11, dot);
		out.text(mc.font, name, x + 17, 11, Grey.TEXT, false);
		out.text(mc.font, state, x + 27 + mc.font.width(name), 11, Grey.DIM, false);
	}
}
