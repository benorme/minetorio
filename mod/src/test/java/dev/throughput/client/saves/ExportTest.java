package dev.throughput.client.saves;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import dev.throughput.client.saves.FakeFactorio.Does;
import dev.throughput.nat.NativeWorld;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.CancellationException;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import java.util.zip.DeflaterOutputStream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Reading a save with a made-up Factorio, whose folders must be the same after as before; and with a real one if {@code TP_SAVE} names a copy of a save. */
class ExportTest {
	@TempDir
	Path temp;
	private Path game;
	private Path saves;
	private Path program;
	private Path work;

	@BeforeEach
	void factorio() throws IOException {
		this.game = this.temp.resolve("factorio");
		this.saves = Files.createDirectories(this.game.resolve("saves"));
		Files.createDirectories(this.game.resolve("bin/x64"));
		this.work = Files.createDirectories(this.temp.resolve("ours"));
		info("core", "0.0.0");
		info("base", "2.1.28");
		info("extra", "2.1.28", "base >= 2.1", "+ needed", "? wished", "! refused");
		info("needed", "2.1.28", "base");
		info("wished", "2.1.28", "base");
	}

	/** One file left out, and the real game stops at once: lib/robots.lua was missing in the fifth demo, and no save could be copied. */
	@Test
	void theGameGetsEveryFileOfTheExporter() throws Exception {
		Path at = Path.of(Export.class.getResource("/" + ModList.EXPORTER + "/info.json").toURI()).getParent();

		try (Stream<Path> all = Files.walk(at)) {
			assertEquals(all.filter(Files::isRegularFile).map(p -> at.relativize(p).toString().replace('\\', '/')).collect(Collectors.toCollection(TreeSet::new)),
					new TreeSet<>(Export.MOD));
		}
	}

	private void info(String name, String version, String... needs) throws IOException {
		Path p = Files.createDirectories(this.game.resolve("data").resolve(name)).resolve("info.json");
		Files.writeString(p, "{\"name\": \"" + name + "\", \"version\": \"" + version + "\", \"dependencies\": ["
				+ String.join(", ", Stream.of(needs).map(n -> "\"" + n + "\"").toList()) + "]}");
	}

	private void program(FakeFactorio.Does does) throws IOException {
		this.program = FakeFactorio.install(this.game.resolve("bin/x64"), does);
	}

	/** The beginning of a save as Factorio writes it, with nothing behind it. */
	private static byte[] head(int[] version, String... mods) {
		ByteArrayOutputStream b = new ByteArrayOutputStream();

		for (int v : version) {
			b.write(v);
			b.write(v >> 8);
		}

		b.writeBytes(new byte[20]);
		b.write(mods.length);

		for (String m : mods) {
			b.write(m.length());
			b.writeBytes(m.getBytes(StandardCharsets.US_ASCII));
			// Its version, with one number too large for a byte, and a checksum.
			b.writeBytes(new byte[] {2, 1, (byte) 0xFF, 44, 1, 9, 8, 7, 6});
		}

		b.writeBytes(new byte[40]);
		return b.toByteArray();
	}

	private FactorioSave save(String name, int[] version, String... mods) throws IOException {
		Path p = this.saves.resolve(name + ".zip");

		try (ZipOutputStream zip = new ZipOutputStream(Files.newOutputStream(p))) {
			zip.putNextEntry(new ZipEntry(name + "/level.dat0"));
			DeflaterOutputStream packed = new DeflaterOutputStream(zip);
			packed.write(head(version, mods));
			packed.finish();
			zip.closeEntry();
		}

		Files.setLastModifiedTime(p, FileTime.fromMillis(1_700_000_000_000L));
		return FactorioSave.in(this.saves).stream().filter(s -> s.name().equals(name)).findFirst().orElseThrow();
	}

	/** Names, sizes and times of everything there is. */
	private static Map<String, String> all(Path folder) throws IOException {
		Map<String, String> out = new TreeMap<>();

		try (Stream<Path> files = Files.walk(folder)) {
			for (Path p : (Iterable<Path>) files::iterator) {
				// Windows has rights of another kind.
				out.put(folder.relativize(p).toString(), Files.size(p) + " " + Files.getLastModifiedTime(p) + (FakeFactorio.windows() ? "" : " " + Files.getPosixFilePermissions(p)));
			}
		}

		return out;
	}

	private Export export() {
		return new Export(this.program, this.work, (step, part) -> {
		});
	}

