package dev.throughput.client.map;

import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.blaze3d.platform.Window;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.stream.IntStream;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Options;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.util.FormattedCharSequence;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import org.jspecify.annotations.Nullable;

/** All the land one's side has seen, over the whole window, and the game goes on behind it. See docs/MAP.md. */
public final class BigMap extends Screen {
	public static final KeyMapping KEY = new KeyMapping("key.throughput.map", InputConstants.KEY_M, Interaction.ROTATE.getCategory());
	/** The window's pixels to a tile; below 1 they are halves of halves, so that a dot of a page is a pixel. */
	private static final double[] STEPS = {1 / 32.0, 1 / 16.0, 1 / 8.0, 1 / 4.0, 1 / 2.0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32};
	/** The part of the window's width one passes in a second with a key held. */
	private static final double PACE = 0.7;
	private static final int MARGIN = 4;
	private static final int ROW = 14;
	private static final int LIST = 110;

	/** Kept from one opening to the next. */
	private static int step = 8;
	private static @Nullable Pages pages;
	private static long drawing;

	private record World(Chart chart, String name) {
	}

	private Chart chart;
	private Pointed pointed;
	private double x;
	private double z;
	private List<World> worlds = List.of();
	private int firstWorld;
	private final Set<Direction> held = EnumSet.noneOf(Direction.class);
	private long moved = System.nanoTime();

	private BigMap(Minecraft mc) {
		super(Component.translatable("key.throughput.map"));
		SimClient sim = ThroughputClient.any();

		if (sim != null) {
			Chart.survey(sim);
		}

		this.chart = SmallMap.here(mc);
		this.pointed = new Pointed(this.chart);
		home();
	}

	// ---- from outside ----

	/** Whether it covers the window now. */
	public static boolean shown() {
		return Minecraft.getInstance().gui.screen() instanceof BigMap;
	}

	/** Once a tick of the game's. */
	static void tick(Minecraft mc) {
		while (KEY.consumeClick()) {
			if (mc.gui.screen() == null && mc.level != null && mc.player != null) {
				mc.gui.setScreen(new BigMap(mc));
			}
		}

		if (mc.level == null && pages != null) {
			pages.close();
			pages = null;
		}

		if (mc.gui.screen() instanceof BigMap m && mc.player != null) {
			m.follow(mc);
		}
	}

	private void follow(Minecraft mc) {
		// Another factory was opened, or this one closed.
		if (this.chart.sim != null && this.chart.sim != ThroughputClient.any()) {
			go(SmallMap.here(mc));
		}

		List<Chart> all = Chart.all();
		Set<String> names = new HashSet<>();
		all.forEach(c -> names.add(name(c)));
		this.worlds = all.stream().sorted(Comparator.comparingInt((Chart c) -> c.where instanceof Integer i ? i : Integer.MAX_VALUE).thenComparing(BigMap::name))
				.map(c -> new World(c, called(c, names))).toList();
		this.firstWorld = Math.clamp(this.firstWorld, 0, Math.max(0, this.worlds.size() - fits()));

		// What the game has loaded lies round the player, wherever one looks, and of another of its worlds there is no more than before.
		if (this.chart.sim != null || this.chart == SmallMap.here(mc)) {
			this.chart.tick(mc, this.chart.sim == null ? SmallMap.round(mc.player) : wanted());
		}

		int[] at = tile();
		this.pointed.look(at[0], at[1]);
	}

	/** As the surface is called, or the game's world. */
	private static String name(Chart c) {
		if (c.where instanceof Integer i) {
			List<Protos.SurfaceProto> all = c.sim == null ? List.of() : c.sim.protos().surfaces;
			return i < all.size() ? all.get(i).name() : "";
		}

		return ((ResourceKey<?>) c.where).identifier().toString();
	}

	/** A guest knows a world of the factory only by its number. */
	private static String called(Chart c, Set<String> names) {
		boolean unnamed = c.where instanceof ResourceKey<?> k && k.identifier().getNamespace().equals(Throughput.MOD_ID) && c.surface() >= 0;
		return unnamed ? "Factory world " + (c.surface() + 1) : Names.surface(name(c), names);
	}

