package dev.throughput.client;

import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Planned;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.PickPayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Reach;
import dev.throughput.world.Scale;
import it.unimi.dsi.fastutil.ints.Int2IntOpenHashMap;
import java.util.List;
import java.util.Objects;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.minecraft.ChatFormatting;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.rendertype.RenderTypes;
import net.minecraft.network.chat.Component;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.Shapes;
import org.jspecify.annotations.Nullable;

/**
 * What one does by hand with something planned that one points at. A right click builds it from the bag, the way it is to stand and
 * with all it is to be set to; the button held on builds each one that comes under the crosshair. A left click takes the plan
 * back, held on one after the other. The pick key takes what builds it into the hand. The server decides. Client thread.
 */
public final class PlanHand {
	/** Ticks after which what was asked for and has not come is asked for again. */
	private static final int PATIENCE = 40;
	/** From one plan taken back to the next, as between two blocks of the game's. */
	private static final int PAUSE = 5;
	private static final int LINE = 0xFFB8E6FF;
	private static final int WITHOUT = 0x90B8E6FF;

	private static Plans.@Nullable Aimed aimed;
	/** Whether the button now down began on something planned. */
	private static boolean builds;
	private static boolean takes;
	private static int pause;
	/** Ghosts asked to be built or taken back, and when. */
	private static final Int2IntOpenHashMap asked = new Int2IntOpenHashMap();

	private PlanHand() {
	}

	/** What is planned under the crosshair, or null. */
	public static Planned.@Nullable Ghost aimed() {
		return aimed == null ? null : aimed.ghost();
	}

	/** Whether a click with the use key is for something planned: not with something else in hand that is built or placed there. */
	static boolean meant(Minecraft mc) {
		if (builds) {
			return true;
		}

		if (aimed == null || mc.player == null) {
			return false;
		}

		Protos.EntityProto held = Placing.inHand(mc);
		return held != null ? held == aimed.proto() : !(mc.player.getMainHandItem().getItem() instanceof BlockItem);
	}

	private static void look(Minecraft mc) {
		aimed = null;

		if (mc.player == null || mc.gui.screen() != null || mc.player.isSpectator() || Interaction.covered() || Interaction.overCarriage() || Laying.on()) {
			return;
		}

		Vec3 eye = mc.player.getEyePosition();
		Plans.Aimed found = Plans.along(eye, eye.add(mc.player.getLookAngle().scale(Reach.far(mc.player))));
		BlockHitResult hit = Placing.aim(mc, false);

		if (found != null && (hit == null || found.far() <= hit.getLocation().distanceTo(eye) + 1e-3)) {
			aimed = found;
		} else if (hit != null && !mc.level.getBlockState(hit.getBlockPos()).is(Throughput.PART)) {
			// Somebody stands in the middle of it.
			ThroughputClient.View view = ThroughputClient.view(mc.level);
			List<Planned.Ghost> on = view == null ? List.of() : Plans.on(Scale.tile(hit.getBlockPos().getX()), Scale.tile(hit.getBlockPos().getZ()));

			for (Planned.Ghost g : on) {
				Protos.EntityProto p = view.sim().entity(g.entity().proto());

				if (p != null && Plans.box(g.entity(), p, view.y()).contains(eye)) {
					aimed = new Plans.Aimed(g, p, 0);
				}
			}
		}

		if (aimed != null && asked.containsKey(aimed.ghost().entity().id())) {
			aimed = null;
		}
	}

	/** Before the game looks at its buttons, and before anything is placed. */
	static void begin(Minecraft mc) {
		int now = mc.player == null ? 0 : mc.player.tickCount;
		asked.int2IntEntrySet().removeIf(e -> now - e.getIntValue() > PATIENCE || now < e.getIntValue());
		look(mc);

		if (mc.player == null || mc.gui.screen() != null || !mc.options.keyUse.isDown()) {
			builds = false;
		}

		if (mc.player != null && !builds && meant(mc) && mc.options.keyUse.consumeClick()) {
			builds = build(mc, true) && mc.options.keyUse.isDown();
		}

		if (builds) {
			while (mc.options.keyUse.consumeClick()) {
				// Let go and pressed again between two looks; it goes on.
			}

			if (aimed != null) {
				build(mc, false);
			}
		}
	}

	/** After the game's tick: the crosshair is elsewhere now. */
	static void tick(Minecraft mc) {
		look(mc);
	}

