package dev.throughput.client;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.screen.Facts;
import dev.throughput.client.screen.PowerHistory;
import dev.throughput.client.screen.Style;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.Action;
import dev.throughput.sim.OpenPayload;
import dev.throughput.world.Surfaces;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.renderer.rendertype.RenderTypes;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.context.UseOnContext;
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
	public static final KeyMapping ROTATE = new KeyMapping("key.throughput.rotate", InputConstants.KEY_R,
			KeyMapping.Category.register(Throughput.id("factory")));
	private static final int CLEAR = 0xFFE0A030;
	private static final int BLOCKED = 0xFFC03028;

	/** Where the item in hand would be built. Centre in 1/256 tile. */
	public record Ghost(int proto, int quality, int x, int z, int dir, int w, int d, int height, boolean clear) {
	}

	/** What the player is looking at, refreshed every tick. */
	private static @Nullable EntityDetail target;
	/** Turns given to the item in hand before placing it. */
	private static int turned;

	private Interaction() {
	}

	static void register() {
		KeyMappingHelper.registerKeyMapping(ROTATE);
		ClientTickEvents.START_CLIENT_TICK.register(Interaction::use);
		ClientTickEvents.END_CLIENT_TICK.register(Interaction::tick);
		HudElementRegistry.addLast(Throughput.id("target"), Interaction::hud);
		LevelRenderEvents.COLLECT_SUBMITS.register(Interaction::outline);
		Throughput.placer = Interaction::place;
	}

	/** Null when the player is not looking at a machine. */
	public static @Nullable EntityDetail target() {
		return target;
	}

	/** The view of the core that only this class reads; see {@link #carriage}. */
	private static final int VIEW = 1;
	/** Half a carriage across, and its height, in blocks. */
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

		sim.host.setView(VIEW, view.surface(), mc.player.getBlockX() >> 5, mc.player.getBlockZ() >> 5, 1, 0);
		sim.host.copySections(VIEW, near);

		if (near.surface != view.surface()) {
			return -1;
		}

		Vec3 eye = mc.player.getEyePosition();
		Vec3 look = mc.player.getLookAngle();
		double most = mc.player.blockInteractionRange() + 1;

		if (mc.hitResult != null && mc.hitResult.getType() == HitResult.Type.BLOCK) {
			most = Math.min(most, mc.hitResult.getLocation().distanceTo(eye));
		}

		int found = -1;

		for (SectionFrame.Section s : near.sections) {
			for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
				SectionFrame.Carriage c = s.carriage(i);
				Protos.EntityProto p = view.sim().entity(c.proto());
				double at = p == null || c.height() > 0 ? Double.NaN : meets(eye, look, c, Math.max(p.w(), p.h()) / 2.0);

				if (at < most) {
					most = at;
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
		double[] from = {dx * fx + dz * fz, eye.y - Surfaces.PART_Y - HEIGHT / 2, dx * -fz + dz * fx};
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
	private static void use(Minecraft mc) {
		if (carriage >= 0 && mc.gui.screen() == null && ghost(mc) == null) {
			while (mc.options.keyUse.consumeClick()) {
				ClientPlayNetworking.send(new OpenPayload(carriage));
			}
		}
	}

	private static void tick(Minecraft mc) {
		PowerHistory.tick(ThroughputClient.sim());
		ThroughputClient.View view = ThroughputClient.view(mc.level);
		ChunkData.Entity e = null;

		if (view != null && mc.hitResult instanceof BlockHitResult hit && hit.getType() == BlockHitResult.Type.BLOCK
				&& mc.level.getBlockState(hit.getBlockPos()).is(Throughput.PART)) {
			e = view.statics().peekAt(view.surface(), hit.getBlockPos().getX(), hit.getBlockPos().getZ());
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
		return mc.player != null && mc.hitResult instanceof BlockHitResult hit && hit.getType() == BlockHitResult.Type.BLOCK
				? ghost(mc, mc.player.getMainHandItem(), hit) : null;
	}

	private static @Nullable Ghost ghost(Minecraft mc, ItemStack stack, BlockHitResult hit) {
		ThroughputClient.View view = ThroughputClient.view(mc.level);
		Protos protos = view == null ? null : view.sim().protos();
		String name = stack.get(Throughput.SIM_ITEM);
		Protos.ItemProto item = protos == null || name == null ? null : protos.item(protos.itemId(name));
		Protos.EntityProto p = item == null ? null : protos.entity(item.places());

		if (p == null) {
			return null;
		}

		int dir = Math.floorMod(mc.player.getDirection().get2DDataValue() * 4 + 8 + turned, 16);
		boolean sideways = (dir & 7) == 4;
		int w = sideways ? p.h() : p.w();
		int d = sideways ? p.w() : p.h();
		BlockPos at = hit.getBlockPos();
		Vec3 aim = hit.getLocation();

		// Against the side of a machine, build beside it.
		if (hit.getDirection().getAxis() != Direction.Axis.Y) {
			at = at.relative(hit.getDirection());
			aim = Vec3.atCenterOf(at);
		}

		int x = centre(at.getX(), aim.x, w);
		int z = centre(at.getZ(), aim.z, d);
		ChunkData.Entity e = new ChunkData.Entity(-1, item.places(), x, z, dir, 0, 0);
		boolean clear = true;

		for (int tz = e.minZ(p); tz < e.minZ(p) + d; tz++) {
			for (int tx = e.minX(p); tx < e.minX(p) + w; tx++) {
				clear &= view.statics().peekAt(view.surface(), tx, tz) == null;
			}
		}

		return new Ghost(item.places(), Math.max(0, protos.qualityId(stack.get(Throughput.SIM_QUALITY))), x, z, dir, w, d, p.height(), clear);
	}

	/** Odd widths centre on the tile, even ones on its edge nearest the aim. */
	private static int centre(int tile, double aim, int size) {
		return (size & 1) == 1 ? tile * 256 + 128 : (int) Math.round(aim) * 256;
	}

	private static void place(UseOnContext context) {
		Minecraft mc = Minecraft.getInstance();
		ThroughputClient.View view = ThroughputClient.view(mc.level);

		if (view == null || context.getPlayer() != mc.player || context.getHand() != InteractionHand.MAIN_HAND) {
			return;
		}

		Ghost g = ghost(mc, context.getItemInHand(),
				new BlockHitResult(context.getClickLocation(), context.getClickedFace(), context.getClickedPos(), false));

		if (g != null) {
			view.sim().push(Action.build(view.surface(), g.proto, g.x, g.z, g.dir, g.quality, 0));
		}
	}

	private static void outline(LevelSubmitContext context) {
		Ghost g = ghost(Minecraft.getInstance());

		if (g == null) {
			return;
		}

		Vec3 cam = context.levelState().cameraRenderState.pos;
		var pose = context.poseStack();
		pose.pushPose();
		pose.translate(g.x / 256.0 - g.w / 2.0 - cam.x, Surfaces.PART_Y - cam.y, g.z / 256.0 - g.d / 2.0 - cam.z);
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
	private static void hud(GuiGraphicsExtractor out) {
		Minecraft mc = Minecraft.getInstance();
		EntityDetail d = target;
		SimClient sim = ThroughputClient.sim();
		Protos.EntityProto p = d == null || sim == null ? null : sim.entity(d.entity().proto());

		if (p == null || mc.gui.screen() != null) {
			return;
		}

		Component name = Names.of(Names.Kind.ENTITY, p.name());
		String state = Facts.status(d);

		if (d.status() == Layout.STATUS_WORKING && d.entityClass() == Layout.CLASS_CRAFTER) {
			state += " " + d.progress() * 100 / 65536 + "%";
		}

		int w = 24 + mc.font.width(name) + (state.isEmpty() ? 0 : 10 + mc.font.width(state));
		int x = (out.guiWidth() - w) / 2;
		Style.plate(out, x, 6, w, 18);
		Style.lamp(out, x + 7, 12, Style.stateColor(d));
		out.text(mc.font, name, x + 17, 11, Style.TEXT, false);
		out.text(mc.font, state, x + 27 + mc.font.width(name), 11, Style.AMBER, false);
	}
}
