package dev.throughput.test;

import com.mojang.serialization.Lifecycle;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.LandScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Land;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.Exchange;
import dev.throughput.sim.SimHost;
import dev.throughput.world.FactoryLand;
import dev.throughput.world.Scale;
import dev.throughput.world.Sites;
import dev.throughput.world.Surfaces;
import dev.throughput.world.WorldKind;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.BooleanSupplier;
import java.util.function.Function;
import java.util.stream.IntStream;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.fabricmc.fabric.api.client.message.v1.ClientReceiveMessageEvents;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.gui.components.AbstractScrollArea;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;

/** The flat kind of world, as one finds it among the kinds of a new world. {@code -Pflat=<file.tps>}: by the rules of that file, with pictures. */
public final class FlatWorldTest implements FabricClientGameTest {
	private static final String FILE = System.getProperty("throughput.test.flat");
	private static final String SEED = System.getProperty("throughput.test.seed", "77000");
	private static final int DISTANCE = FILE != null ? 16 : 8;
	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		context.runOnClient(mc -> {
			mc.options.renderDistance().set(DISTANCE);
			ClientReceiveMessageEvents.GAME.register((text, overlay) -> this.chat.add(text.getString()));
		});

		if (FILE != null) {
			// What is drawn over the world is laid out for the window, so that must be as large as the pictures.
			context.getInput().resizeWindow(1600, 900);
			context.waitTicks(5);
		}

		try {
			Path rules = FILE != null ? Path.of(FILE) : Path.of("land.tps").toAbsolutePath();

			if (FILE == null) {
				try (InputStream in = FlatWorldTest.class.getResourceAsStream("/land.tps")) {
					Files.copy(in, rules, StandardCopyOption.REPLACE_EXISTING);
				}
			}

			forget();
			settings();
			before(rules);
			TestWorldSave save = begins();
			again(save);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		Throughput.LOG.info("FLAT all well");
	}

	/** As on a computer that has never seen the mod. */
	private static void forget() throws IOException {
		Path ours = FabricLoader.getInstance().getGameDir().resolve("throughput");

		if (Files.isDirectory(ours)) {
			try (Stream<Path> all = Files.walk(ours)) {
				for (Path p : all.sorted(Comparator.reverseOrder()).toList()) {
					Files.delete(p);
				}
			}
		}
	}

	private TestSingleplayerContext world() {
		TestSingleplayerContext g = this.context.worldBuilder().adjustSettings(w -> {
			w.setGameMode(WorldCreationUiState.SelectedGameMode.SURVIVAL);
			w.setSeed(SEED);
			w.setWorldType(kind(w));
		}).create();
		this.game = g;
		return g;
	}