	@Test
	void theModsOfASaveAreFound() throws IOException {
		ModList m = ModList.of(save("a", new int[] {2, 1, 300}, "base", "extra", "some mod_1-x").file());
		assertEquals(List.of("base", "extra", "some mod_1-x"), m.used());
		assertEquals(300, m.version()[2]);
		assertNull(ModList.read(new byte[100]).used());
	}

	@Test
	void whatASaveNeedsIsSwitchedOnAndNothingElse() throws IOException {
		String list = ModList.of(save("a", new int[] {2, 1, 0}, "base", "extra").file()).list(ModList.builtIn(this.game.resolve("data")));
		assertEquals("{\"mods\":[{\"name\":\"base\",\"enabled\":true},{\"name\":\"extra\",\"enabled\":true},{\"name\":\"needed\",\"enabled\":true},"
				+ "{\"name\":\"wished\",\"enabled\":false},{\"name\":\"throughput-exporter\",\"enabled\":true}]}", list);
	}

	@Test
	void aSaveThatCannotBeReadIsRefusedInPlainWords() throws IOException {
		program(Does.NOTHING);
		FactorioSave newer = save("newer", new int[] {2, 2, 0}, "base");
		assertTrue(assertThrows(Trouble.class, () -> export().run(newer)).getMessage().startsWith("This save is from Factorio 2.2.0, and the Factorio on this computer is 2.1.28."));
	}

	@Test
	void unknownModsAreNamed() throws IOException {
		program(Does.NOTHING);
		FactorioSave modded = save("modded", new int[] {2, 1, 0}, "base", "other-mod");
		assertTrue(assertThrows(Trouble.class, () -> export().run(modded)).getMessage().contains("other-mod"));
	}

	private String refused(FactorioSave save) {
		return assertThrows(Trouble.class, () -> export().run(save)).getMessage();
	}

	/** Such a Factorio would leave our mod out and end without a word. */
	@Test
	void aFactorioThatDoesNotTakeOurModIsNotStarted() throws IOException {
		program(Does.LEAVE_A_FILE);
		FactorioSave s = save("a", new int[] {1, 1, 110}, "base");
		info("base", "2.0.76");
		assertEquals("The Factorio on this computer is 2.0.76, and this Minetorio can read 2.1 only. Update Factorio, then try again.", refused(s));
		info("base", "2.2.0");
		assertTrue(refused(s).endsWith("A newer Minetorio is needed."));
		// The same for the machines alone, without a save.
		assertTrue(refused(null).endsWith("A newer Minetorio is needed."));

		for (String trace : new String[] {"started", "was-started", "lists/was-started"}) {
			assertFalse(Files.exists(this.work.resolve(trace)), trace);
		}
	}

	/** By what the real one says of such saves. */
	@Test
	void whatFactorioSaysOfASaveIsPutPlainly() throws IOException {
		FactorioSave s = save("a", new int[] {0, 16, 51}, "base");
		program(Does.TOO_OLD);
		assertEquals(ModList.TOO_OLD, refused(s));
		this.work = Files.createDirectories(this.temp.resolve("next"));
		program(Does.DAMAGED);
		assertTrue(refused(s).startsWith("Factorio could not open this save."));
	}

	@Test
	void aPartOfTheGameThatIsNotThereIsNoUnknownMod() throws IOException {
		program(Does.NOTHING);
		String said = refused(save("space", new int[] {2, 1, 0}, "base", "elevated-rails", "quality", "space-age"));
		assertEquals("This save was played with Space Age, which the Factorio on this computer does not have.", said);
		assertTrue(refused(save("both", new int[] {2, 1, 0}, "base", "space-age", "other-mod")).contains("does not know yet: other-mod."));
	}

	@Test
	void aVeryOldSaveIsKnownForOne() throws IOException {
		program(Does.NOTHING);

		for (String inside : new String[] {"level.dat", "notes.txt"}) {
			Path p = this.saves.resolve("old.zip");

			try (ZipOutputStream zip = new ZipOutputStream(Files.newOutputStream(p))) {
				zip.putNextEntry(new ZipEntry("old/" + inside));
				zip.closeEntry();
			}

			String said = assertThrows(Trouble.class, () -> ModList.of(p)).getMessage();
			assertEquals(inside.equals("level.dat") ? ModList.TOO_OLD : "This file is not a Factorio save.", said);
		}
	}