	private Chart.Want wanted() {
		Window w = this.minecraft.getWindow();
		double chunk = STEPS[step] * Layout.CHUNK;
		return new Chart.Want(this.x / Layout.CHUNK, this.z / Layout.CHUNK, w.getWidth() / 2.0 / chunk, w.getHeight() / 2.0 / chunk, this.chart.sim != null);
	}

	private void go(Chart to) {
		this.chart = to;
		this.pointed = new Pointed(to);

		if (to == SmallMap.here(this.minecraft)) {
			home();
		} else {
			middle();
		}
	}

	/** Where the player is, if that is on this map. */
	private void home() {
		Minecraft mc = Minecraft.getInstance();
		this.x = Scale.tiles(mc.player.getX());
		this.z = Scale.tiles(mc.player.getZ());
	}

	/** In the middle of what is known, for one has no place there oneself. */
	private void middle() {
		int[] edge = {Integer.MAX_VALUE, Integer.MAX_VALUE, Integer.MIN_VALUE, Integer.MIN_VALUE};
		this.chart.lands().forEach(l -> {
			if (this.chart.known(l.cx, l.cz)) {
				edge[0] = Math.min(edge[0], l.cx);
				edge[1] = Math.min(edge[1], l.cz);
				edge[2] = Math.max(edge[2], l.cx + 1);
				edge[3] = Math.max(edge[3], l.cz + 1);
			}
		});
		this.x = edge[0] > edge[2] ? 0 : (edge[0] + edge[2]) / 2.0 * Layout.CHUNK;
		this.z = edge[0] > edge[2] ? 0 : (edge[1] + edge[3]) / 2.0 * Layout.CHUNK;
	}

	// ---- the picture ----

	/** Where the pointer is, in the window's own pixels from its middle. */
	private double[] pointer() {
		Window w = this.minecraft.getWindow();
		return new double[] {this.minecraft.mouseHandler.getScaledXPos(w) * w.getWidth() / w.getGuiScaledWidth() - w.getWidth() / 2.0,
				this.minecraft.mouseHandler.getScaledYPos(w) * w.getHeight() / w.getGuiScaledHeight() - w.getHeight() / 2.0};
	}

	private int[] tile() {
		double[] at = pointer();
		return new int[] {(int) Math.floor(this.x + at[0] / STEPS[step]), (int) Math.floor(this.z + at[1] / STEPS[step])};
	}

	/** The world behind it is hidden, and nothing of it need be made dim or blurred. */
	@Override
	public void extractBackground(GuiGraphicsExtractor g) {
		long start = System.nanoTime();
		double passed = Math.min(0.1, (start - this.moved) / 1e9);
		this.moved = start;
		Window w = this.minecraft.getWindow();
		double per = STEPS[step];
		double way = PACE * w.getWidth() / per * passed;

		for (Direction d : this.held) {
			this.x += d.getStepX() * way;
			this.z += d.getStepZ() * way;
		}

		if (pages == null || pages.chart() != this.chart) {
			if (pages != null) {
				pages.close();
			}

			pages = new Pages(this.chart);
		}

		int level = Math.max(0, 5 - step);
		int size = (int) Math.round(Pages.tiles(level) * per);
		int left = (int) Math.round(w.getWidth() / 2.0 - this.x * per);
		int top = (int) Math.round(w.getHeight() / 2.0 - this.z * per);
		g.fill(0, 0, this.width, this.height, Colours.argb(Colours.UNSEEN));
		g.pose().pushMatrix();
		g.pose().scale(1f / w.getGuiScale());

		for (int pz = Math.floorDiv(-top, size); pz <= Math.floorDiv(w.getHeight() - 1 - top, size); pz++) {
			for (int px = Math.floorDiv(-left, size); px <= Math.floorDiv(w.getWidth() - 1 - left, size); px++) {
				Pages.Page p = pages.page(level, px, pz);

				if (p != null) {
					g.blit(p.view, MapTexture.sampler(), left + px * size, top + pz * size, left + (px + 1) * size, top + (pz + 1) * size, 0, 1, 0, 1);
				}
			}
		}

		pages.work();
		frame(g, left, top, per);
		g.pose().popMatrix();
		drawing = System.nanoTime() - start;
	}

