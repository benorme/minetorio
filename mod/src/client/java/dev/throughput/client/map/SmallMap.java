package dev.throughput.client.map;

import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.blaze3d.platform.Window;
import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.ResearchScreen;
import dev.throughput.mixin.client.DebugScreenOverlayAccessor;
import dev.throughput.nat.Layout;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.util.function.Consumer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElement;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.hud.VanillaHudElements;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.debug.DebugColumn;
import net.minecraft.client.gui.screens.ChatScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.player.Player;
import org.jspecify.annotations.Nullable;

/**
 * The land round the player at the top right, north up, a dot to a tile. In a world of the
 * factory's own it comes from the core and shows only what the player's side has seen; in an
 * ordinary one it is what the game has loaded, or had. It is made aside and only again when
 * something changed; a frame draws one picture. Client thread.
 */
public final class SmallMap {
	public static final KeyMapping KEY = new KeyMapping("key.throughput.small_map", InputConstants.UNKNOWN.getValue(), Interaction.ROTATE.getCategory());
	/** Sim chunks round the player's own that may show. */
	private static final int REACH = 5;
	/** The most tiles across, so that all of them are within that. */
	private static final int WIDEST = 2 * REACH * Layout.CHUNK - Layout.CHUNK / 2;
	private static final int MARGIN = 4;
	/** Less than this is no map. */
	private static final int LEAST = 40;

	/** The world one is in, and what of it is on the picture. */
	private static @Nullable Chart chart;
	private static @Nullable Chart drawn;
	private static @Nullable MapTexture texture;
	private static final Consumer<Chart.Land> NEWS = l -> {
		if (texture != null && texture.holds(l.cx, l.cz)) {
			texture.put(l.cx, l.cz, drawn.drawn(l));
		}
	};
	private static int shown;
	private static long drawing;

	private SmallMap() {
	}

	public static void register() {
		KeyMappingHelper.registerKeyMapping(KEY);
		KeyMappingHelper.registerKeyMapping(FreeMouse.KEY);
		KeyMappingHelper.registerKeyMapping(BigMap.KEY);
		ClientTickEvents.END_CLIENT_TICK.register(SmallMap::tick);
		HudElementRegistry.attachElementBefore(VanillaHudElements.CHAT, Throughput.id("small_map"), SmallMap::draw);
		// These have the same corner.
		HudElementRegistry.replaceElement(VanillaHudElements.MOB_EFFECTS, old -> new HudElement() {
			@Override
			public void update(DeltaTracker delta) {
				old.update(delta);
			}

			@Override
			public void extractRenderState(GuiGraphicsExtractor g) {
				g.pose().pushMatrix();
				g.pose().translate(-taken(g), 0);
				old.extractRenderState(g);
				g.pose().popMatrix();
			}
		});
	}

	/** Chunks asked for so far. */
	public static long questions() {
		return Chart.questions();
	}

	/** What the last go of questions took aside, and what a chunk of an ordinary world takes the client. */
	public static double millis() {
		return Chart.millis();
	}

	/** Its side in the frame before, 0 for none, and what that frame's took of the client's time. */
	public static int shown() {
		return shown;
	}

	public static double drawing() {
		return drawing / 1e6;
	}

	/** For tests: its upper edge, in the interface's units. */
	public static int upper() {
		return top();
	}

	/** Whether all that is in reach has been drawn. */
	public static boolean settled() {
		Minecraft mc = Minecraft.getInstance();
		return chart != null && mc.player != null && chart.settled(round(mc.player));
	}

	/** The colour shown for a tile, or 0. */
	public static int at(int x, int z) {
		return chart == null ? 0 : chart.at(x, z);
	}

	/** Something on these tiles is different now. */
	public static void changed(int surface, int x0, int z0, int x1, int z1) {
		Chart.changed(surface, x0, z0, x1, z1);
	}

	// ---- what is known ----

	private static void tick(Minecraft mc) {
		while (KEY.consumeClick()) {
			Settings.map(!Settings.map());
		}

		FreeMouse.tick(mc);

		SimClient any = ThroughputClient.any();
		Chart.session(any, mc.level != null && mc.player != null);
		BigMap.tick(mc);

		if (BigMap.shown()) {
			// Nothing below it is drawn, and so nobody says otherwise.
			shown = 0;
		}

		chart = mc.level == null || mc.player == null ? null : here(mc);

		if (chart == null) {
			drawn = null;
		}

		if (chart == null || BigMap.shown() || !Settings.map()) {
			return;
		}

		Strip.tick(any);
		chart.tick(mc, round(mc.player));
	}

	/** Of the world one is in: a surface of the factory's own, or a level as the game has it. */
	static Chart here(Minecraft mc) {
		int surface = Surfaces.of(mc.level);
		SimClient any = surface >= 0 ? ThroughputClient.any() : null;
		return any == null ? Chart.of(mc.level.dimension(), null) : Chart.of(surface, any);
	}