	/** Its world is not cut into parts, but it is not old for that. */
	@Test
	void aSaveInOnePieceIsReadLikeAnyOther() throws IOException {
		Path p = this.saves.resolve("whole.zip");

		for (int[] version : new int[][] {{1, 1, 0}, {2, 0, 22}, {0, 16, 51}}) {
			try (ZipOutputStream zip = new ZipOutputStream(Files.newOutputStream(p))) {
				zip.putNextEntry(new ZipEntry("whole/level.dat"));
				zip.write(head(version, "base", "extra"));
				zip.closeEntry();
			}

			if (version[0] == 0) {
				assertEquals(ModList.TOO_OLD, assertThrows(Trouble.class, () -> ModList.of(p)).getMessage());
			} else {
				ModList m = ModList.of(p);
				assertEquals(List.of("base", "extra"), m.used());
				assertEquals(version[2], m.version()[2]);
			}
		}
	}

	@Test
	void factorioIsStartedOnOurFoldersOnlyAndItsOwnStayAsTheyAre() throws IOException {
		// Says what it was started with and writes where it is told to, as the real one does.
		program(Does.WRITE_ARGUMENTS);
		FactorioSave s = save("a", new int[] {2, 1, 0}, "base");
		Map<String, String> before = all(this.game);
		IOException e = assertThrows(IOException.class, () -> export().run(s));
		assertFalse(e instanceof Trouble, "not something we have words for");
		assertEquals(before, all(this.game));
		List<String> args = new ArrayList<>(Files.readAllLines(this.work.resolve("args")));
		Path lists = this.work.resolve("lists/args");
		args.addAll(Files.exists(lists) ? Files.readAllLines(lists) : List.of());
		assertFalse(args.isEmpty());

		for (String a : args) {
			assertTrue(a.contains("--disable-audio") && a.contains("--config " + this.work) && a.contains("--mod-directory " + this.work), a);
			assertFalse(a.contains(this.game.toString()), a);
		}

		assertTrue(Files.readString(this.work.resolve("config.ini")).contains("write-data=" + this.work));
	}

	/** Those of the programs written down that still run. Fails if there were not as many as that. */
	private static List<String> running(List<String> noted, int programs) {
		assertEquals(1 + programs, noted.size(), "this Minecraft and what it started: " + noted);
		return noted.stream().skip(1).filter(l -> ProcessHandle.of(Long.parseLong(l.split(" ")[0])).filter(ProcessHandle::isAlive).isPresent()).toList();
	}

	/** Whoever reads or deletes the folder after that must be alone in it. */
	@Test
	void nothingRunsAnyMoreOnceItHasFailed() throws Exception {
		// The one that makes the lists would write when the other has long given up.
		program(Does.WRITE_LATE);
		FactorioSave s = save("a", new int[] {2, 1, 0}, "base");
		assertThrows(IOException.class, () -> export().run(s));
		assertEquals(List.of(), running(Files.readAllLines(this.work.resolve("started")), 2));
		Thread.sleep(2500);
		assertFalse(Files.exists(this.work.resolve("lists/late")));
	}

	@Test
	void whatIsGoingOnCanBeStopped() throws Exception {
		program(Does.SLEEP);
		FactorioSave s = save("a", new int[] {2, 1, 0}, "base");
		Export e = export();
		List<String> noted = Collections.synchronizedList(new ArrayList<>());
		Thread.ofVirtual().start(() -> {
			try {
				Path file = this.work.resolve("started");

				// This Minecraft, and the two that are started.
				for (int i = 0; i < 100 && noted.size() < 3; i++) {
					Thread.sleep(100);
					noted.clear();
					noted.addAll(Files.exists(file) ? Files.readAllLines(file) : List.of());
				}
			} catch (InterruptedException | IOException x) {
				// Then sooner.
			}

			e.stop();
		});
		long start = System.nanoTime();
		assertThrows(CancellationException.class, () -> e.run(s));
		assertTrue(System.nanoTime() - start < 20_000_000_000L);
		assertEquals(List.of(), running(noted, 2));
		assertTrue(noted.getFirst().startsWith(ProcessHandle.current().pid() + " "), noted.toString());
		// They wrote into it until just now.
		Copying.delete(this.work);
		assertFalse(Files.exists(this.work));
	}

	/** The number and the beginning of a program, as they are written down. */
	private static String line(ProcessHandle p, long later) {
		return p.pid() + " " + (p.info().startInstant().orElseThrow().toEpochMilli() + later) + "\n";
	}

	private static Process sleeping() throws IOException {
		return FakeFactorio.start(Does.SLEEP);
	}

