package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.saves.CopyJob;
import dev.throughput.client.saves.Copying;
import dev.throughput.client.saves.FolderDialog;
import dev.throughput.client.saves.Saves;
import dev.throughput.client.screen.SavesScreen;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.function.BooleanSupplier;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.gui.components.toasts.SystemToast;
import net.minecraft.client.gui.screens.ConfirmScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.client.gui.screens.worldselection.SelectWorldScreen;
import net.minecraft.client.gui.screens.worldselection.WorldSelectionList;
import org.lwjgl.sdl.SDLHints;

/**
 * {@code -Pstop=<folder>} with a save called Small and a large one, first-factory: cancels the large one while Factorio reads it, meets the
 * copy of another Minecraft and what is left of one that was closed by force, copies the small one while doing something else, has it copied
 * anew, and ends with the large one going, so that Minecraft is quit in the middle of it. Whoever starts this looks afterwards whether
 * Factorio is gone.
 */
public final class StopTest implements FabricClientGameTest {
	private static final String FOLDER = System.getProperty("throughput.test.stop");
	private ClientGameTestContext context;
	private Path worlds;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("stop-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private void until(String what, int seconds, BooleanSupplier done) {
		long end = System.nanoTime() + seconds * 1_000_000_000L;

		while (!done.getAsBoolean()) {
			check(System.nanoTime() < end, "not in " + seconds + " s: " + what);
			this.context.waitTicks(1);

			try {
				Thread.sleep(20);
			} catch (InterruptedException e) {
				throw new AssertionError(e);
			}
		}
	}

	/** Every Factorio that this game has started and that still runs. */
	private static List<ProcessHandle> factorios() {
		return ProcessHandle.current().descendants().filter(p -> p.isAlive() && p.info().command().orElse("").toLowerCase().contains("factorio")).toList();
	}