	static Chart.Want round(Player p) {
		return new Chart.Want(Scale.chunk(p.getBlockX()) + 0.5, Scale.chunk(p.getBlockZ()) + 0.5, REACH, REACH, false);
	}

	// ---- the picture ----

	/** Its side in the units of the interface; 0 for no map. */
	private static int side(int height) {
		int side = height / 4 & ~1;
		return chart == null || !Settings.map() || side < LEAST ? 0 : side;
	}

	/**
	 * How far down the game's own figures reach in this corner. While F3 is not open these are the few lines that a player
	 * keeps on all the time: the first stands at the left, the next here.
	 */
	private static int figures() {
		Minecraft mc = Minecraft.getInstance();

		if (mc.debugEntries.getCurrentlyEnabled().isEmpty()) {
			return 0;
		}

		DebugColumn right = ((DebugScreenOverlayAccessor) mc.gui.hud.getDebugOverlay()).throughput$right();

		if (right.getPreviousGroups().isEmpty() && right.getHeightSoFar() <= 2) {
			return 0;
		}

		// They may be smaller than everything else, see the overlay itself.
		Window w = mc.getWindow();
		int own = mc.options.debugGuiScale().get();
		int scale = own < 0 ? w.getGuiScale() : own == 0 ? w.calculateScale(0, mc.isEnforceUnicode()) / 2 : w.calculateScale(own, mc.isEnforceUnicode());
		return scale <= 0 || scale >= w.getGuiScale() ? right.getHeightSoFar() : Mth.ceil(right.getHeightSoFar() * scale / (float) w.getGuiScale());
	}

	/** The upper edge of the map, below such figures. */
	private static int top() {
		return MARGIN + figures();
	}

	/** Screens come first, and the game's own figures once F3 is open or there are too many of them. */
	private static boolean covered() {
		Minecraft mc = Minecraft.getInstance();
		Screen screen = mc.gui.screen();
		return mc.debugEntries.isOverlayVisible() || figures() > mc.getWindow().getGuiScaledHeight() / 2 || screen != null && !(screen instanceof FreeMouse) && !(screen instanceof ChatScreen);
	}

	/** Where the buttons begin. */
	private static int under(int height) {
		int side = side(height);
		return side == 0 ? top() : top() + side + MARGIN + (Strip.shown() ? Strip.HIGH + 1 : 0);
	}

	/** Where map, strip and buttons end, from the top; 0 without a map. */
	public static int foot() {
		return shown == 0 || covered() ? 0 : under(Minecraft.getInstance().getWindow().getGuiScaledHeight()) + Buttons.SIZE + 2;
	}

	/** Whether the mouse is on the strip below the map. */
	private static boolean strip(double x, double y) {
		Minecraft mc = Minecraft.getInstance();
		int side = side(mc.getWindow().getGuiScaledHeight());
		int left = mc.getWindow().getGuiScaledWidth() - MARGIN - side;
		int top = top() + side + 3;
		return side > 0 && Strip.shown() && x >= left - 2 && x < left + side + 2 && y >= top && y < top + Strip.HIGH;
	}

	static boolean click(Minecraft mc, double x, double y) {
		if (strip(x, y)) {
			Buttons.press(mc, ResearchScreen.KEY);
			return true;
		}

		int side = side(mc.getWindow().getGuiScaledHeight());
		int left = mc.getWindow().getGuiScaledWidth() - MARGIN - side;

		if (side > 0 && x >= left && x < left + side && y >= top() && y < top() + side) {
			Buttons.press(mc, BigMap.KEY);
			return true;
		}

		return Buttons.click(mc, x, y, mc.getWindow().getGuiScaledWidth() - MARGIN, under(mc.getWindow().getGuiScaledHeight()));
	}

	/** For tests: what the strip below the map says is being researched. */
	public static @Nullable String research() {
		return Strip.says();
	}

	/** For tests: the middle of that strip in the interface's units. */
	public static int[] researchAt() {
		Minecraft mc = Minecraft.getInstance();
		int side = side(mc.getWindow().getGuiScaledHeight());
		return new int[] {mc.getWindow().getGuiScaledWidth() - MARGIN - side / 2, top() + side + 3 + Strip.HIGH / 2};
	}

	/** For tests: the middle of a button in the interface's units. */
	public static int[] button(int i) {
		Minecraft mc = Minecraft.getInstance();
		return Buttons.at(i, mc.getWindow().getGuiScaledWidth() - MARGIN, under(mc.getWindow().getGuiScaledHeight()));
	}

	/** What it takes of the width. */
	private static int taken(GuiGraphicsExtractor g) {
		int side = side(g.guiHeight());
		return side == 0 || covered() ? 0 : side + 2 * MARGIN;
	}