	private <T> T host(Function<MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private static ServerPlayer player(MinecraftServer s) {
		return s.getPlayerList().getPlayers().getFirst();
	}

	private void until(String what, int seconds, BooleanSupplier done) {
		for (int i = 0; i < seconds * 10; i++) {
			if (done.getAsBoolean()) {
				return;
			}

			this.context.waitTicks(2);

			try {
				Thread.sleep(80);
			} catch (InterruptedException e) {
				throw new AssertionError(e);
			}
		}

		throw new AssertionError("not in " + seconds + " s: " + what);
	}

	/** A picture of the world, or of all that is drawn over it too. */
	private void shot(String name, boolean hud) {
		if (FILE != null) {
			hud(hud);
			this.context.takeScreenshot(TestScreenshotOptions.of("flat-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
		}
	}

	private void hud(boolean shown) {
		this.context.runOnClient(mc -> {
			if (mc.gui.hud.isHidden() == shown) {
				mc.gui.hud.toggle();
			}
		});
	}

	/** Looks at a tile from so many tiles south of it and so many blocks above the ground. */
	private void look(String name, double x, double z, double south, double up) {
		look(name, x, z, x, z + south, up);
	}

	private void look(String name, double x, double z, double fromX, double fromZ, double up) {
		if (FILE == null) {
			return;
		}

		noon();
		command("gamemode spectator @a");
		command(String.format(Locale.ROOT, "execute as @a in minecraft:overworld anchored eyes run teleport @s %.2f %.2f %.2f facing %.2f %d %.2f", Scale.blocks(fromX), Surfaces.PART_Y + up,
				Scale.blocks(fromZ), Scale.blocks(x), Surfaces.PART_Y, Scale.blocks(z)));
		drawn();
		shot(name, false);
	}

	/** A day passes in seven minutes here, and nobody wants pictures of the night. */
	private void noon() {
		host(s -> {
			SimHost h = SimHost.active();
			long day = h.protos().surfaces.getFirst().day();
			int percent = (1 << 24) / 100;
			long phase = (day - h.stats().tick() % day) * (1 << 24) / day;
			h.tell(Action.setDay(FactoryLand.SURFACE, new Action.Day((int) (phase % (1 << 24)), (int) day, 27 * percent, 43 * percent, 57 * percent, 73 * percent, 1 << 16)));
			return null;
		});
	}

	/** Until all there is to see from here is drawn. Not waitForChunksRender: it wants the corners of the square too, which are never sent. */
	private void drawn() {
		this.context.waitTicks(60);
		this.context.waitFor(mc -> mc.level.getChunkSource().getLoadedChunksCount() >= 3 * DISTANCE * DISTANCE && mc.levelRenderer.hasRenderedAllSections(), 20 * 300);
	}

	/** What is under the feet of the player, and what the core has there. */
	private void stands() {
		String wrong = host(s -> {
			ServerPlayer p = player(s);
			BlockPos below = p.blockPosition().below();

			if (p.level().dimension() != Level.OVERWORLD || p.getY() != Surfaces.PART_Y || p.level().getBlockState(below).isAir()) {
				return "stands at " + p.position() + " on " + p.level().getBlockState(below);
			}

			return null;
		});
		check(wrong == null, "one " + wrong);
	}

	/** What one can set for the land, as one sees it before the world is made. */
	private void settings() {
		if (FILE == null) {
			return;
		}

		this.context.runOnClient(mc -> CreateWorldScreen.openFresh(mc, () -> mc.gui.setScreen(new TitleScreen())));
		this.context.waitForScreen(CreateWorldScreen.class);
		this.context.runOnClient(mc -> {
			CreateWorldScreen screen = (CreateWorldScreen) mc.gui.screen();
			WorldCreationUiState w = screen.getUiState();
			w.setWorldType(kind(w));
			check(w.getSettings().selectedDimensions().bake(w.getSettings().datapackDimensions()).lifecycle() == Lifecycle.stable(), "Minecraft would warn of such a world");
			mc.gui.setScreen(w.getPresetEditor().createEditScreen(screen, w.getSettings()));
		});
		this.context.waitForScreen(LandScreen.class);
		this.context.waitTicks(5);
		shot("settings", true);
		int[] rows = this.context.computeOnClient(mc -> mc.gui.screen().children().stream().filter(AbstractScrollArea.class::isInstance).map(AbstractScrollArea.class::cast)
				.mapToInt(a -> a.getHeight()).toArray());
		check(rows.length == 1 && rows[0] > 100, "the list of settings is as high as " + IntStream.of(rows).boxed().toList());
		this.context.runOnClient(mc -> mc.gui.setScreen(new TitleScreen()));
		this.context.waitForScreen(TitleScreen.class);
	}

	private static WorldCreationUiState.WorldTypeEntry kind(WorldCreationUiState w) {
		return w.getNormalPresetList().stream().filter(e -> e.preset().is(Throughput.id("factory"))).findFirst()
				.orElseThrow(() -> new AssertionError("the flat world is not among the kinds of a new world"));
	}

	/** Without rules there is a meadow, and nothing else. */
	private void before(Path rules) {
		try (TestSingleplayerContext g = world()) {
			check(host(s -> SimHost.active() == null && FactoryLand.is(s)), "a flat world, and nothing runs without rules");
			this.context.waitTicks(20);
			stands();
			shot("no-rules", true);
			command("throughput start " + rules);
			begun();
		}
	}

	private void begun() {
		until("the land is there", 60, () -> host(s -> {
			SimHost h = SimHost.active();
			return h != null && Surfaces.of(s.overworld()) == FactoryLand.SURFACE && h.stats().entities() > 0;
		}));
		this.context.waitTicks(40);
		stands();
	}

	/** The tile dug last, what was left on it, and how much stood in the world: all of it is there again after it was saved. */
	private int[] dug;
	private int stood;
	private final Map<String, Integer> bag = new HashMap<>();

	/** All that was said to the player since the last world was opened. */
	private final List<String> chat = new CopyOnWriteArrayList<>();
	private static final String HANDS = " to make machines by hand";

	private long greeted() {
		return this.chat.stream().filter(s -> s.contains(HANDS)).count();
	}

	/** Of ore nobody says a word unasked: that is for one's eyes and the map, as in the original. */
	private void silent() {
		check(this.chat.stream().noneMatch(s -> s.toLowerCase(Locale.ROOT).matches(".*\\b(ore|iron|copper|coal|stone|blocks (north|east|south|west))\\b.*")), "nobody speaks of ore: " + this.chat);
	}

	/** Made as anybody makes it, by the buttons: the land comes after its first player then. */
	private TestWorldSave begins() {
		this.chat.clear();

		try (TestSingleplayerContext g = Buttons.world(this.context, WorldKind.Kind.FLAT, "Test of flat", SEED)) {
			this.game = g;
			TestWorldSave save = g.getWorldSave();
			begun();
			this.context.waitTicks(100);
			Throughput.LOG.info("FLAT the chat says {}", this.chat);
			check(greeted() == 1, "one is told once how to make things, not: " + this.chat);
			silent();
			drawn();
			shot("first", true);
			FactoryLand.OUTFIT.forEach((name, n) -> check(has(name) == n, "one begins with " + n + " " + name + ", not " + has(name)));
			int day = host(s -> SimHost.active().protos().surfaces.getFirst().day());
			Throughput.LOG.info("FLAT a day is {} ticks", day);
			check(FILE == null ? day == 21_000 : day > 0, "the day is as long as the rules say, not " + day);
			ore();

			if (FILE != null) {
				// What they give stands in the rules alone.
				fell("tree", "wood");
				fell("rock", "stone");
			}

			sights();
			FactoryLand.OUTFIT.keySet().forEach(name -> this.bag.put(name, has(name)));
			this.stood = host(s -> SimHost.active().stats().entities());
			return save;
		}
	}

	private void again(TestWorldSave save) {
		this.chat.clear();

		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			until("the land is there again", 60, () -> host(s -> SimHost.active() != null && Surfaces.of(s.overworld()) == FactoryLand.SURFACE));
			this.context.waitTicks(20);
			this.bag.forEach((name, n) -> check(has(name) == n, "nobody is given anything twice, but there are " + has(name) + " " + name + ", not " + n));
			check(host(s -> Stream.of(SimHost.active().read(FactoryLand.SURFACE, this.dug[0] >> 5, this.dug[1] >> 5).data().ore)
					.anyMatch(o -> o.tile() == ChunkData.index(this.dug[0], this.dug[1]) && o.amount() == this.dug[2])), "the tile that was dug at has as much as when it was saved");
			int stands = host(s -> SimHost.active().stats().entities());
			check(stands >= this.stood, stands + " things stand in the world, there were " + this.stood);
			drawn();
			check(greeted() == 0, "who has been here before is not told again: " + this.chat);
			silent();
			shot("again", true);
		}
	}

	private int has(String name) {
		return host(s -> IntStream.range(0, player(s).getInventory().getContainerSize()).mapToObj(player(s).getInventory()::getItem)
				.filter(i -> name.equals(Exchange.name(i))).mapToInt(ItemStack::getCount).sum());
	}

	/** What the command and a map are told is what lies there. */
	private void told(Land.Ore ore, Land.Patch p) {
		CompletableFuture<Optional<Sites.Site>> way = host(s -> Sites.nearest(s.overworld(), new BlockPos(0, Surfaces.PART_Y, 0), ore));
		until("the way to the nearest " + ore, 30, way::isDone);
		check(way.join().filter(f -> f.x() == p.x() && f.z() == p.z()).isPresent(), "the way to " + ore + " leads to " + way.join() + ", not " + p);
		int x = Scale.block(p.x());
		int z = Scale.block(p.z());
		Sites.Field f = host(s -> Sites.fields(s.overworld(), x, z, x, z)).stream().filter(g -> g.ore() == ore && g.x() == x && g.z() == z).findFirst().orElse(null);
		check(f != null, "a map finds nothing of " + ore + " at " + p.x() + ", " + p.z());
		Throughput.LOG.info("FLAT a map says {}", f);
		int r = p.reach();
		long[] holds = {0};
		host(s -> {
			for (int cz = p.z() - r >> 5; cz <= p.z() + r >> 5; cz++) {
				for (int cx = p.x() - r >> 5; cx <= p.x() + r >> 5; cx++) {
					for (ChunkData.Ore o : SimHost.active().read(FactoryLand.SURFACE, cx, cz).data().ore) {
						if (SimHost.active().protos().resources.get(o.resource()).name().equals(ore.resource)) {
							holds[0] += o.amount();
						}
					}
				}
			}

			return null;
		});
		check(f.amount() >= holds[0] * 0.9 && f.amount() <= holds[0] * 1.1, "a map says " + f.amount() + " " + ore + " where there is " + holds[0]);
	}

	/** A field is drawn where the core has it, to the last tile. */
	private void shown(Land.Patch p) {
		if (FILE == null) {
			return;
		}

		int side = 2 * p.reach() + 9;
		int x0 = p.x() - side / 2;
		int z0 = p.z() - side / 2;
		int[] core = host(s -> IntStream.range(0, side * side).map(i -> SimHost.active().chunk(FactoryLand.SURFACE, x0 + i % side >> 5, z0 + i / side >> 5)
				.ore()[ChunkData.index(x0 + i % side, z0 + i / side)] - 1).toArray());
		int[] drawn = this.context.computeOnClient(mc -> {
			ThroughputClient.View v = ThroughputClient.view(mc.level);
			return IntStream.range(0, side * side).map(i -> v.statics().ore(v.surface(), x0 + i % side, z0 + i / side)).toArray();
		});
		List<String> wrong = IntStream.range(0, side * side).filter(i -> core[i] != drawn[i]).mapToObj(i -> (x0 + i % side) + ", " + (z0 + i / side) + ": " + drawn[i] + " for " + core[i]).toList();
		Throughput.LOG.info("FLAT {} of {} tiles have ore, {} are drawn otherwise", IntStream.of(core).filter(o -> o >= 0).count(), side * side, wrong.size());
		check(wrong.isEmpty(), "ore is not drawn as it lies: " + wrong.stream().limit(5).toList());
	}

	/** One of each ore a player begins with lies near, and the core has what the land says is there. */
	private void ore() {
		for (Land.Ore ore : new Land.Ore[] {Land.Ore.IRON, Land.Ore.COPPER, Land.Ore.COAL, Land.Ore.STONE}) {
			Land.Patch p = host(s -> FactoryLand.nearest(SimHost.active(), FactoryLand.land(s), 0, 0, ore)).orElseThrow();
			check(Math.hypot(p.x(), p.z()) < 200, "the first " + ore + " lies at " + p.x() + ", " + p.z());
			Throughput.LOG.info("FLAT {} at {}, {}", ore, p.x(), p.z());
			told(ore, p);
			String name = ore.name().toLowerCase(Locale.ROOT);
			look(name, p.x(), p.z(), 22, 7);
			look(name + "-above", p.x(), p.z(), 14, 40);
			shown(p);
			String wrong = host(s -> {
				ChunkData c = SimHost.active().read(FactoryLand.SURFACE, p.x() >> 5, p.z() >> 5).data();
				Land.Ground g = FactoryLand.land(s).chunk(p.x() >> 5, p.z() >> 5);
				Protos protos = SimHost.active().protos();

				for (ChunkData.Ore o : c.ore) {
					Land.Ore is = g.ore(o.tile());

					if (is != null && (!is.resource.equals(protos.resources.get(o.resource()).name()) || g.amounts()[o.tile()] != o.amount())) {
						return "tile " + o.tile() + " has " + o + " and not " + g.amounts()[o.tile()] + " " + is;
					}
				}

				return c.ore.length == 0 ? "nothing" : null;
			});
			check(wrong == null, "at the first " + ore + ": " + wrong);
			dig(p);
		}
	}

	/** A piece dug by hand is in the bag, its tile has one less, and the ground is still there. Next to the ore there is nothing to dig. */
	private void dig(Land.Patch p) {
		command("gamemode survival @a");
		int[] tile = host(s -> {
			ChunkData.Ore o = SimHost.active().read(FactoryLand.SURFACE, p.x() >> 5, p.z() >> 5).data().ore[0];
			return new int[] {(p.x() >> 5 << 5) + (o.tile() & 31), (p.z() >> 5 << 5) + (o.tile() >> 5), o.resource(), o.amount()};
		});
		BlockPos at = new BlockPos(Scale.block(tile[0]), Surfaces.PART_Y - 1, Scale.block(tile[1]));
		String item = host(s -> {
			Protos protos = SimHost.active().protos();
			return protos.item(protos.resources.get(tile[2]).item()).name();
		});
		int before = has(item);
		String wrong = host(s -> {
			ServerPlayer player = player(s);
			BlockState ground = player.level().getBlockState(at);

			if (ground.getDestroyProgress(player, player.level(), at) <= 0) {
				return "cannot be dug: " + ground;
			}

			player.gameMode.destroyBlock(at);
			return player.level().getBlockState(at) == ground ? null : "the ground went with it";
		});
		check(wrong == null, wrong);
		check(has(item) == before + 1, "one piece of " + item + " is dug, not " + (has(item) - before));
		until("a piece less on the tile", 10, () -> host(s -> Stream.of(SimHost.active().read(FactoryLand.SURFACE, p.x() >> 5, p.z() >> 5).data().ore)
				.anyMatch(o -> o.tile() == ChunkData.index(tile[0], tile[1]) && o.amount() == tile[3] - 1)));
		this.dug = new int[] {tile[0], tile[1], tile[3] - 1};
		looksAt(tile[0], tile[1], tile[2], tile[3] - 1);
		float hard = host(s -> {
			ServerPlayer player = player(s);
			BlockPos beside = new BlockPos(0, Surfaces.PART_Y - 1, 0);
			BlockState ground = player.level().getBlockState(beside);
			return ground.getDestroyProgress(player, player.level(), beside) - (ground.getDestroySpeed(player.level(), beside) < 0 ? 0 : player.getDestroySpeed(ground) / ground.getDestroySpeed(player.level(), beside) / (player.hasCorrectToolForDrops(ground) ? 30 : 100));
		});
		check(Math.abs(hard) < 1e-6, "where no ore lies the ground is dug as in any world");
	}

	/** The line under the crosshair says what lies there and how much, also of a tile just dug at, and nothing where there is none. */
	private void looksAt(int x, int z, int resource, int amount) {
		String at = "execute as @a in minecraft:overworld anchored eyes run teleport @s " + (Scale.block(x) + 4) + " " + Surfaces.PART_Y + " " + (Scale.block(z) + 1) + " facing ";
		command(at + (Scale.block(x) + 1) + " " + Surfaces.PART_Y + " " + (Scale.block(z) + 1));
		String want = this.context.computeOnClient(mc -> Names.of(Names.Kind.ENTITY, SimHost.active().protos().resources.get(resource).name()).getString()) + " " + amount;
		String[] says = {null};
		until("the line under the crosshair says " + want, 30, () -> want.equals(says[0] = this.context.computeOnClient(mc -> Interaction.ore())));
		shot("ore-line-" + resource, true);
		command(at + (Scale.block(x) + 4) + " " + (Surfaces.PART_Y + 40) + " " + (Scale.block(z) + 2));
		until("and nothing of the sky", 10, () -> this.context.computeOnClient(mc -> Interaction.ore()) == null);
	}

	/** A tree or a rock near the start, struck by hand from beside it: it is gone, and the bag has more of what it is made of. */
	private void fell(String kind, String item) {
		int[] e = host(s -> {
			SimHost h = SimHost.active();
			double[] at = find(h, kind, 0, 0);
			check(at != null, "there is a " + kind + " near the start");
			ChunkData.Entity found = Stream.of(h.read(FactoryLand.SURFACE, (int) Math.floor(at[0]) >> 5, (int) Math.floor(at[1]) >> 5).data().entities)
					.filter(o -> o.x() == at[0] * Layout.FX && o.z() == at[1] * Layout.FX).findFirst().orElseThrow();
			return new int[] {found.id(), (int) Math.floor(at[0]), (int) Math.floor(at[1])};
		});
		BlockPos at = new BlockPos(Scale.block(e[1]), Surfaces.PART_Y, Scale.block(e[2]));
		command("gamemode survival @a");
		command("execute in minecraft:overworld run teleport @a " + (at.getX() + 3.5) + " " + Surfaces.PART_Y + " " + (at.getZ() + 0.5));
		until("the " + kind + " stands in the world", 30, () -> host(s -> s.overworld().isLoaded(at) && s.overworld().getBlockState(at).is(Throughput.PART)));
		int before = has(item);
		host(s -> player(s).gameMode.destroyBlock(at));
		until("the " + kind + " is gone and gave " + item, 10, () -> has(item) > before
				&& host(s -> SimHost.active().entity(e[0]) == null && !s.overworld().getBlockState(at).is(Throughput.PART)));
		Throughput.LOG.info("FLAT a {} gave {} {}", kind, has(item) - before, item);
	}

	/** Whatever there is to see, for pictures. */
	private void sights() {
		if (FILE == null) {
			return;
		}

		look("above", 0, 0, 60, 150);
		int[] water = host(s -> water(s.overworld()));

		if (water != null) {
			double far = Math.hypot(water[0], water[1]);
			double back = (far - 16) / far;
			look("shore", water[0], water[1], water[0] * back, water[1] * back, 13);
			look("shore-above", water[0], water[1], water[0] * back, water[1] * back, 45);
		}

		int[] woods = host(s -> woods(SimHost.active()));
		look("woods", woods[0], woods[1], 24, 5);
		look("woods-above", woods[0], woods[1], 40, 45);

		// Nests and cliffs are some way off: once round the start, as far as that.
		List<String> kinds = new ArrayList<>(List.of("rock", "cliff", "spawner"));

		for (int i = 0; i < 12 && !kinds.isEmpty(); i++) {
			int cx = (int) Math.round(12 * Math.cos(i * Math.PI / 6));
			int cz = (int) Math.round(12 * Math.sin(i * Math.PI / 6));
			look("round-" + i, cx * 32 + 16, cz * 32 + 16, 40, 60);

			for (String kind : List.copyOf(kinds)) {
				double[] at = host(s -> find(SimHost.active(), kind, cx, cz));

				if (at != null) {
					Throughput.LOG.info("FLAT {} at {}, {}", kind, at[0], at[1]);
					boolean nest = kind.equals("spawner");
					look(kind, at[0], at[1], nest ? 30 : 12, nest ? 10 : 6);
					look(kind + "-north", at[0], at[1], nest ? -30 : -12, nest ? 10 : 6);
					look(kind + "-above", at[0], at[1], 40, 50);
					kinds.remove(kind);
				}
			}
		}

		check(kinds.isEmpty(), "nowhere round the start is there any " + kinds);
		Throughput.LOG.info("FLAT entities {}, tick {} us", host(s -> SimHost.active().stats().entities()), host(s -> SimHost.active().stats().avgTickNanos() / 1000));
	}

	/** The nearest tile of water that Minecraft shows, or null. */
	private static int[] water(ServerLevel level) {
		int[] best = null;

		for (int z = -100; z <= 100; z += 2) {
			for (int x = -100; x <= 100; x += 2) {
				BlockPos top = new BlockPos(Scale.block(x), Surfaces.PART_Y - 1, Scale.block(z));

				if (level.isLoaded(top) && !(level.getFluidState(top).isEmpty() && level.getFluidState(top.below()).isEmpty())
						&& (best == null || x * x + z * z < best[0] * best[0] + best[1] * best[1])) {
					best = new int[] {x, z};
				}
			}
		}

		return best;
	}

	/** The middle of the chunk with the most trees near the start. */
	private static int[] woods(SimHost h) {
		int most = -1;
		int[] best = null;

		for (int cz = -4; cz <= 4; cz++) {
			for (int cx = -4; cx <= 4; cx++) {
				int n = 0;

				for (ChunkData.Entity e : h.read(FactoryLand.SURFACE, cx, cz).data().entities) {
					n += h.protos().entity(e.proto()).name().contains("tree") ? 1 : 0;
				}

				if (n > most) {
					most = n;
					best = new int[] {cx * 32 + 16, cz * 32 + 16};
				}
			}
		}

		return best;
	}

	/** In the chunks around one, nearest first; what is not open yet has nothing standing on it. */
	private static double[] find(SimHost h, String kind, int x, int z) {
		for (int r = 0; r < 14; r++) {
			for (int cz = -r; cz <= r; cz++) {
				for (int cx = -r; cx <= r; cx++) {
					if (Math.max(Math.abs(cx), Math.abs(cz)) != r) {
						continue;
					}

					for (ChunkData.Entity e : h.read(FactoryLand.SURFACE, x + cx, z + cz).data().entities) {
						if (h.protos().entity(e.proto()).name().contains(kind)) {
							return new double[] {e.x() / (double) Layout.FX, e.z() / (double) Layout.FX};
						}
					}
				}
			}
		}

		return null;
	}
}