	/** False if there is nothing to build it from; the player is told so if they have just {@code clicked}. */
	private static boolean build(Minecraft mc, boolean clicked) {
		ThroughputClient.View view = ThroughputClient.view(mc.level);
		Planned.Ghost g = aimed.ghost();
		ChunkData.Entity e = g.entity();

		if (view == null || !SimHost.inReach(mc.player, view.surface(), e, aimed.proto())) {
			return false;
		}

		if (!mc.player.hasInfiniteMaterials() && count(mc, view.sim().protos(), g) == 0) {
			if (clicked) {
				tell(mc, Component.translatable("throughput.plan.none", Names.of(Names.Kind.ITEM, view.sim().protos().item(g.item()).name())));
			}

			return false;
		}

		asked.put(e.id(), mc.player.tickCount);
		Placing.send(mc, view.y(), e.proto(), e.x(), e.z(), e.dir(), e.quality());
		mc.player.swing(InteractionHand.MAIN_HAND, mc.player.getMainHandItem().getInteractAnimation(), false);
		aimed = null;
		return true;
	}

	/** How many of what builds it are in the bag. */
	private static int count(Minecraft mc, Protos protos, Planned.Ghost g) {
		ItemStack one = Throughput.stack(protos, g.item(), g.entity().quality(), 1);
		int n = 0;

		for (ItemStack s : mc.player.getInventory().getNonEquipmentItems()) {
			n += s.is(Throughput.ITEM) && Objects.equals(one.get(Throughput.SIM_ITEM), s.get(Throughput.SIM_ITEM))
					&& Objects.equals(one.get(Throughput.SIM_QUALITY), s.get(Throughput.SIM_QUALITY)) ? s.getCount() : 0;
		}

		return n;
	}

	/** The attack key goes down. True if it is on something planned, and then the game does nothing with it. */
	public static boolean take(Minecraft mc) {
		takes = aimed != null;

		if (takes) {
			// At once: a quick click is over before anyone looks whether the button is down.
			back(mc);
		}

		return takes;
	}

	private static void back(Minecraft mc) {
		ThroughputClient.View view = ThroughputClient.view(mc.level);

		if (aimed != null && view != null) {
			asked.put(aimed.ghost().entity().id(), mc.player.tickCount);
			view.sim().push(Action.cancelGhost(aimed.ghost().entity().id()));
			mc.player.swing(InteractionHand.MAIN_HAND, mc.player.getMainHandItem().getAttackAnimation(), false);
			aimed = null;
			pause = PAUSE;
		}
	}

	/** Every tick, with the attack key {@code down} or not. True if the game is to leave its blocks alone. */
	public static boolean taking(Minecraft mc, boolean down) {
		takes &= down;
		pause = Math.max(0, pause - 1);

		if (!takes) {
			return false;
		}

		mc.gameMode.stopDestroyBlock();

		if (pause == 0) {
			back(mc);
		}

		return true;
	}

	/** The pick key. True if it is on something planned. */
	static boolean pick(Minecraft mc) {
		ThroughputClient.View view = ThroughputClient.view(mc.level);

		if (aimed == null || view == null) {
			return false;
		}

		ChunkData.Entity e = aimed.ghost().entity();
		Wiring.putAway();
		ClientPlayNetworking.send(new PickPayload(-1, view.surface(), e.x() >> 8, e.z() >> 8, aimed.ghost().item(), e.quality()));
		Placing.face(mc, e.dir());
		return true;
	}

	/** What is said of it at the top of the screen, or null. */
	static @Nullable Component state(Minecraft mc) {
		ThroughputClient.View view = ThroughputClient.view(mc.level);

		if (aimed == null || view == null) {
			return null;
		}

		return Component.translatable(mc.player.hasInfiniteMaterials() || count(mc, view.sim().protos(), aimed.ghost()) > 0 ? "throughput.plan.planned" : "throughput.plan.planned.none");
	}

	/** A line round the one a click is for. */
	static void outline(LevelSubmitContext context) {
		Minecraft mc = Minecraft.getInstance();
		ThroughputClient.View view = ThroughputClient.view(mc.level);

		if (aimed == null || view == null) {
			return;
		}

		AABB box = Plans.box(aimed.ghost().entity(), aimed.proto(), view.y());
		Vec3 cam = context.levelState().cameraRenderState.pos;
		boolean has = mc.player.hasInfiniteMaterials() || count(mc, view.sim().protos(), aimed.ghost()) > 0;
		var pose = context.poseStack();
		pose.pushPose();
		pose.translate(box.minX - cam.x, box.minY - cam.y, box.minZ - cam.z);
		context.submitNodeCollector().submitShapeOutline(pose, Shapes.box(0, 0.02, 0, box.getXsize(), box.getYsize() + 0.05, box.getZsize()),
				RenderTypes.linesTranslucent(), has ? LINE : WITHOUT, 2, true);
		pose.popPose();
	}

	private static void tell(Minecraft mc, Component what) {
		mc.gui.chatListener().handleOverlay(what.copy().withStyle(ChatFormatting.GOLD));
	}
}