	/** In the window's own pixels, so that every tile is as large as the next. */
	private static int pixelsToATile(int side) {
		int scale = Minecraft.getInstance().getWindow().getGuiScale();
		return Math.max(1, Mth.ceil(side * scale / (float) WIDEST)) << Settings.zoom();
	}

	private static void draw(GuiGraphicsExtractor g) {
		Minecraft mc = Minecraft.getInstance();
		long start = System.nanoTime();
		int side = covered() ? 0 : side(g.guiHeight());
		shown = side;

		if (covered() || mc.player == null) {
			return;
		}

		Buttons.draw(g, g.guiWidth() - MARGIN, under(g.guiHeight()));

		if (side == 0) {
			return;
		}

		if (texture == null || drawn != chart) {
			if (texture == null) {
				texture = new MapTexture();
			}

			if (drawn != null) {
				drawn.news.remove(NEWS);
			}

			texture.clear();
			chart.news.add(NEWS);
			drawn = chart;
		}

		float part = mc.getDeltaTracker().getGameTimeDeltaPartialTick(true);
		int per = pixelsToATile(side);
		double x = Math.floor(Scale.tiles(mc.player.getPosition(part).x) * per) / per;
		double z = Math.floor(Scale.tiles(mc.player.getPosition(part).z) * per) / per;
		double half = side * mc.getWindow().getGuiScale() / 2.0 / per;

		for (int cz = Math.floorDiv((int) Math.floor(z - half), Layout.CHUNK); cz <= Math.floorDiv((int) Math.floor(z + half), Layout.CHUNK); cz++) {
			for (int cx = Math.floorDiv((int) Math.floor(x - half), Layout.CHUNK); cx <= Math.floorDiv((int) Math.floor(x + half), Layout.CHUNK); cx++) {
				if (!texture.holds(cx, cz)) {
					Chart.Land l = chart.land(cx, cz);
					texture.put(cx, cz, l == null || l.dots == null ? null : chart.drawn(l));
				}
			}
		}

		int left = g.guiWidth() - MARGIN - side;
		int top = top();

		if (Strip.shown()) {
			Strip.draw(g, left, top + side + 3, side, mc.gui.screen() instanceof FreeMouse && strip(g.mouseX(), g.mouseY()));
		}

		float u = (float) (Mth.positiveModulo(x, MapTexture.DOTS) / MapTexture.DOTS);
		float v = (float) (Mth.positiveModulo(z, MapTexture.DOTS) / MapTexture.DOTS);
		float wide = (float) (half / MapTexture.DOTS);
		g.fill(left - 2, top - 2, left + side + 2, top + side + 2, 0xFF17191C);
		g.fill(left - 1, top - 1, left + side + 1, top + side + 1, 0xFF6F7478);
		g.blit(texture.view(), MapTexture.sampler(), left, top, left + side, top + side, u - wide, u + wide, v - wide, v + wide);
		g.enableScissor(left, top, left + side, top + side);

		for (AbstractClientPlayer p : mc.level.players()) {
			double dx = (Scale.tiles(p.getPosition(part).x) - x) / half * side / 2;
			double dz = (Scale.tiles(p.getPosition(part).z) - z) / half * side / 2;

			if (p != mc.player && !p.isInvisible() && !p.isSpectator() && Math.max(Math.abs(dx), Math.abs(dz)) < side / 2.0) {
				arrow(g, left + side / 2f + (float) dx, top + side / 2f + (float) dz, p.getViewYRot(part), 0xFF8FD0FF, 0.35f);
			}
		}

		arrow(g, left + side / 2f, top + side / 2f, mc.player.getViewYRot(part), 0xFFFFFFFF, 0.5f);
		g.disableScissor();
		drawing = System.nanoTime() - start;
	}

	/** Points where somebody looks: south at nought, and on clockwise. */
	static void arrow(GuiGraphicsExtractor g, float x, float y, float turn, int colour, float size) {
		g.pose().pushMatrix();
		g.pose().translate(x, y);
		g.pose().rotate((turn + 180) * Mth.DEG_TO_RAD);
		g.pose().scale(size, size);

		for (int pass = 0; pass < 2; pass++) {
			int out = 1 - pass;

			// Longer than wide and with a notch at the back, or one of the other corners could be its point.
			for (int row = 0; row < 8; row++) {
				int wide = (5 * row + 3) / 7;
				int gap = row - 4;
				int top = 2 * row - 9;
				int fill = pass == 0 ? 0xFF000000 : colour;
				g.fill(-wide - out, top - out, (gap < 1 ? 1 : 1 - gap) + out, top + 2 + out, fill);
				g.fill(Math.max(0, gap) - out, top - out, wide + 1 + out, top + 2 + out, fill);
			}
		}

		g.pose().popMatrix();
	}

	/** Closer or further away. */
	static void zoom(int by) {
		Settings.zoom(Math.clamp(Settings.zoom() + by, 0, 2));
	}
}