	/** Round the machine or the tile of ore the pointer is on. */
	private void frame(GuiGraphicsExtractor g, int left, int top, double per) {
		if (per < 2 || over(this.minecraft.mouseHandler.getScaledXPos(this.minecraft.getWindow()), this.minecraft.mouseHandler.getScaledYPos(this.minecraft.getWindow()))) {
			return;
		}

		ChunkData.Entity on = this.pointed.on();
		SimClient sim = ThroughputClient.any();
		Protos.EntityProto p = on == null || sim == null ? null : sim.entity(on.proto());

		if (p == null && this.pointed.ore() < 0) {
			return;
		}

		int[] at = tile();
		int x0 = left + (int) ((p == null ? at[0] : on.minX(p)) * per);
		int z0 = top + (int) ((p == null ? at[1] : on.minZ(p)) * per);
		int x1 = x0 + (int) ((p == null ? 1 : on.width(p)) * per);
		int z1 = z0 + (int) ((p == null ? 1 : on.depth(p)) * per);
		int colour = 0xD0FFFFFF;
		g.fill(x0 - 1, z0 - 1, x1 + 1, z0, colour);
		g.fill(x0 - 1, z1, x1 + 1, z1 + 1, colour);
		g.fill(x0 - 1, z0, x0, z1, colour);
		g.fill(x1, z0, x1 + 1, z1, colour);
	}

	@Override
	public void extractRenderState(GuiGraphicsExtractor g) {
		super.extractRenderState(g);
		players(g);
		list(g);
		boolean back = back(g.mouseX(), g.mouseY());
		int right = this.width - MARGIN;
		g.fill(right - Buttons.SIZE, MARGIN, right, MARGIN + Buttons.SIZE, 0xFF17191C);
		g.fill(right - Buttons.SIZE + 1, MARGIN + 1, right - 1, MARGIN + Buttons.SIZE - 1, back ? 0xFF8A9096 : 0xFF4A4E52);
		g.item(new ItemStack(Items.COMPASS), right - Buttons.SIZE + 2, MARGIN + 2);
		int[] at = tile();
		plate(g, MARGIN, this.height - MARGIN - ROW, String.format(Locale.ROOT, "x %d, z %d", Scale.block(at[0]), Scale.block(at[1])), 0xFFB8BCC0);
		String say = says();

		if (say != null) {
			List<FormattedCharSequence> lines = this.font.split(Component.literal(say), this.width - 4 * MARGIN);
			int wide = lines.stream().mapToInt(this.font::width).max().orElse(0) + 8;
			int high = lines.size() * 10 + 4;
			// Above the coordinates.
			int top = this.height - 2 * MARGIN - ROW - high;
			g.fill((this.width - wide) / 2, top, (this.width + wide) / 2, top + high, 0xD017191C);

			for (int i = 0; i < lines.size(); i++) {
				g.text(this.font, lines.get(i), (this.width - this.font.width(lines.get(i))) / 2, top + 3 + i * 10, 0xFFE8E8E8, false);
			}
		}

		if (back) {
			g.setTooltipForNextFrame(Component.literal("Back to yourself (").append(this.minecraft.options.keyJump.getTranslatedKeyMessage()).append(")"), g.mouseX(), g.mouseY());
		} else if (!over(g.mouseX(), g.mouseY())) {
			List<Component> lines = this.pointed.lines();

			if (!lines.isEmpty()) {
				g.setComponentTooltipForNextFrame(this.font, lines, g.mouseX(), g.mouseY());
			}
		}
	}

