package dev.throughput.client.map;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.ResearchScreen;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Seen;
import dev.throughput.world.Look;
import dev.throughput.world.ModelInfo;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElement;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.hud.VanillaHudElements;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.screens.ChatScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.util.Mth;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.material.MapColor;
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
	/** Chunks asked for in a tick of the game's: eighty a second at most. */
	private static final int AT_ONCE = 4;
	/** Ticks until what was seen is asked for again, and a chunk no event told of: ore grows less. */
	private static final int SEEN_AGE = 20;
	private static final int AGE = 1200;
	/** The same in an ordinary world, where nothing tells of what is dug and built; one chunk at a time. */
	private static final int LOOK_AGE = 100;
	/** Chunks kept of land the game has let go of. */
	private static final int KEPT = 8192;
	/** Steps down from the surface until there is something to see. */
	private static final int DEEP = 48;
	private static final int MARGIN = 4;
	/** Less than this is no map. */
	private static final int LEAST = 40;

	private static final class Land {
		final int cx;
		final int cz;
		byte @Nullable [] dots;
		/** Changed since, or not all of it was there. */
		boolean stale = true;
		int asked = Integer.MIN_VALUE / 2;

		Land(int cx, int cz) {
			this.cx = cx;
			this.cz = cz;
		}
	}

	private static final ExecutorService READER = Executors.newSingleThreadExecutor(r -> {
		Thread t = new Thread(r, "Throughput map");
		t.setDaemon(true);
		return t;
	});

	private static final Map<Long, Land> lands = new HashMap<>();
	/** The surface shown, or the level, and by whom it is told. */
	private static @Nullable Object where;
	private static @Nullable SimClient sim;
	private static @Nullable Seen seen;
	private static @Nullable MapTexture texture;
	private static int session;
	private static boolean busy;
	private static int now;
	private static int seenAsked;
	private static long questions;
	private static long nanos;
	private static int shown;
	private static long drawing;

	private SmallMap() {
	}

	public static void register() {
		KeyMappingHelper.registerKeyMapping(KEY);
		KeyMappingHelper.registerKeyMapping(FreeMouse.KEY);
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

	static long key(int cx, int cz) {
		return (long) cx << 32 | cz & 0xFFFFFFFFL;
	}

	/** Chunks asked for so far. */
	public static long questions() {
		return questions;
	}

	/** What the last question cost aside, and what a chunk of an ordinary world costs the client. */
	public static double millis() {
		return nanos / 1e6;
	}

	/** Its side in the frame before, 0 for none, and what that frame's took of the client's time. */
	public static int shown() {
		return shown;
	}

	public static double drawing() {
		return drawing / 1e6;
	}

	/** Whether all that is in reach has been drawn. */
	public static boolean settled() {
		return !busy && !lands.isEmpty() && lands.values().stream().noneMatch(l -> l.stale && known(l));
	}

	/** The colour shown for a tile, or 0. */
	public static int at(int x, int z) {
		Land l = lands.get(key(Math.floorDiv(x, Layout.CHUNK), Math.floorDiv(z, Layout.CHUNK)));
		return l == null || l.dots == null ? 0 : Colours.argb(l.dots[Math.floorMod(z, Layout.CHUNK) * Layout.CHUNK + Math.floorMod(x, Layout.CHUNK)]);
	}

	/** Something on these tiles is different now. */
	public static void changed(int surface, int x0, int z0, int x1, int z1) {
		if (!Integer.valueOf(surface).equals(where)) {
			return;
		}

		for (int cz = Math.floorDiv(z0, Layout.CHUNK); cz <= Math.floorDiv(z1, Layout.CHUNK); cz++) {
			for (int cx = Math.floorDiv(x0, Layout.CHUNK); cx <= Math.floorDiv(x1, Layout.CHUNK); cx++) {
				Land l = lands.get(key(cx, cz));

				if (l != null) {
					l.stale = true;
				}
			}
		}
	}

	// ---- what is known ----

	private static void tick(Minecraft mc) {
		while (KEY.consumeClick()) {
			Settings.map(!Settings.map());
		}

		FreeMouse.tick(mc);

		if (mc.level == null || mc.player == null || !Settings.map()) {
			if (where != null) {
				forget();
				where = null;
				sim = null;
			}

			return;
		}

		SimClient any = Surfaces.of(mc.level) >= 0 ? ThroughputClient.any() : null;
		Object here = any == null ? mc.level.dimension() : (Object) Surfaces.of(mc.level);

		if (!here.equals(where) || any != sim) {
			forget();
			where = here;
			sim = any;
		}

		Strip.tick(ThroughputClient.any());
		now++;
		int cx = Scale.chunk(mc.player.getBlockX());
		int cz = Scale.chunk(mc.player.getBlockZ());

		for (int z = cz - REACH; z <= cz + REACH; z++) {
			for (int x = cx - REACH; x <= cx + REACH; x++) {
				lands.computeIfAbsent(key(x, z), k -> new Land((int) (k >> 32), (int) (long) k));
			}
		}

		// What the core knows can be asked for again, what the game had loaded cannot.
		if (sim != null) {
			lands.values().removeIf(l -> far(l, cx, cz) > REACH + 1);
		} else if (lands.size() > KEPT + 256) {
			lands.values().stream().sorted(Comparator.comparingInt((Land l) -> far(l, cx, cz)).reversed()).limit(256).toList().forEach(l -> lands.remove(key(l.cx, l.cz)));
		}

		if (mc.isPaused()) {
			return;
		}

		if (sim == null) {
			look(mc.level, cx, cz);
		} else if (!busy) {
			ask(mc, sim, (Integer) where, cx, cz);
		}
	}

	private static int far(Land l, int cx, int cz) {
		return Math.max(Math.abs(l.cx - cx), Math.abs(l.cz - cz));
	}

	private static boolean known(Land l) {
		return sim == null || seen != null && seen.has(l.cx, l.cz);
	}

	private static List<Land> due(int cx, int cz) {
		return lands.values().stream().filter(l -> far(l, cx, cz) <= REACH && known(l) && (l.stale || now - l.asked >= AGE))
				.sorted(Comparator.comparing((Land l) -> !l.stale).thenComparing(l -> far(l, cx, cz)).thenComparing(l -> l.asked)).limit(AT_ONCE).toList();
	}

	/** One round of questions, and none before the last is answered. */
	private static void ask(Minecraft mc, SimClient sim, int surface, int cx, int cz) {
		boolean look = seen == null || now - seenAsked >= SEEN_AGE;
		List<Land> due = new ArrayList<>(due(cx, cz));

		if (!look && due.isEmpty()) {
			return;
		}

		int mine = session;
		due.forEach(l -> {
			l.stale = false;
			l.asked = now;
		});
		busy = true;
		questions += due.size() + (look ? 1 : 0);

		if (look) {
			seenAsked = now;
		}

		READER.execute(() -> {
			byte[][] got = new byte[due.size()][];
			Seen known = null;
			long start = System.nanoTime();

			try {
				known = look ? sim.seen(surface) : null;

				for (int i = 0; i < got.length; i++) {
					got[i] = dots(sim.protos(), sim.chunk(surface, due.get(i).cx, due.get(i).cz));
				}
			} finally {
				Seen all = known;
				long took = System.nanoTime() - start;
				mc.execute(() -> {
					busy = false;
					nanos = took;

					if (mine != session) {
						return;
					}

					seen = all == null ? seen : all;

					for (int i = 0; i < got.length; i++) {
						if (got[i] != null) {
							show(due.get(i), got[i]);
						}
					}
				});
			}
		});
	}

	/** Machines over ore over ground. A tree has one tile, but its crown is about three wide; ore it leaves in sight. */
	private static byte[] dots(Protos protos, SimClient.Statics s) {
		byte[] out = new byte[Layout.CHUNK * Layout.CHUNK];
		Map<Integer, Byte> ground = new HashMap<>();

		for (int i = 0; i < out.length; i++) {
			int on = s.coverage()[i];
			int ore = s.ore()[i];
			int tile = s.tile(i % Layout.CHUNK, i / Layout.CHUNK);

			if (on != 0) {
				Protos.EntityProto p = protos.entity(s.entities()[on - 1].proto());
				ModelInfo m = ModelInfo.of(p.name());

				if (p.entityClass() == Layout.CLASS_TREE) {
					crown(s, out, i);
				} else {
					out[i] = m != null && m.wild() != null ? Colours.wild(m.look()) : of(m);
				}
			} else if (out[i] == Colours.TREE) {
				continue;
			} else if (ore != 0) {
				out[i] = Colours.ore(protos.resources.get(ore - 1).name());
			} else {
				out[i] = tile == Layout.TILE_NONE ? Colours.NOTHING : ground.computeIfAbsent(tile, t -> Colours.ground(protos.tiles.get(t)));
			}
		}

		return out;
	}

	private static void crown(SimClient.Statics s, byte[] out, int at) {
		int x = at % Layout.CHUNK;
		int z = at / Layout.CHUNK;

		for (int oz = Math.max(0, z - 1); oz <= Math.min(Layout.CHUNK - 1, z + 1); oz++) {
			for (int ox = Math.max(0, x - 1); ox <= Math.min(Layout.CHUNK - 1, x + 1); ox++) {
				int i = oz * Layout.CHUNK + ox;

				if (i == at || s.coverage()[i] == 0 && s.ore()[i] == 0) {
					out[i] = Colours.TREE;
				}
			}
		}
	}

	private static byte of(@Nullable ModelInfo m) {
		return Colours.machine(m == null ? Look.plain() : m.look());
	}

	/**
	 * An ordinary world: one chunk a tick at most, and only what the game has. The one longest not
	 * looked at comes first, so that land which is not loaded keeps nothing else waiting.
	 */
	private static void look(ClientLevel level, int cx, int cz) {
		List<Land> due = lands.values().stream().filter(l -> far(l, cx, cz) <= REACH && now - l.asked >= (l.stale ? SEEN_AGE : LOOK_AGE))
				.sorted(Comparator.comparingInt((Land l) -> l.asked).thenComparingInt(l -> far(l, cx, cz))).toList();

		for (Land l : due) {
			l.asked = now;
			long start = System.nanoTime();
			byte[] dots = dots(level, l);

			if (dots != null) {
				nanos = System.nanoTime() - start;
				questions++;

				if (!Arrays.equals(dots, l.dots)) {
					show(l, dots);
				}

				return;
			}
		}
	}

	/** Null while none of it is loaded. What is missing stays as it was, and is looked for again soon. */
	private static byte @Nullable [] dots(ClientLevel level, Land l) {
		byte[] out = l.dots == null ? new byte[Layout.CHUNK * Layout.CHUNK] : l.dots.clone();
		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
		boolean any = false;
		l.stale = false;

		for (int part = 0; part < Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE * 4; part++) {
			int x0 = Scale.block(l.cx * Layout.CHUNK) + part % (2 * Scale.BLOCKS_PER_TILE) * 16;
			int z0 = Scale.block(l.cz * Layout.CHUNK) + part / (2 * Scale.BLOCKS_PER_TILE) * 16;

			if (!(level.getChunkSource().getChunk(x0 >> 4, z0 >> 4, ChunkStatus.FULL, false) instanceof LevelChunk chunk)) {
				l.stale = true;
				continue;
			}

			any = true;

			for (int x = x0; x < x0 + 16; x += Scale.BLOCKS_PER_TILE) {
				int before = Integer.MIN_VALUE;

				for (int z = z0; z < z0 + 16; z += Scale.BLOCKS_PER_TILE) {
					int y = chunk.getHeight(Heightmap.Types.WORLD_SURFACE, x & 15, z & 15);
					BlockState s = chunk.getBlockState(pos.set(x, y, z));

					for (int k = 0; k < DEEP && Colours.color(s) == MapColor.NONE && y > level.getMinY(); k++) {
						s = chunk.getBlockState(pos.set(x, --y, z));
					}

					int deep = 0;

					while (deep < 10 && !chunk.getFluidState(pos.set(x, y - deep, z)).isEmpty()) {
						deep++;
					}

					// Like the game's maps: a slope to the north is dark, one to the south light, and deep water dark.
					MapColor.Brightness light = deep > 0 ? deep > 7 ? MapColor.Brightness.LOW : deep > 3 ? MapColor.Brightness.NORMAL : MapColor.Brightness.HIGH
							: before == Integer.MIN_VALUE || y == before ? MapColor.Brightness.NORMAL : y > before ? MapColor.Brightness.HIGH : MapColor.Brightness.LOW;
					before = y;
					out[Math.floorMod(Scale.tile(z), Layout.CHUNK) * Layout.CHUNK + Math.floorMod(Scale.tile(x), Layout.CHUNK)] = Colours.block(s, light);
				}
			}
		}

		return any ? out : null;
	}

	private static void show(Land l, byte[] dots) {
		byte[] before = l.dots;
		l.dots = dots;

		if (texture != null && lands.get(key(l.cx, l.cz)) == l && texture.holds(l.cx, l.cz)) {
			put(l);

			// The field of ore next door may end here, or go on.
			for (int i = 0; i < 9; i++) {
				int dx = i % 3 - 1;
				int dz = i / 3 - 1;
				Land n = lands.get(key(l.cx + dx, l.cz + dz));

				if (i != 4 && n != null && n.dots != null && texture.holds(n.cx, n.cz)
						&& (Colours.reaches(n.dots, -dx, -dz) || Colours.reaches(before, dx, dz) || Colours.reaches(dots, dx, dz))) {
					put(n);
				}
			}
		}
	}

	private static void put(Land l) {
		byte[][] nine = new byte[9][];

		for (int i = 0; i < 9; i++) {
			Land n = lands.get(key(l.cx + i % 3 - 1, l.cz + i / 3 - 1));
			nine[i] = n == null ? null : n.dots;
		}

		texture.put(l.cx, l.cz, Colours.drawn(nine));
	}

	private static void forget() {
		session++;
		lands.clear();
		seen = null;

		if (texture != null) {
			texture.close();
			texture = null;
		}
	}

	// ---- the picture ----

	/** Its side in the units of the interface; 0 for no map. */
	private static int side(int height) {
		int side = height / 4 & ~1;
		return where == null || side < LEAST ? 0 : side;
	}

	/** Screens and the game's own figures come first. */
	private static boolean covered() {
		Minecraft mc = Minecraft.getInstance();
		Screen screen = mc.gui.screen();
		return mc.gui.hud.getDebugOverlay().showDebugScreen() || screen != null && !(screen instanceof FreeMouse) && !(screen instanceof ChatScreen);
	}

	/** Where the buttons begin. */
	private static int under(int height) {
		int side = side(height);
		return side == 0 ? MARGIN : side + 2 * MARGIN + (Strip.shown() ? Strip.HIGH + 1 : 0);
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
		int top = side + MARGIN + 3;
		return side > 0 && Strip.shown() && x >= left - 2 && x < left + side + 2 && y >= top && y < top + Strip.HIGH;
	}

	static boolean click(Minecraft mc, double x, double y) {
		if (strip(x, y)) {
			Buttons.press(mc, ResearchScreen.KEY);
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
		return new int[] {mc.getWindow().getGuiScaledWidth() - MARGIN - side / 2, side + MARGIN + 3 + Strip.HIGH / 2};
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

		if (texture == null) {
			texture = new MapTexture();
		}

		float part = mc.getDeltaTracker().getGameTimeDeltaPartialTick(true);
		int per = pixelsToATile(side);
		double x = Math.floor(Scale.tiles(mc.player.getPosition(part).x) * per) / per;
		double z = Math.floor(Scale.tiles(mc.player.getPosition(part).z) * per) / per;
		double half = side * mc.getWindow().getGuiScale() / 2.0 / per;

		for (int cz = Math.floorDiv((int) Math.floor(z - half), Layout.CHUNK); cz <= Math.floorDiv((int) Math.floor(z + half), Layout.CHUNK); cz++) {
			for (int cx = Math.floorDiv((int) Math.floor(x - half), Layout.CHUNK); cx <= Math.floorDiv((int) Math.floor(x + half), Layout.CHUNK); cx++) {
				if (!texture.holds(cx, cz)) {
					Land l = lands.get(key(cx, cz));

					if (l == null || l.dots == null) {
						texture.put(cx, cz, null);
					} else {
						put(l);
					}
				}
			}
		}

		int left = g.guiWidth() - MARGIN - side;
		int top = MARGIN;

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
	private static void arrow(GuiGraphicsExtractor g, float x, float y, float turn, int colour, float size) {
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