	/** As Minecraft leaves it when it is closed by force: Factorio reads on. */
	@Test
	void theNextCopyEndsWhatAnEarlierOneLeftRunning() throws Exception {
		Process left = sleeping();
		Process other = sleeping();

		try {
			Process minecraft = FakeFactorio.start(Does.NOTHING);
			String gone = line(minecraft.toHandle(), 0);
			minecraft.waitFor();
			// The number of the second now belongs to another program than the one that was started; the last line was cut off.
			Files.writeString(this.work.resolve("started"), gone + line(left.toHandle(), 0) + line(other.toHandle(), -60_000) + other.pid());
			Started.end(this.work);
			assertTrue(left.waitFor(5, TimeUnit.SECONDS));
			assertTrue(other.isAlive());
		} finally {
			left.destroyForcibly();
			other.destroyForcibly();
		}
	}

	@Test
	void theCopyOfAnotherMinecraftIsLeftAlone() throws Exception {
		Process minecraft = sleeping();
		Process factorio = sleeping();

		try {
			Files.writeString(this.work.resolve("started"), line(minecraft.toHandle(), 0) + line(factorio.toHandle(), 0));
			Trouble t = assertThrows(Trouble.class, () -> Started.end(this.work));
			assertTrue(t.getMessage().startsWith("Another Minecraft is copying"), t.getMessage());
			assertTrue(minecraft.isAlive() && factorio.isAlive());
		} finally {
			minecraft.destroyForcibly();
			factorio.destroyForcibly();
		}
	}

	@Test
	void factorioIsFoundWhereItIsPut() throws IOException {
		Files.createFile(this.game.resolve("bin/x64/factorio"));
		Path home = this.temp.resolve("home");
		Path steam = home.resolve(".local/share/Steam/steamapps");
		Files.createDirectories(steam);
		Files.createDirectories(home.resolve(".factorio/saves"));
		// On another disk, as Steam writes it down.
		Path library = this.temp.resolve("disk");
		Files.createDirectories(library.resolve("steamapps/common"));
		Files.move(this.game, library.resolve("steamapps/common/Factorio"));
		Files.writeString(steam.resolve("libraryfolders.vdf"), folders(library));
		Factorio f = Factorio.find(Factorio.System.LINUX, home, Map.of());
		assertEquals(library.resolve("steamapps/common/Factorio/bin/x64/factorio"), f.program());
		assertEquals(home.resolve(".factorio/saves"), f.saves());
		assertEquals(library.resolve("steamapps/common/Factorio/data"), Factorio.data(f.program()));
	}

	/** Steam's list of its folders, in which a stroke to the left is written twice. */
	private static String folders(Path library) {
		return "\"libraryfolders\"\n{\n\t\"1\"\n\t{\n\t\t\"path\"\t\t\"" + library.toString().replace("\\", "\\\\") + "\"\n\t}\n}\n";
	}

	@Test
	void andOnWindows() throws IOException {
		Path programs = this.temp.resolve("Program Files (x86)");
		Path home = this.temp.resolve("home");
		Path library = this.temp.resolve("disk");
		Files.createFile(this.game.resolve("bin/x64/factorio.exe"));
		Files.createDirectories(programs.resolve("Steam/steamapps"));
		Files.createDirectories(home.resolve("AppData/Roaming/Factorio/saves"));
		Files.createDirectories(library.resolve("steamapps/common"));
		Files.move(this.game, library.resolve("steamapps/common/Factorio"));
		Files.writeString(programs.resolve("Steam/steamapps/libraryfolders.vdf"), folders(library));
		Factorio f = Factorio.find(Factorio.System.WINDOWS, home, Map.of("ProgramFiles(x86)", programs.toString(), "ProgramFiles", this.temp.resolve("none").toString()));
		assertEquals(library.resolve("steamapps/common/Factorio/bin/x64/factorio.exe"), f.program());
		assertEquals(home.resolve("AppData/Roaming/Factorio/saves"), f.saves());
		assertEquals(library.resolve("steamapps/common/Factorio/data"), Factorio.data(f.program()));
	}

	/** {@code TP_SAVE} a copy of a save, {@code TP_FACTORIO} the program, {@code TP_OUT} where the outcome is to stay. */
	@Test
	void aRealSave() throws Exception {
		assumeTrue(System.getenv("TP_SAVE") != null, "no TP_SAVE");
		Path file = Path.of(System.getenv("TP_SAVE"));
		Map<String, String> before = all(file.getParent());
		real(FactorioSave.in(file.getParent()).stream().filter(f -> f.file().equals(file)).findFirst().orElseThrow(), Path.of(System.getenv("TP_OUT")));
		assertEquals(before, all(file.getParent()));
	}

