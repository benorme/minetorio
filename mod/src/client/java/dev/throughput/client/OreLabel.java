package dev.throughput.client;

import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Land;
import dev.throughput.nat.Protos;
import dev.throughput.sim.PickPayload;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.Scale;
import java.util.Locale;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Util;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import org.jspecify.annotations.Nullable;

/** Over a field of ore a line under the crosshair says which it is and how much is left on that tile, as far off as one can pick it. Client thread. */
final class OreLabel {
	/** Ticks after which it is counted again, while one goes on looking. */
	private static final int AGAIN = 20;
	private static final int BELOW = 14;
	/** On the world itself, not on a plate. */
	private static final int TEXT = 0xFFC9C5BA;
	private static final int LEFT = 0xFFE0A030;

	/** What lies on a tile. {@code left} is in units, or in percent of what a usual well gives. */
	private record Lies(Component name, long left, boolean percent) {
	}

	/** A tile somebody looks at, and how much the core said was on it; -1 before it has said so. */
	private static final class Counted {
		final int surface;
		final int x;
		final int z;
		volatile int amount = -1;

		Counted(int surface, int x, int z) {
			this.surface = surface;
			this.x = x;
			this.z = z;
		}
	}

	private static @Nullable Lies shown;
	private static @Nullable Counted counted;
	private static int asked;

	private OreLabel() {
	}

	/** {@code busy}: something else stands under the crosshair. */
	static void tick(Minecraft mc, boolean busy) {
		shown = busy || mc.player == null || mc.level == null || mc.gui.hud.isHidden() ? null : find(mc);

		if (shown == null) {
			counted = null;
		}
	}

	private static @Nullable Lies find(Minecraft mc) {
		HitResult seen = mc.hitResult != null && mc.hitResult.getType() != HitResult.Type.MISS ? mc.hitResult : mc.player.pick(PickPayload.FAR, 1, false);

		if (!(seen instanceof BlockHitResult hit) || hit.getType() != HitResult.Type.BLOCK) {
			return null;
		}

		BlockPos pos = hit.getBlockPos();
		BlockState state = mc.level.getBlockState(pos);
		int tx = Scale.tile(pos.getX());
		int tz = Scale.tile(pos.getZ());
		// What the core knows of it is true; a field nobody has built on says itself how much is in it.
		ThroughputClient.View view = ThroughputClient.view(mc.level, pos.getY() + 1);
		SimClient.Statics s = view == null || view.sim().protos() == null ? null : view.statics().peek(view.surface(), tx >> 5, tz >> 5);
		int ore = s == null ? -1 : s.ore()[ChunkData.index(tx, tz)] - 1;

		if (ore >= 0) {
			Protos.ResourceProto r = view.sim().protos().resources.get(ore);
			long left = left(mc, view, s, tx, tz);
			return new Lies(Names.of(Names.Kind.ENTITY, r.name()), r.infinite() && r.normal() > 0 ? left * 100 / r.normal() : left, r.infinite());
		}

		return state.getBlock() instanceof FieldBlock f ? new Lies(Names.of(Names.Kind.ENTITY, f.ore.resource), FieldBlock.amount(state), f.ore == Land.Ore.OIL) : null;
	}

	/** What was read with the land grows old while a drill works on it, so whoever looks on has it counted again, aside. */
	private static long left(Minecraft mc, ThroughputClient.View view, SimClient.Statics s, int tx, int tz) {
		Counted c = counted;

		if (c == null || c.surface != view.surface() || c.x != tx || c.z != tz) {
			c = counted = new Counted(view.surface(), tx, tz);
			asked = mc.player.tickCount - AGAIN;
		}

		if (mc.player.tickCount - asked >= AGAIN || mc.player.tickCount < asked) {
			Counted now = c;
			asked = mc.player.tickCount;
			Util.backgroundExecutor().execute(() -> {
				try {
					int[] left = view.sim().fresh(now.surface, now.x >> 5, now.z >> 5).left();
					now.amount = left == null ? 0 : left[ChunkData.index(now.x, now.z)];
				} catch (RuntimeException e) {
					// The sim has closed.
					Throughput.LOG.debug("Ore was not counted", e);
				}
			});
		}

		return c.amount >= 0 ? c.amount : s.left() == null ? 0 : s.left()[ChunkData.index(tx, tz)];
	}

	static void hud(GuiGraphicsExtractor out) {
		Minecraft mc = Minecraft.getInstance();
		Lies l = shown;

		if (l == null || mc.gui.screen() != null) {
			return;
		}

		String left = l.percent ? l.left + " %" : String.format(Locale.ROOT, "%,d", l.left);
		int gap = 5;
		int w = mc.font.width(l.name) + gap + mc.font.width(left);
		int x = (out.guiWidth() - w) / 2;
		int y = out.guiHeight() / 2 + BELOW;
		out.text(mc.font, l.name, x, y, TEXT, true);
		out.text(mc.font, left, x + w - mc.font.width(left), y, LEFT, true);
	}

	/** For tests: what the line says, or null. */
	static @Nullable String text() {
		return shown == null ? null : shown.name.getString() + " " + shown.left + (shown.percent ? " %" : "");
	}
}
