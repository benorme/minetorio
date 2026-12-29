package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.saves.CopyJob;
import dev.throughput.client.saves.Saves;
import dev.throughput.client.screen.KindScreen;
import dev.throughput.client.screen.RulesScreen;
import dev.throughput.client.screen.SavesScreen;
import dev.throughput.world.WorldKind;
import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.io.OutputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.FileTime;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.Comparator;
import java.util.List;
import java.util.Random;
import java.util.stream.Stream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;
import javax.imageio.ImageIO;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.gui.screens.worldselection.SelectWorldScreen;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;

/** {@code -Ponly=WorldsPictures}: the screens for opening and starting worlds, with made-up saves, in three sizes of window. */
public final class WorldsPictures implements FabricClientGameTest {
	private ClientGameTestContext context;

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, false)) {
			return;
		}

		this.context = context;

		try {
			run();
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	private static long at(int day, int hour, int minute) {
		return LocalDateTime.of(2026, 12, day, hour, minute).atZone(ZoneId.systemDefault()).toInstant().toEpochMilli();
	}

	private void run() throws IOException {
		Path game = FabricLoader.getInstance().getGameDir();
		Path worlds = game.resolve("saves");
		Path made = game.resolve("made-up-factorio").resolve("saves");
		empty(worlds);
		empty(made);
		Files.createDirectories(made);
		save(made, "Rail world", at(28, 14, 20), 41, 1);
		save(made, "_autosave1", at(28, 14, 5), 41, 1);
		save(made, "Mainland", at(27, 21, 10), 52, 2);
		save(made, "First steps", at(12, 19, 42), 3, 3);
		save(made, "Ribbon with friends", at(3, 23, 1), 18, 4);
		save(made, "Test of balancers", at(1, 9, 30), 1, 5);
		Files.createDirectories(game.resolve("throughput"));
		Files.writeString(game.resolve("throughput").resolve("factorio.json"), "{\"saves\": \"" + made.toString().replace("\\", "\\\\") + "\"}");

		try (TestSingleplayerContext g = this.context.worldBuilder().create()) {
			this.context.waitTicks(20);
		}

		Path first;

		try (Stream<Path> all = Files.list(worlds)) {
			first = all.filter(Files::isDirectory).findFirst().orElseThrow();
		}

		world(first, worlds.resolve("Mainland"), "Mainland", at(28, 11, 2), new WorldKind(WorldKind.Kind.SAVE, "Mainland", at(27, 21, 10), at(28, 9, 15), 0));
		world(first, worlds.resolve("Rail world"), "Rail world", at(27, 16, 40), new WorldKind(WorldKind.Kind.SAVE, "Rail world", at(26, 20, 0), at(27, 10, 0), 0));
		world(first, worlds.resolve("Out on the plain"), "Out on the plain", at(28, 13, 30), WorldKind.of(WorldKind.Kind.FLAT));
		world(first, worlds.resolve("Iron in the hills"), "Iron in the hills", at(26, 18, 11), WorldKind.of(WorldKind.Kind.FIELDS));
		world(first, worlds.resolve("Survival"), "Survival", at(20, 20, 20), WorldKind.PLAIN);
		empty(first);

		for (int[] size : new int[][] {{1600, 900, 0}, {854, 480, 0}, {3024, 1898, 5}}) {
			this.context.getInput().resizeWindow(size[0], size[1]);
			this.context.runOnClient(mc -> mc.options.guiScale().set(size[2]));
			this.context.waitTicks(10);
			String of = size[2] > 0 ? "-large" : size[0] > 1000 ? "" : "-small";
			this.context.setScreen(() -> new KindScreen(() -> {
			}));
			shot("worlds-a-kinds" + of);
			this.context.clickScreenButton("throughput.kind.plain");
			this.context.waitTicks(20);
			shot("worlds-a-create" + of);
			this.context.setScreen(() -> new RulesScreen(new TitleScreen(), () -> {
			}));
			shot("worlds-a-rules" + of);
			this.context.setScreen(() -> new SavesScreen(new TitleScreen()));
			this.context.waitTicks(40);
			shot("worlds-b-saves" + of);
			this.context.runOnClient(mc -> Saves.job(new Made("Ribbon with friends")));
			this.context.waitTicks(5);
			shot("worlds-b-copying" + of);
			this.context.runOnClient(mc -> Saves.job(new Made("Ribbon with friends", "There is too little room on the disk. About 2 GB must be free while copying.")));
			this.context.waitTicks(5);
			shot("worlds-b-failed" + of);
			this.context.runOnClient(mc -> Saves.job(null));
			this.context.setScreen(() -> new SelectWorldScreen(new TitleScreen()));
			this.context.waitTicks(40);
			shot("worlds-c-list" + of);
		}

		this.context.runOnClient(mc -> mc.options.guiScale().set(0));
		this.context.setScreen(TitleScreen::new);
		Throughput.LOG.info("WORLDS pictures taken");
	}

	/** One that stands still. */
	private static final class Made extends CopyJob {
		private Made(String save) {
			super(save);
			this.step = Step.READ;
			this.part = 0.55f;
		}

		private Made(String save, String why) {
			super(save);
			this.why = why;
			this.end = End.FAILED;
		}
	}

	private void shot(String name) {
		this.context.waitTicks(5);
		this.context.takeScreenshot(TestScreenshotOptions.of(name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private static void empty(Path folder) throws IOException {
		if (Files.isDirectory(folder)) {
			try (Stream<Path> all = Files.walk(folder)) {
				for (Path p : all.sorted(Comparator.reverseOrder()).toList()) {
					Files.delete(p);
				}
			}
		}
	}

	private static void world(Path from, Path to, String name, long played, WorldKind kind) throws IOException {
		try (Stream<Path> all = Files.walk(from)) {
			for (Path p : all.toList()) {
				if (!p.getFileName().toString().equals("session.lock")) {
					Files.copy(p, to.resolve(from.relativize(p).toString()), StandardCopyOption.REPLACE_EXISTING);
				}
			}
		}

		Path level = to.resolve("level.dat");
		CompoundTag root = NbtIo.readCompressed(level, NbtAccounter.unlimitedHeap());
		root.getCompoundOrEmpty("Data").putString("LevelName", name);
		root.getCompoundOrEmpty("Data").putLong("LastPlayed", played);
		NbtIo.writeCompressed(root, level);
		Files.setLastModifiedTime(level, FileTime.fromMillis(played));
		kind.write(to);
	}

	/** A file such as Factorio's, with a made-up picture from above and noise in place of a factory. */
	private static void save(Path folder, String name, long played, int megabytes, int seed) throws IOException {
		Random r = new Random(seed);
		BufferedImage im = new BufferedImage(256, 256, BufferedImage.TYPE_INT_RGB);
		Graphics2D g = im.createGraphics();
		g.setColor(new Color(96 + r.nextInt(20), 82, 58));
		g.fillRect(0, 0, 256, 256);
		g.setColor(new Color(44, 84, 104));
		g.fillOval(r.nextInt(160), r.nextInt(160), 90, 70);

		for (int i = 0; i < 26; i++) {
			g.setColor(List.of(new Color(120, 124, 128), new Color(70, 92, 60), new Color(150, 120, 60), new Color(140, 60, 48)).get(r.nextInt(4)));
			boolean along = r.nextBoolean();
			g.fillRect(r.nextInt(220), r.nextInt(220), along ? 60 : 8 + r.nextInt(14), along ? 5 : 8 + r.nextInt(14));
		}

		g.dispose();
		Path file = folder.resolve(name + ".zip");

		try (OutputStream raw = Files.newOutputStream(file); ZipOutputStream zip = new ZipOutputStream(raw)) {
			zip.setLevel(0);
			zip.putNextEntry(new ZipEntry(name + "/preview.png"));
			ImageIO.write(im, "png", zip);
			zip.closeEntry();
			zip.putNextEntry(new ZipEntry(name + "/level.dat0"));
			zip.write(new byte[megabytes << 20]);
			zip.closeEntry();
		}

		Files.setLastModifiedTime(file, FileTime.fromMillis(played));
	}
}