	/** The same without a save, as for the first world on a computer. */
	@Test
	void theRulesAlone() throws Exception {
		assumeTrue(System.getenv("TP_FACTORIO") != null, "no TP_FACTORIO");
		real(null, Path.of(System.getenv("TP_OUT") + "-rules"));
	}

	private void real(FactorioSave save, Path out) throws Exception {
		NativeWorld.loadLibrary(this.temp.resolve("lib"));
		Copying.delete(out);
		Files.createDirectories(out);
		Meter m = new Meter();
		Export e = new Export(Path.of(System.getenv("TP_FACTORIO")), out, m::at);
		Path bundle = e.run(save);
		m.at(CopyJob.Step.WORLD, 0f);

		try (NativeWorld world = NativeWorld.fromBundle(bundle.toString()); NativeWorld.Copy copy = world.copy()) {
			m.at(CopyJob.Step.WORLD, 0.7f);
			copy.write(out.resolve("core.tps"));
		}

		m.end();
	}

	/** What each step takes in time and in computing, how evenly the bar goes, and the most memory at once: of this program and of those it started. */
	private static final class Meter {
		private final long start = System.nanoTime();
		private final Map<Long, Double> theirs = new TreeMap<>();
		private final Thread thread = Thread.ofPlatform().daemon().start(this::watch);
		private CopyJob.Step step;
		private float part;
		private double from;
		private double cpu;
		private double moved;
		private double stood;
		private double stoodAt;
		private long most;

		private double now() {
			return (System.nanoTime() - this.start) / 1e9;
		}

		private synchronized double computed() {
			double own = ((com.sun.management.OperatingSystemMXBean) java.lang.management.ManagementFactory.getOperatingSystemMXBean()).getProcessCpuTime() / 1e9;
			return own + this.theirs.values().stream().mapToDouble(d -> d).sum();
		}

		synchronized void at(CopyJob.Step step, float part) {
			double t = now();

			if (step != this.step) {
				report();
				this.step = step;
				this.from = this.moved = t;
				this.cpu = computed();
				this.stood = 0;
				this.part = part;
			} else if ((int) (200 * part) != (int) (200 * this.part)) {
				if (t - this.moved > this.stood) {
					this.stood = t - this.moved;
					this.stoodAt = this.part;
				}

				this.moved = t;
				this.part = part;
			}
		}

		private void report() {
			if (this.step != null) {
				double t = now();

				if (t - this.moved > this.stood) {
					this.stood = t - this.moved;
					this.stoodAt = this.part;
				}

				System.out.printf("METER %-5s %6.1f s, computing %6.1f s, the bar stood still for at most %.1f s, at %.2f%n", this.step, t - this.from, computed() - this.cpu, this.stood, this.stoodAt);
			}
		}

		synchronized void end() {
			report();
			this.thread.interrupt();
			System.out.printf("METER all   %6.1f s, most memory %d MB%n", now(), this.most >> 10);
		}

		private void watch() {
			try {
				for (int i = 0;; i++) {
					List<String> ids = new ArrayList<>(List.of(String.valueOf(ProcessHandle.current().pid())));
					ProcessHandle.current().children().forEach(p -> ids.add(String.valueOf(p.pid())));
					Process ps = new ProcessBuilder("ps", "-o", "pid=,rss=,time=", "-p", String.join(",", ids)).start();
					long sum = 0;

					for (String l : new String(ps.getInputStream().readAllBytes(), StandardCharsets.US_ASCII).lines().toList()) {
						String[] f = l.strip().split("\\s+");
						sum += Long.parseLong(f[1]);

						// Minutes and seconds. What this program computes is known better.
						if (!f[0].equals(ids.getFirst())) {
							int colon = f[2].lastIndexOf(':');

							synchronized (this) {
								this.theirs.put(Long.parseLong(f[0]), 60 * Double.parseDouble(f[2].substring(0, colon)) + Double.parseDouble(f[2].substring(colon + 1)));
							}
						}
					}

					synchronized (this) {
						this.most = Math.max(this.most, sum);

						if (i % 10 == 0) {
							System.out.printf("METER at %6.1f s: %s %.3f, computed %.1f s, memory %d MB%n", now(), this.step, this.part, computed(), sum >> 10);
						}
					}

					Thread.sleep(500);
				}
			} catch (InterruptedException | IOException e) {
				// It is over.
			}
		}
	}
}