	private List<String> made() {
		try (Stream<Path> all = Files.list(this.worlds)) {
			return all.filter(Files::isDirectory).map(p -> p.getFileName().toString()).sorted().toList();
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	/** As a copy writes down what it has started. */
	private static String line(Process p) {
		return p.pid() + " " + p.info().startInstant().orElseThrow().toEpochMilli() + "\n";
	}

	private void begin(String save) {
		this.context.setScreen(() -> new SavesScreen(new TitleScreen()));
		until("the saves are listed", 30, () -> this.context.computeOnClient(mc -> Saves.theirs().size() == 2));
		this.context.waitTicks(5);
		this.context.runOnClient(mc -> ((SavesScreen) mc.gui.screen()).choose(save));
		this.context.waitTicks(3);
		shot("chosen-" + save);
		Which.press(this.context, "throughput.saves.copy");

		if (this.context.computeOnClient(mc -> mc.gui.screen() instanceof ConfirmScreen)) {
			this.context.waitTicks(25);
			this.context.clickScreenButton("throughput.saves.ask.yes");
		}

		this.context.waitForScreen(CreateWorldScreen.class);
		this.context.clickScreenButton("selectWorld.create");
		this.context.waitForScreen(SavesScreen.class);
	}

	/** Until Factorio is at work on the save itself. */
	private CopyJob reading() {
		CopyJob job = this.context.computeOnClient(mc -> Saves.job());
		until("Factorio reads the save", 600, () -> {
			check(job.end() == null, "it goes on, and not: " + job.end() + " " + job.why());
			return job.step() == CopyJob.Step.READ && job.done() > 0.08;
		});
		check(!factorios().isEmpty(), "Factorio runs");
		return job;
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (FOLDER == null || !Which.runs(this, false)) {
			return;
		}

		this.context = context;
		this.worlds = context.computeOnClient(mc -> mc.getLevelSource().getBaseDir());

		try {
			run();
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	private void run() throws IOException {
		Path ours = FabricLoader.getInstance().getGameDir().resolve("throughput");
		Path work = ours.resolve("copying");
		Files.createDirectories(ours);
		Files.writeString(ours.resolve("factorio.json"), "{\"saves\": \"" + FOLDER.replace("\\", "\\\\") + "\"}");
		this.context.getInput().resizeWindow(1600, 900);

		// The computer's own window: SDL is told of a kind it does not know, so that none appears, and still answers.
		this.context.setScreen(() -> new SavesScreen(new TitleScreen()));
		this.context.runOnClient(mc -> SDLHints.SDL_SetHint("SDL_FILE_DIALOG_DRIVER", "none"));
		this.context.clickScreenButton("throughput.saves.folder");
		until("the window for a folder has answered", 10, () -> !this.context.computeOnClient(mc -> FolderDialog.isOpen()));
		this.context.runOnClient(mc -> SDLHints.SDL_ResetHint("SDL_FILE_DIALOG_DRIVER"));
		Throughput.LOG.info("STOP the window for a folder was asked for and answered");

		List<String> before = made();
		begin("first-factory");
		CopyJob job = reading();
		List<ProcessHandle> running = factorios();
		shot("before");
		long start = System.nanoTime();
		this.context.clickScreenButton("gui.cancel");
		until("it has ended", 30, () -> job.end() != null);
		Throughput.LOG.info("STOP cancelled in {} ms, {} of Factorio ran", (System.nanoTime() - start) / 1_000_000, running.size());
		check(job.end() == CopyJob.End.STOPPED, "stopped, and not " + job.end());
		until("Factorio is gone", 10, () -> running.stream().noneMatch(ProcessHandle::isAlive) && factorios().isEmpty());
		check(!Files.exists(work), "nothing is left of the work");
		check(before.equals(made()), "no world came of it: " + made());
		this.context.waitTicks(10);
		check(this.context.computeOnClient(mc -> Saves.job() == null && Saves.ours().isEmpty()), "the screen is as before");
		shot("cancelled");

		// While another Minecraft copies a save in the same game folder, its copy is left alone, and one is told why.
		Path started = work.resolve("export").resolve("started");
		Process other = new ProcessBuilder("sleep", "600").start();
		Process left = new ProcessBuilder("sleep", "600").start();
		Files.createDirectories(started.getParent());
		Files.writeString(started, line(other) + line(left));
		begin("Small");
		CopyJob refused = this.context.computeOnClient(mc -> Saves.job());
		until("it is refused", 30, () -> refused.end() != null);
		check(refused.end() == CopyJob.End.FAILED && refused.why() != null && refused.why().startsWith("Another Minecraft"), "refused, and not: " + refused.why());
		check(left.isAlive() && Files.exists(started), "the other copy is as it was");
		this.context.waitTicks(10);
		shot("refused");
		this.context.runOnClient(mc -> Saves.job(null));
		// That Minecraft is closed by force, and what it has started goes on. The next copy ends it.
		other.destroyForcibly();
		until("the other Minecraft is gone", 10, () -> !other.isAlive());

		// After that another can be copied, while one does something else.
		begin("Small");
		check(!left.isAlive(), "what was left running is ended");
		Copying small = (Copying) this.context.computeOnClient(mc -> Saves.job());
		this.context.setScreen(TitleScreen::new);
		until("the small save is copied", 900, () -> small.end() != null);
		check(small.end() == CopyJob.End.DONE, "copied, and not: " + small.why());
		until("one is told", 5, () -> this.context.computeOnClient(mc -> mc.gui.toastManager().getToast(SystemToast.class, Saves.TOLD) != null));
		this.context.waitTicks(15);
		shot("ready");
		check(made().size() == before.size() + 1, "one world more: " + made());

		// Made anew, it is the save that is copied anew.
		this.context.setScreen(() -> new SelectWorldScreen(new TitleScreen()));
		this.context.waitTicks(40);
		this.context.runOnClient(mc -> {
			WorldSelectionList list = (WorldSelectionList) mc.gui.screen().children().stream().filter(c -> c instanceof WorldSelectionList).findFirst().orElseThrow();
			((WorldSelectionList.WorldListEntry) list.children().stream().filter(e -> e instanceof WorldSelectionList.WorldListEntry w && w.getLevelName().equals("Small"))
					.findFirst().orElseThrow()).recreateWorld();
		});
		this.context.waitForScreen(SavesScreen.class);
		until("the save is chosen", 10, () -> this.context.computeOnClient(mc -> "Small".equals(((SavesScreen) mc.gui.screen()).chosenName())));
		this.context.waitTicks(5);
		shot("anew");

		begin("first-factory");
		reading();
		factorios().forEach(p -> Throughput.LOG.info("STOP runs as Minecraft is quit: {}", p.pid()));
		this.context.setScreen(TitleScreen::new);
		Throughput.LOG.info("STOP all well, and now Minecraft is quit");
	}
}
