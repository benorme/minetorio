package dev.throughput.test;

import com.mojang.serialization.Lifecycle;
import dev.throughput.Throughput;
import dev.throughput.client.screen.KindScreen;
import dev.throughput.client.screen.RulesScreen;
import dev.throughput.world.FactoryLand;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.Sites;
import dev.throughput.world.WorldKind;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import java.util.function.Function;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.fabricmc.fabric.impl.client.gametest.context.TestSingleplayerContextImpl;
import net.fabricmc.fabric.impl.client.gametest.world.TestWorldSaveImpl;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.client.gui.screens.worldselection.SelectWorldScreen;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.client.gui.screens.worldselection.WorldSelectionList;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.storage.LevelResource;

/** {@code -Ponly=WorldsTest}: new worlds of three kinds as a player makes them, by the buttons, and what is there when they are opened again. */
public final class WorldsTest implements FabricClientGameTest {
	/** In this land there is ore within sight of where one begins. */
	private static final String SEED = "3";
	private static final int NEAR = 160;
	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private <T> T host(Function<MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, false)) {
			return;
		}

		this.context = context;
		context.runOnClient(mc -> mc.options.renderDistance().set(12));

		for (WorldKind.Kind kind : List.of(WorldKind.Kind.FIELDS, WorldKind.Kind.PLAIN, WorldKind.Kind.FLAT)) {
			String name = "Test of " + kind.name().toLowerCase(Locale.ROOT);
			TestWorldSave save;

			try (TestSingleplayerContext g = made(kind, name)) {
				save = g.getWorldSave();
				is(kind);
			}

			check(WorldKind.read(save.getSaveDirectory()).kind() == kind, "the list is told what kind it is: " + name);
			check(kind != WorldKind.Kind.PLAIN || !Files.exists(save.getSaveDirectory().resolve(Throughput.MOD_ID)), "nothing of ours is in a world that is only Minecraft's");

			try (TestSingleplayerContext g = save.open()) {
				this.game = g;
				is(kind);
			}
		}

		// Made without a word of its kind, as by a version of Minecraft without us.
		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			is(WorldKind.Kind.PLAIN);
		}

		context.setScreen(() -> new SelectWorldScreen(new TitleScreen()));
		context.waitTicks(40);
		context.takeScreenshot(TestScreenshotOptions.of("worlds-list-made").disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
		// Made anew it is of the same kind.
		context.runOnClient(mc -> {
			WorldSelectionList list = (WorldSelectionList) mc.gui.screen().children().stream().filter(c -> c instanceof WorldSelectionList).findFirst().orElseThrow();
			((WorldSelectionList.WorldListEntry) list.children().stream().filter(e -> e instanceof WorldSelectionList.WorldListEntry w && w.getLevelName().equals("Test of fields"))
					.findFirst().orElseThrow()).recreateWorld();
		});
		context.waitForScreen(CreateWorldScreen.class);
		check(context.computeOnClient(mc -> ((CreateWorldScreen) mc.gui.screen()).getUiState().getWorldType().preset().is(WorldKind.FIELDS)), "a world with ore fields is made anew with ore fields");
		context.setScreen(TitleScreen::new);
		Throughput.LOG.info("WORLDS all well");
	}

	/** By the same buttons as anybody. */
	private TestSingleplayerContext made(WorldKind.Kind kind, String name) {
		boolean none = this.context.computeOnClient(mc -> {
			try (var all = Files.list(mc.getLevelSource().getBaseDir())) {
				return all.noneMatch(Files::isDirectory);
			} catch (java.io.IOException e) {
				return true;
			}
		});
		this.context.setScreen(() -> new SelectWorldScreen(new TitleScreen()));
		this.context.waitTicks(20);

		// Where there is no world yet Minecraft goes on by itself.
		if (!none) {
			this.context.clickScreenButton("selectWorld.create");
		}

		this.context.waitForScreen(KindScreen.class);
		this.context.clickScreenButton("throughput.kind." + kind.name().toLowerCase(Locale.ROOT));

		// There is no Factorio where this test runs, or it is left in peace.
		if (kind != WorldKind.Kind.PLAIN && RulesScreen.needed()) {
			this.context.waitForScreen(RulesScreen.class);
			this.context.clickScreenButton("throughput.rules.without");
		}

		this.context.waitForScreen(CreateWorldScreen.class);
		this.context.runOnClient(mc -> {
			WorldCreationUiState w = ((CreateWorldScreen) mc.gui.screen()).getUiState();
			check(w.getSettings().selectedDimensions().bake(w.getSettings().datapackDimensions()).lifecycle() == Lifecycle.stable(), "Minecraft would warn of such a world");
			w.setName(name);
			w.setSeed(SEED);
		});
		this.context.clickScreenButton("selectWorld.create");
		this.context.waitFor(mc -> mc.level != null && mc.player != null && mc.gui.screen() == null, 2400);
		MinecraftServer server = this.context.computeOnClient(mc -> mc.getSingleplayerServer());
		Path folder = server.getWorldPath(LevelResource.ROOT).toAbsolutePath().normalize();
		this.game = new TestSingleplayerContextImpl(this.context, new TestWorldSaveImpl(this.context, folder), server);
		return this.game;
	}

	private void is(WorldKind.Kind kind) {
		this.context.waitTicks(20);
		check(WorldKind.now().kind() == kind, "the world is " + WorldKind.now() + ", not " + kind);
		check(host(FactoryLand::is) == (kind == WorldKind.Kind.FLAT), "the land is Factorio's in the flat kind only");

		if (kind == WorldKind.Kind.FLAT) {
			return;
		}

		check(host(s -> Sites.grows(s.overworld())) == (kind == WorldKind.Kind.FIELDS), "ore grows only where it was asked for");

		if (kind == WorldKind.Kind.FIELDS) {
			// The land round the beginning is made before anything else, so what is missing there would be missing for ever.
			int[] n = host(WorldsTest::ore);
			Throughput.LOG.info("WORLDS {} fields near the beginning, {} blocks of ore in them", n[0], n[1]);
			check(n[0] > 0, "the land of this test has a field near its beginning");
			check(n[1] > 100, "and its ore is there");
		}
	}

	/** How many fields are to be near the beginning, and how many blocks of ore lie where the land is made. */
	private static int[] ore(MinecraftServer s) {
		ServerLevel level = s.overworld();
		BlockPos at = s.getPlayerList().getPlayers().getFirst().blockPosition();
		int[] n = new int[2];

		for (Sites.Field f : Sites.fields(level, at.getX() - NEAR, at.getZ() - NEAR, at.getX() + NEAR, at.getZ() + NEAR)) {
			n[0]++;

			for (int z = f.z() - f.reach(); z <= f.z() + f.reach(); z++) {
				for (int x = f.x() - f.reach(); x <= f.x() + f.reach(); x++) {
					BlockPos p = new BlockPos(x, f.y(), z);
					n[1] += level.isLoaded(p) && level.getBlockState(p).getBlock() instanceof FieldBlock ? 1 : 0;
				}
			}
		}

		return n;
	}
}
