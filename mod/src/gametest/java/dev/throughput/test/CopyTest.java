package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.saves.CopyJob;
import dev.throughput.client.saves.Copying;
import dev.throughput.client.saves.Saves;
import dev.throughput.client.screen.SavesScreen;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Surfaces;
import dev.throughput.world.WorldKind;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.BooleanSupplier;
import java.util.function.Function;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.impl.client.gametest.context.TestSingleplayerContextImpl;
import net.fabricmc.fabric.impl.client.gametest.world.TestWorldSaveImpl;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.gui.screens.ConfirmScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.client.gui.screens.worldselection.SelectWorldScreen;
import net.minecraft.server.MinecraftServer;

/**
 * {@code -Pcopy=<folder>}: copies the save played last in a folder of copies, with the Factorio of this computer, by the buttons
 * a player has, opens the world that comes of it and stands in the factory. Its pictures show that save and stay here.
 */
public final class CopyTest implements FabricClientGameTest {
	private static final String FOLDER = System.getProperty("throughput.test.copy");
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

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("copy-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private void until(String what, int seconds, BooleanSupplier done) {
		long end = System.nanoTime() + seconds * 1_000_000_000L;

		while (!done.getAsBoolean()) {
			check(System.nanoTime() < end, "not in " + seconds + " s: " + what);
			this.context.waitTicks(1);

			try {
				Thread.sleep(50);
			} catch (InterruptedException e) {
				throw new AssertionError(e);
			}
		}
	}

	private static Map<String, String> all(Path folder) throws IOException {
		Map<String, String> out = new TreeMap<>();

		try (Stream<Path> files = Files.walk(folder)) {
			for (Path p : (Iterable<Path>) files::iterator) {
				out.put(p.toString(), Files.size(p) + " " + Files.getLastModifiedTime(p));
			}
		}

		return out;
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (FOLDER == null || !Which.runs(this, false)) {
			return;
		}

		this.context = context;

		try {
			run();
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	private void run() throws IOException {
		Path folder = Path.of(FOLDER);
		Path ours = FabricLoader.getInstance().getGameDir().resolve("throughput");
		Files.createDirectories(ours);
		Files.writeString(ours.resolve("factorio.json"), "{\"saves\": \"" + folder.toString().replace("\\", "\\\\") + "\"}");
		Map<String, String> before = all(folder);
		this.context.getInput().resizeWindow(1600, 900);
		this.context.runOnClient(mc -> mc.options.renderDistance().set(12));
		this.context.setScreen(() -> new SavesScreen(new TitleScreen()));
		until("the saves are listed", 30, () -> this.context.computeOnClient(mc -> !Saves.theirs().isEmpty()));
		this.context.waitTicks(5);
		String save = this.context.computeOnClient(mc -> Saves.theirs().getFirst().name());
		this.context.runOnClient(mc -> ((SavesScreen) mc.gui.screen()).choose(save));
		this.context.waitTicks(3);
		shot("chosen");
		Which.press(this.context, "throughput.saves.copy");
		this.context.waitForScreen(ConfirmScreen.class);
		this.context.waitTicks(25);
		shot("asked");
		this.context.clickScreenButton("throughput.saves.ask.yes");
		this.context.waitForScreen(CreateWorldScreen.class);
		this.context.waitTicks(3);
		shot("settings");
		check(this.context.computeOnClient(mc -> ((CreateWorldScreen) mc.gui.screen()).getUiState().getName()).equals(save), "the world is called as the save");
		long start = System.nanoTime();
		this.context.clickScreenButton("selectWorld.create");
		this.context.waitForScreen(SavesScreen.class);
		CopyJob job = this.context.computeOnClient(mc -> Saves.job());
		CopyJob.Step[] step = {null};
		int[] told = {-10};
		until("the save is copied", 3000, () -> {
			int now = (int) (100 * job.done());

			if (job.step() != step[0] || now >= told[0] + 10) {
				step[0] = job.step();
				told[0] = now;
				Throughput.LOG.info("COPY {} s: {} {} %", (System.nanoTime() - start) / 1_000_000_000, step[0], now);

				if (now > 20 && now < 60) {
					shot("half");
				}
			}

			return job.end() != null;
		});
		check(job.end() == CopyJob.End.DONE, "copied, and not: " + job.why());
		Throughput.LOG.info("COPY done in {} s", (System.nanoTime() - start) / 1_000_000_000);
		check(before.equals(all(folder)), "the folder of saves is as it was");
		check(!Files.exists(ours.resolve("copying")), "nothing is left of the work");
		until("the copy is listed", 30, () -> this.context.computeOnClient(mc -> !Saves.ours().isEmpty() && Saves.job() == null));
		this.context.waitTicks(10);
		shot("copied");
		Path world = this.context.computeOnClient(mc -> mc.getLevelSource().getBaseDir()).resolve(((Copying) job).made());

		for (int i = 0; i < 2; i++) {
			long open = System.nanoTime();

			if (i == 0) {
				this.context.clickScreenButton("throughput.saves.play");
			} else {
				this.context.setScreen(() -> new SelectWorldScreen(new TitleScreen()));
				this.context.waitTicks(40);
				shot("list");
				this.context.runOnClient(mc -> mc.createWorldOpenFlows().openWorld(world.getFileName().toString(), () -> {
					throw new AssertionError("nothing is asked before it opens");
				}));
			}

			this.context.waitFor(mc -> mc.level != null && mc.player != null && mc.gui.screen() == null, 24000);
			Throughput.LOG.info("COPY opened in {} s", (System.nanoTime() - open) / 100_000_000 / 10f);
			MinecraftServer server = this.context.computeOnClient(mc -> mc.getSingleplayerServer());

			try (TestSingleplayerContext g = new TestSingleplayerContextImpl(this.context, new TestWorldSaveImpl(this.context, world), server)) {
				this.game = g;
				check(WorldKind.now().kind() == WorldKind.Kind.SAVE && save.equals(WorldKind.now().save()), "it is a copy: " + WorldKind.now());
				check(host(s -> SimHost.active() != null && SimHost.active().stats().entities() > 0), "the factory is in it");
				check(this.context.computeOnClient(mc -> mc.level.dimension()).equals(Surfaces.dimension(0)), "one stands in the factory");
				this.context.waitTicks(200);
				Throughput.LOG.info("COPY {} at {}", host(s -> SimHost.active().stats().entities()), this.context.computeOnClient(mc -> mc.player.blockPosition()));
				shot(i == 0 ? "stands" : "again");
				check(this.context.computeOnClient(mc -> mc.player.onGround() || mc.player.getAbilities().flying), "on the ground");
			}
		}

		check(before.equals(all(folder)), "the folder of saves is still as it was");
		Throughput.LOG.info("COPY all well");
	}
}