	private void plate(GuiGraphicsExtractor g, int x, int y, String text, int colour) {
		g.fill(x, y, x + this.font.width(text) + 8, y + ROW, 0xD017191C);
		g.text(this.font, text, x + 4, y + 3, colour, false);
	}

	/** What a player should know about an empty map, or null. */
	public @Nullable String says() {
		if (this.chart.sim != null) {
			return this.chart.seen() != null && this.chart.seen().count() == 0 ? "Nobody of your side has seen anything of this world yet" : null;
		}

		return !this.minecraft.hasSingleplayerServer() && StatisticsScreen.answered() ? "As a guest you see only the land you have been near. The whole factory will be here later." : null;
	}

	private void players(GuiGraphicsExtractor g) {
		if (this.chart != SmallMap.here(this.minecraft)) {
			return;
		}

		float part = this.minecraft.getDeltaTracker().getGameTimeDeltaPartialTick(true);

		for (AbstractClientPlayer p : this.minecraft.level.players()) {
			if (p != this.minecraft.player && !p.isInvisible() && !p.isSpectator()) {
				arrow(g, p, part, 0xFF8FD0FF, 0.5f);
			}
		}

		arrow(g, this.minecraft.player, part, 0xFFFFFFFF, 0.7f);
	}

	private void arrow(GuiGraphicsExtractor g, AbstractClientPlayer p, float part, int colour, float size) {
		double per = STEPS[step] / this.minecraft.getWindow().getGuiScale();
		float at = (float) (this.width / 2.0 + (Scale.tiles(p.getPosition(part).x) - this.x) * per);
		float down = (float) (this.height / 2.0 + (Scale.tiles(p.getPosition(part).z) - this.z) * per);

		if (at > -10 && at < this.width + 10 && down > -10 && down < this.height + 10) {
			SmallMap.arrow(g, at, down, p.getViewYRot(part), colour, size);
		}
	}

	// ---- the list of worlds ----

	private int fits() {
		return Math.max(1, (this.height - 3 * MARGIN - ROW) / ROW);
	}

	/** The row at a place, or -1. */
	private int row(double x, double y) {
		int i = (int) Math.floor((y - MARGIN) / ROW);
		return x < MARGIN || x >= MARGIN + LIST || i < 0 || i >= Math.min(fits(), this.worlds.size()) ? -1 : i + this.firstWorld;
	}

	private boolean back(double x, double y) {
		return x >= this.width - MARGIN - Buttons.SIZE && x < this.width - MARGIN && y >= MARGIN && y < MARGIN + Buttons.SIZE;
	}

	/** Whether something of the map's own lies there, and not the land. */
	private boolean over(double x, double y) {
		return row(x, y) >= 0 || back(x, y);
	}

	private void list(GuiGraphicsExtractor g) {
		int hot = row(g.mouseX(), g.mouseY());

		for (int i = this.firstWorld; i < Math.min(this.worlds.size(), this.firstWorld + fits()); i++) {
			World w = this.worlds.get(i);
			int y = MARGIN + (i - this.firstWorld) * ROW;
			boolean on = w.chart == this.chart;
			g.fill(MARGIN, y, MARGIN + LIST, y + ROW, 0xFF17191C);
			g.fill(MARGIN + 1, y + 1, MARGIN + LIST - 1, y + ROW - 1, i == hot ? 0xFF8A9096 : on ? 0xFF6F7478 : 0xFF33373B);
			g.text(this.font, cut(this.font, w.name, LIST - 8), MARGIN + 4, y + 3, on || i == hot ? 0xFFFFFFFF : 0xFFC8CCD0, false);
		}
	}

	private static String cut(Font font, String text, int room) {
		return font.width(text) <= room ? text : font.plainSubstrByWidth(text, room - font.width("…")).stripTrailing() + "…";
	}

	// ---- keys and mouse ----

