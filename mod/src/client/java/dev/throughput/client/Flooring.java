package dev.throughput.client;

import dev.throughput.Throughput;
import dev.throughput.client.render.Hologram;
import dev.throughput.mixin.client.KeyMappingAccessor;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Bodies;
import dev.throughput.world.Gallery;
import dev.throughput.world.Planet;
import dev.throughput.world.Reach;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import it.unimi.dsi.fastutil.longs.Long2LongMap;
import it.unimi.dsi.fastutil.longs.Long2LongOpenHashMap;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.ChatFormatting;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.tags.ItemTags;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.Vec3;
import org.jspecify.annotations.Nullable;

/**
 * Floors and made ground by hand: laid with the button that uses, tile by tile and without gaps
 * while it is held, and taken up with the one that breaks, by who has a floor or a pickaxe in hand.
 * As with machines the outline shows what a click does. Client thread.
 */
public final class Flooring {
	/** Ticks after which a tile that has not changed is taken to have been refused. */
	private static final int PATIENCE = 40;

	/** An item that lays something, and what it lays as it is turned now. */
	private record Held(ItemStack stack, Protos protos, int item, int quality) {
		int lays() {
			return this.protos.laid(this.item, turned);
		}
	}

	/** A tile and whether the item in hand can be laid on it. */
	public record Spot(int x, int z, boolean clear) {
	}

	/** Per tile asked for, the tile it was and the tick. */
	private static final Long2LongOpenHashMap asked = new Long2LongOpenHashMap();
	/** Of the stack in hand, less what has been asked for since. */
	private static int left;
	private static int turned;
	private static @Nullable Stroke stroke;
	/** Whether {@link #stroke} takes floors up. */
	private static boolean takes;
	/** Whether the button that breaks was down at the last look. */
	private static boolean pressed;
	private static @Nullable Level level;

	private Flooring() {
	}

	private static long key(int x, int z) {
		return (long) x << 32 | z & 0xFFFFFFFFL;
	}

	private static int x(long key) {
		return (int) (key >> 32);
	}

	private static int z(long key) {
		return (int) key;
	}

	private static @Nullable Held held(Minecraft mc) {
		ItemStack stack = mc.player == null || mc.level == null || mc.player.isSpectator() || mc.level.dimension() == Gallery.DIMENSION ? ItemStack.EMPTY : mc.player.getMainHandItem();
		// A wire in hand lies over what is in the slot.
		String name = Wiring.kind() != null ? null : stack.get(Throughput.SIM_ITEM);
		SimClient sim = name == null ? null : ThroughputClient.any();
		Protos protos = sim == null ? null : sim.protos();
		int item = protos == null ? -1 : protos.itemId(name);
		return item < 0 || protos.item(item).lays() < 0 ? null : new Held(stack, protos, item, Math.max(0, protos.qualityId(stack.get(Throughput.SIM_QUALITY))));
	}

	/** The core's own ground; in an ordinary world it is Minecraft's. */
	private static ThroughputClient.@Nullable View view(Minecraft mc) {
		return mc.level == null || Surfaces.of(mc.level) < 0 ? null : ThroughputClient.view(mc.level);
	}

	private static int tile(ThroughputClient.View view, int x, int z) {
		SimClient.Statics s = view.statics().latest(view.surface(), x >> 5, z >> 5);
		return s == null ? Layout.TILE_NONE : s.tile(x, z);
	}

	// ---- where ----

	/** The tile a click would lay the item in hand on, or null if it would lay nothing. */
	public static @Nullable Spot spot(Minecraft mc) {
		Held held = held(mc);
		ThroughputClient.View view = held == null || stroke != null || Interaction.overCarriage() ? null : view(mc);
		boolean free = view != null && !(mc.hitResult instanceof EntityHitResult);
		Spot out = free && space(held, view) ? out(mc, held, view) : null;
		BlockHitResult hit = !free || out != null ? null : aim(mc);

		if (hit == null) {
			return out;
		}

		BlockPos pos = hit.getBlockPos();
		int x = Scale.tile(pos.getX());
		int z = Scale.tile(pos.getZ());
		boolean clear = goes(mc, held, view, x, z);
		Direction face = hit.getDirection();

		if (!clear && face.getAxis() != Direction.Axis.Y && goes(mc, held, view, x + face.getStepX(), z + face.getStepZ())) {
			// Against the edge of a platform, or of a shore.
			return new Spot(x + face.getStepX(), z + face.getStepZ(), true);
		}

		// Nothing is said of a tile that has it already, or is about to.
		return !clear && (tile(view, x, z) == held.lays() || asked.containsKey(key(x, z)) || left(held) <= 0) ? null : new Spot(x, z, clear);
	}

