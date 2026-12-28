package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.Protos;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.BooleanSupplier;
import java.util.stream.IntStream;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.fabricmc.fabric.api.client.message.v1.ClientReceiveMessageEvents;
import net.minecraft.client.gui.components.toasts.SystemToast;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.storage.LevelResource;

/**
 * Saving while the game goes on: leaving in the middle of it, and a disk that takes no more. A
 * folder in the place of the file that is written stands for the full disk.
 */
public final class SavingTest implements FabricClientGameTest {
	private final List<String> chat = new CopyOnWriteArrayList<>();
	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private Path folder;
	private int y;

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
		ClientReceiveMessageEvents.GAME.register((text, overlay) -> this.chat.add(text.getString()));
		Path yard = Path.of("saving-yard.tps").toAbsolutePath();

		try (InputStream in = SavingTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
			TestWorldSave save;

			try (TestSingleplayerContext g = context.worldBuilder().create()) {
				begin(g);
				save = g.getWorldSave();
				this.y = g.getServer().computeOnServer(s -> s.overworld().getHeight(Heightmap.Types.MOTION_BLOCKING, 8, 8));
				g.getServer().runCommand("throughput start " + yard);
				g.getServer().runCommand("teleport @a 9 " + this.y + " 11");
				build(2);
				save(true);
				byte[] good = Files.readAllBytes(core());

				full(true);
				build(4);
				save(false);
				until("the player is told", () -> said("could not be saved"));
				check(Arrays.equals(good, Files.readAllBytes(core())), "the last good save is as it was");
				check(!Files.exists(this.folder.resolve("players.json.tmp")) && !Files.exists(this.folder.resolve("names.json.tmp")), "nothing half done is left");
				shot("save-failed");

				full(false);
				save(false);
				until("and that it is all right again", () -> said("saved again"));
				check(!Arrays.equals(good, Files.readAllBytes(core())), "a new save took the place of the old one");
				build(6);
				// Still being written when the player leaves.
				save(false);
			}

			whole();

			try (TestSingleplayerContext g = save.open()) {
				begin(g);
				check(at(2) && at(4) && at(6), "what stood when the player left stands");
				build(8);
				full(true);
			}

			this.context.waitTicks(5);
			check(this.context.computeOnClient(mc -> mc.gui.toastManager().getToast(SystemToast.class, ThroughputClient.UNSAVED) != null), "whoever has left is told too");
			shot("save-failed-leaving");
			full(false);

			try (TestSingleplayerContext g = save.open()) {
				begin(g);
				check(at(2) && at(4) && at(6) && !at(8), "the last good save is what opens");
			}

			whole();
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		Throughput.LOG.info("SAVING while the game goes on: all well");
	}

	private void begin(TestSingleplayerContext g) {
		this.game = g;
		this.folder = g.getServer().computeOnServer(s -> s.getWorldPath(LevelResource.ROOT).resolve("throughput"));
		this.context.waitTicks(10);
	}

	private Path core() {
		return this.folder.resolve("core.tps");
	}

	private void full(boolean full) throws IOException {
		Path inTheWay = this.folder.resolve("core.tps.tmp");

		if (full) {
			Files.createDirectories(inTheWay.resolve("x"));
		} else {
			Files.delete(inTheWay.resolve("x"));
			Files.delete(inTheWay);
		}
	}

	/** The four files of a save and nothing else. */
	private void whole() throws IOException {
		try (Stream<Path> all = Files.list(this.folder)) {
			List<String> names = all.map(f -> f.getFileName().toString()).sorted().toList();
			check(names.equals(List.of("core.tps", "names.json", "players.json", "rules.json")), "nothing half done is left: " + names);
		}
	}

	private void save(boolean flush) {
		this.game.getServer().runOnServer(s -> s.saveEverything(true, flush, false));
	}

	private boolean said(String what) {
		return this.chat.stream().anyMatch(t -> t.contains(what));
	}

	/** Builds a crate on a tile near the player and waits for it. */
	private void build(int tx) {
		this.game.getServer().runOnServer(s -> {
			ServerPlayer p = s.getPlayerList().getPlayers().getFirst();
			p.setGameMode(GameType.CREATIVE);
			Protos protos = SimHost.active().protos();
			int crate = IntStream.range(0, protos.entities.size()).filter(i -> protos.entity(i).name().equals("crate")).findFirst().orElseThrow();
			SimHost.active().place(p, new PlacePayload(this.y, crate, tx * 256 + 128, 2 * 256 + 128, (byte) 0, (byte) protos.qualityId(null)));
		});
		until("a crate at " + tx, () -> at(tx));
	}

	private boolean at(int tx) {
		return this.game.getServer().computeOnServer(s -> Surfaces.in(s.overworld()).stream().filter(h -> h.y() == this.y).findFirst()
				.map(h -> SimHost.active().at(h.surface(), tx, 2)).isPresent());
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("saving-" + name).withSize(1600, 900).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private void until(String what, BooleanSupplier done) {
		for (int i = 0; i < 100; i++) {
			if (done.getAsBoolean()) {
				return;
			}

			this.context.waitTicks(2);

			try {
				Thread.sleep(40);
			} catch (InterruptedException e) {
				throw new AssertionError(e);
			}
		}

		throw new AssertionError(what + " never happened");
	}
}