	@Override
	public boolean mouseClicked(MouseButtonEvent event, boolean doubled) {
		int row = row(event.x(), event.y());

		if (event.isLeftMouse() && row >= 0) {
			go(this.worlds.get(row).chart);
			return true;
		}

		if (event.isLeftMouse() && back(event.x(), event.y())) {
			go(SmallMap.here(this.minecraft));
			return true;
		}

		return super.mouseClicked(event, doubled);
	}

	@Override
	public boolean mouseDragged(MouseButtonEvent event, double dx, double dy) {
		if (!event.isLeftMouse()) {
			return super.mouseDragged(event, dx, dy);
		}

		double per = STEPS[step] / this.minecraft.getWindow().getGuiScale();
		this.x -= dx / per;
		this.z -= dy / per;
		return true;
	}

	@Override
	public boolean mouseScrolled(double x, double y, double sideways, double by) {
		if (row(x, y) >= 0 && this.worlds.size() > fits()) {
			this.firstWorld = Math.clamp(this.firstWorld - (int) Math.signum(by), 0, this.worlds.size() - fits());
			return true;
		}

		double[] at = pointer();
		double before = STEPS[step];
		step = Math.clamp(step + (int) Math.signum(by), 0, STEPS.length - 1);
		// The tile below the pointer stays there.
		this.x += at[0] / before - at[0] / STEPS[step];
		this.z += at[1] / before - at[1] / STEPS[step];
		return true;
	}

	private static @Nullable Direction way(Options o, KeyEvent e) {
		return o.keyUp.matches(e) ? Direction.NORTH : o.keyDown.matches(e) ? Direction.SOUTH : o.keyLeft.matches(e) ? Direction.WEST : o.keyRight.matches(e) ? Direction.EAST : null;
	}

	@Override
	public boolean keyPressed(KeyEvent event) {
		Options o = this.minecraft.options;
		Direction way = way(o, event);

		if (way != null) {
			this.held.add(way);
			return true;
		}

		if (o.keyJump.matches(event)) {
			go(SmallMap.here(this.minecraft));
			return true;
		}

		if (KEY.matches(event) || o.keyInventory.matches(event)) {
			onClose();
			return true;
		}

		return super.keyPressed(event);
	}

	@Override
	public boolean keyReleased(KeyEvent event) {
		Direction way = way(this.minecraft.options, event);
		return way != null && this.held.remove(way) || super.keyReleased(event);
	}

	@Override
	public boolean isPauseScreen() {
		return false;
	}

	// ---- for tests ----

	/** Whether all that is wanted has been read and drawn. */
	public boolean settled() {
		boolean read = this.chart.sim == null && this.chart != SmallMap.here(this.minecraft)
				|| this.chart.settled(this.chart.sim == null ? SmallMap.round(this.minecraft.player) : wanted());
		return read && pages != null && pages.chart() == this.chart && pages.settled();
	}

	/** The middle of the window in tiles, and the pixels to one. */
	public double[] view() {
		return new double[] {this.x, this.z, STEPS[step]};
	}

	public void view(double x, double z, double per) {
		this.x = x;
		this.z = z;
		step = IntStream.range(0, STEPS.length).filter(i -> STEPS[i] >= per).findFirst().orElse(STEPS.length - 1);
	}

	public List<String> worldNames() {
		return this.worlds.stream().map(World::name).toList();
	}

	/** The middle of a row of the list in the interface's units, if it is in sight. */
	public double[] worldAt(int i) {
		return new double[] {MARGIN + LIST / 2.0, MARGIN + (i - this.firstWorld + 0.5) * ROW};
	}

	public int world() {
		return IntStream.range(0, this.worlds.size()).filter(i -> this.worlds.get(i).chart == this.chart).findFirst().orElse(-1);
	}

	public List<String> told() {
		return this.pointed.lines().stream().map(Component::getString).toList();
	}

	public int colour(int x, int z) {
		return this.chart.at(x, z);
	}

	/** What the last frame's map took of the client's time, and how many pieces of the picture there are. */
	public static double drawing() {
		return drawing / 1e6;
	}

	public static int pieces() {
		return pages == null ? 0 : pages.count();
	}
}