	/** The tile beside a platform that one looks at from on top of it, where there is no block to point at. */
	private static @Nullable Spot out(Minecraft mc, Held held, ThroughputClient.View view) {
		Vec3 at = ground(mc);
		int x = at == null ? 0 : (int) Math.floor(at.x);
		int z = at == null ? 0 : (int) Math.floor(at.z);
		return at != null && tile(view, x, z) == Layout.TILE_NONE && goes(mc, held, view, x, z) ? new Spot(x, z, true) : null;
	}

	private static boolean space(Held held, ThroughputClient.View view) {
		return Planet.of(held.protos.surfaces.get(view.surface()).name()) == Planet.SPACE;
	}

	/** The ground pointed at, or null if something stands before it. Who crouches lays floors under machines. */
	private static @Nullable BlockHitResult aim(Minecraft mc) {
		BlockHitResult hit = Placing.aim(mc, mc.player.isSecondaryUseActive());
		return hit == null || hit.getBlockPos().getY() > Surfaces.GROUND_Y ? null : hit;
	}

	/** Where the crosshair meets the ground, in tiles, or null. */
	private static @Nullable Vec3 ground(Minecraft mc) {
		Vec3 eye = mc.player.getEyePosition();
		Vec3 look = mc.player.getLookAngle();
		double far = look.y > -1e-3 ? -1 : (Surfaces.PART_Y - eye.y) / look.y;

		if (far < 0 || far > Reach.far(mc.player)) {
			return null;
		}

		BlockHitResult hit = Placing.aim(mc, mc.player.isSecondaryUseActive());

		if (hit != null && hit.getBlockPos().getY() > Surfaces.GROUND_Y && hit.getLocation().distanceTo(eye) < far - 0.01) {
			return null;
		}

		Vec3 at = eye.add(look.scale(far));
		return new Vec3(Scale.tiles(at.x), 0, Scale.tiles(at.z));
	}

	private static int left(Held held) {
		return asked.isEmpty() ? held.stack.getCount() : left;
	}

	private static boolean goes(Minecraft mc, Held held, ThroughputClient.View view, int x, int z) {
		return why(mc, held, view, x, z) == null;
	}

	/** What keeps the item in hand from being laid on a tile, or null if nothing does. */
	private static @Nullable String why(Minecraft mc, Held held, ThroughputClient.View view, int x, int z) {
		SimClient.Statics s = view.statics().latest(view.surface(), x >> 5, z >> 5);

		if (s == null || asked.containsKey(key(x, z)) || left(held) <= 0 && !mc.player.hasInfiniteMaterials()) {
			return "There is none left";
		} else if (!SimHost.inReach(mc.player, view.surface(), x, z)) {
			return "That is too far away";
		}

		int is = s.tile(x, z);

		if (!held.protos.goesOn(held.item, turned, is, space(held, view)) || is == Layout.TILE_NONE && !beside(view, x, z)) {
			return "It does not go on such ground";
		}

		Protos.TileProto to = held.protos.tiles.get(held.lays());
		long more = to.mask() & ~(is == Layout.TILE_NONE ? 0 : held.protos.tiles.get(is).mask());
		ChunkData.Entity on = StaticCache.at(s, x, z);
		Protos.EntityProto p = on == null ? null : view.sim().entity(on.proto());
		return p != null && (p.mask() & more) != 0 ? "Something is in the way" : Bodies.buried(mc.level, x, z) ? "Somebody is in the way" : null;
	}

	/** Whether there is a platform next to open space, or will be. */
	private static boolean beside(ThroughputClient.View view, int x, int z) {
		for (Direction to : Direction.Plane.HORIZONTAL) {
			if (tile(view, x + to.getStepX(), z + to.getStepZ()) != Layout.TILE_NONE || asked.containsKey(key(x + to.getStepX(), z + to.getStepZ()))) {
				return true;
			}
		}

		return false;
	}

	/** Whether somebody has laid what is on a tile. */
	private static boolean laid(Protos protos, int tile) {
		return tile != Layout.TILE_NONE && tile < protos.tiles.size() && protos.tiles.get(tile).item() >= 0;
	}

	// ---- what is asked for ----

	/** Before the game handles its keys. */
	static void begin(Minecraft mc) {
		if (mc.player == null || mc.level != level) {
			level = mc.level;
			asked.clear();
			stroke = null;
			pressed = false;
			return;
		}

		Held held = held(mc);
		boolean free = mc.gui.screen() == null && Wiring.kind() == null;
		boolean breaks = free && mc.options.keyAttack.isDown();

		if (stroke != null && !(takes ? breaks && mayTake(mc.player.getMainHandItem(), held) : free && held != null && mc.options.keyUse.isDown())) {
			stroke = null;
		}

		if (stroke != null) {
			while ((takes ? mc.options.keyAttack : mc.options.keyUse).consumeClick()) {
				// Let go and pressed again between two looks; it goes on.
			}

			sweep(mc, held);
		} else if (breaks ? !pressed : free && ((KeyMappingAccessor) mc.options.keyAttack).getClickCount() > 0) {
			// Also when it was let go again before this tick.
			take(mc, held);
		} else if (free && held != null && !mc.player.isHandsBusy() && !mc.gameMode.isDestroying()) {
			for (Spot s = spot(mc); stroke == null && s != null && mc.options.keyUse.consumeClick(); s = spot(mc)) {
				press(mc, held, s);
			}
		}

		pressed = breaks;
	}

	private static boolean mayTake(ItemStack stack, @Nullable Held held) {
		return held != null || stack.is(ItemTags.PICKAXES);
	}

	private static void take(Minecraft mc, @Nullable Held held) {
		ThroughputClient.View view = mc.hitResult instanceof EntityHitResult || Interaction.overCarriage() ? null : view(mc);
		BlockHitResult hit = view == null || view.sim().protos() == null ? null : aim(mc);
		ItemStack stack = mc.player.getMainHandItem();

		if (hit == null || !mc.level.getBlockState(hit.getBlockPos()).is(Throughput.LAID)) {
			return;
		}

		if (!mayTake(stack, held)) {
			if (stack.isEmpty()) {
				mc.player.sendOverlayMessage(Component.literal("Take a floor or a pickaxe in hand to take this up").withStyle(ChatFormatting.GOLD));
			}

			return;
		}

		while (mc.options.keyAttack.consumeClick()) {
			// Ours, not the game's.
		}

		int x = Scale.tile(hit.getBlockPos().getX());
		int z = Scale.tile(hit.getBlockPos().getZ());
		takes = true;
		start(mc, x, z);
		lift(mc, view, List.of(new Action.Spot(x, z)));
	}

	private static void start(Minecraft mc, int x, int z) {
		Vec3 aim = ground(mc);
		stroke = new Stroke(x * Layout.FX + Layout.FX / 2, z * Layout.FX + Layout.FX / 2, 1, 1, Stroke.Ways.ALL, aim == null ? x + 0.5 : aim.x, aim == null ? z + 0.5 : aim.z);
	}

	private static void press(Minecraft mc, Held held, Spot s) {
		ThroughputClient.View view = view(mc);

		String why = why(mc, held, view, s.x, s.z);

		if (why != null) {
			mc.player.sendOverlayMessage(Component.literal(why).withStyle(ChatFormatting.GOLD));
			return;
		}

		ask(held, view, s.x, s.z);
		view.sim().push(Action.layFloor(view.surface(), held.item, held.quality, turned, List.of(new Action.Spot(s.x, s.z))));
		mc.player.swing(InteractionHand.MAIN_HAND, held.stack.getInteractAnimation(), false);

		if (mc.options.keyUse.isDown()) {
			takes = false;
			start(mc, s.x, s.z);
		}
	}

	private static void ask(Held held, ThroughputClient.View view, int x, int z) {
		left = left(held) - 1;
		note(view, x, z);
	}

	private static void note(ThroughputClient.View view, int x, int z) {
		asked.put(key(x, z), (long) tile(view, x, z) << 32 | Minecraft.getInstance().player.tickCount);
	}

	private static void sweep(Minecraft mc, @Nullable Held held) {
		ThroughputClient.View view = view(mc);
		Vec3 aim = view == null || view.sim().protos() == null ? null : ground(mc);
		List<Action.Spot> on = new ArrayList<>();

		for (int[] to : aim == null ? List.<int[]>of() : stroke.to(aim.x, aim.z)) {
			int x = to[0] >> 8;
			int z = to[1] >> 8;

			if (takes) {
				on.add(new Action.Spot(x, z));
			} else if (goes(mc, held, view, x, z)) {
				ask(held, view, x, z);
				on.add(new Action.Spot(x, z));
			}
		}

		if (takes) {
			lift(mc, view, on);
		} else if (!on.isEmpty()) {
			view.sim().push(Action.layFloor(view.surface(), held.item, held.quality, turned, on));
			mc.player.swing(InteractionHand.MAIN_HAND, held.stack.getInteractAnimation(), false);
		}
	}

	private static void lift(Minecraft mc, ThroughputClient.View view, List<Action.Spot> on) {
		List<Action.Spot> up = on.stream().filter(s -> !asked.containsKey(key(s.x(), s.z())) && laid(view.sim().protos(), tile(view, s.x(), s.z()))
				&& SimHost.inReach(mc.player, view.surface(), s.x(), s.z())).toList();

		if (!up.isEmpty()) {
			up.forEach(s -> note(view, s.x(), s.z()));
			view.sim().push(Action.takeFloor(view.surface(), up));
			mc.player.swing(InteractionHand.MAIN_HAND, mc.player.getMainHandItem().getInteractAnimation(), false);
		}
	}

	/** The game breaks no floor by itself: it would be gone for a moment and then come back. */
	static InteractionResult attack(Player player, Level level, InteractionHand hand, BlockPos pos, Direction face) {
		return level.isClientSide() && Surfaces.of(level) >= 0 && level.getBlockState(pos).is(Throughput.LAID) ? InteractionResult.FAIL : InteractionResult.PASS;
	}

	/** Whether the game uses the item again while its button is down. */
	static boolean lays() {
		return stroke != null && !takes;
	}

	/** The game uses the item, over something that {@link #begin} left to it. */
	static boolean place(Minecraft mc) {
		Held held = held(mc);

		if (held != null && view(mc) == null) {
			mc.player.sendOverlayMessage(Component.literal("Floors go on the factory's own ground only").withStyle(ChatFormatting.GOLD));
		}

		return held != null;
	}

	/** The rotate key while a floor is in hand: stripes lean the other way. */
	static boolean turn(Minecraft mc) {
		if (held(mc) == null) {
			return false;
		}

		turned ^= 1;
		return true;
	}

	/** After the game's tick: what was asked for has come, or will not. */
	static void tick(Minecraft mc) {
		ThroughputClient.View view = asked.isEmpty() ? null : view(mc);

		if (view == null || mc.player == null) {
			asked.clear();
			return;
		}

		asked.long2LongEntrySet().removeIf(e -> {
			int since = mc.player.tickCount - (int) e.getLongValue();
			return tile(view, x(e.getLongKey()), z(e.getLongKey())) != (int) (e.getLongValue() >> 32) || since > PATIENCE || since < 0;
		});
	}

	/** What a click would lay, and what has been asked for and is not there yet. */
	interface Drawn {
		void draw(int x, int z, Hologram.Tone tone);
	}

	static void each(Minecraft mc, Drawn to) {
		Spot s = spot(mc);

		if (s != null) {
			to.draw(s.x, s.z, s.clear ? Hologram.Tone.CLEAR : Hologram.Tone.BLOCKED);
		}

		if (!asked.isEmpty() && !takes) {
			for (Long2LongMap.Entry e : asked.long2LongEntrySet()) {
				to.draw(x(e.getLongKey()), z(e.getLongKey()), Hologram.Tone.ASKED);
			}
		}
	}

	/** Which way the stripes of what is in hand lean: 1 to the right, -1 to the left, 0 if it has none. */
	static int stripes(Minecraft mc) {
		Held held = held(mc);
		String art = held == null ? null : held.protos.tiles.get(held.lays()).art();
		return art == null || !art.contains("hazard") ? 0 : art.endsWith("/right") ? 1 : -1;
	}
}
