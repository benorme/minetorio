package dev.throughput.client.saves;

import dev.throughput.nat.Assembly;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CancellationException;
import java.util.concurrent.TimeUnit;
import java.util.function.BiConsumer;
import java.util.stream.Stream;
import org.jspecify.annotations.Nullable;

/**
 * Copies a save into a folder of ours, lets the player's own Factorio write down what is in the copy, and puts that
 * together for the core. In Factorio's folders files are opened to be read and nothing else: the game is started with a
 * configuration, a folder of mods and a folder to write into that are ours, without a window and without sound.
 */
final class Export {
	static final List<String> MOD = List.of("info.json", "config.lua", "control.lua", "lib/attrs.lua", "lib/conv.lua", "lib/entity.lua", "lib/export.lua", "lib/out.lua",
			"lib/robots.lua", "lib/trace.lua");
	/** What an export takes on the disk while it is made: some of it always, the rest by the size of the save. */
	private static final long ROOM = 400L << 20;
	private static final int TIMES = 20;

	private final Path program;
	private final Path data;
	private final Path work;
	private final BiConsumer<CopyJob.Step, Float> tell;
	private @Nullable Started started;
	private final Object lock = new Object();
	private final List<Process> running = new ArrayList<>();
	private @Nullable Assembly assembly;
	private boolean stopped;

	/** @param work a folder of ours, which is empty */
	Export(Path program, Path work, BiConsumer<CopyJob.Step, Float> tell) {
		this.program = program;
		this.data = Factorio.data(program);
		this.work = work;
		this.tell = tell;
	}

	/** Ends what is going on: {@link #run} then throws a {@link CancellationException}. Stops only the programs started here. */
	void stop() {
		synchronized (this.lock) {
			this.stopped = true;
			kill();

			if (this.assembly != null) {
				this.assembly.stop();
			}
		}
	}

	private void going() {
		synchronized (this.lock) {
			if (this.stopped) {
				throw new CancellationException();
			}
		}
	}

	/**
	 * The folder that the core reads. Without a save it is that of a new map with nothing built, for the sake of the rules in it.
	 * However it ends, nothing that was started for it runs any more then.
	 */
	Path run(@Nullable FactorioSave save) throws IOException, InterruptedException {
		try {
			return read(save);
		} finally {
			end();
		}
	}

	/** Two programs run side by side. If one fails, the other would go on writing into a folder that is about to be deleted. */
	private void end() {
		List<ProcessHandle> all;

		synchronized (this.lock) {
			all = kill();
		}

		all.forEach(p -> p.onExit().join());
	}

	/** They are not gone at once. The export is one long step, in which the game hears no gentle request. */
	private List<ProcessHandle> kill() {
		// With what they have started themselves, of which nobody knows once they are gone.
		List<ProcessHandle> all = this.running.stream().flatMap(p -> Stream.concat(p.descendants(), Stream.of(p.toHandle()))).toList();
		all.forEach(ProcessHandle::destroyForcibly);
		return all;
	}

	private Path read(@Nullable FactorioSave save) throws IOException, InterruptedException {
		if (!Files.isRegularFile(this.program)) {
			throw new Trouble("Factorio was not found on this computer.");
		}

		long needed = ROOM + (save == null ? 0 : TIMES * save.size());

		if (Files.getFileStore(this.work).getUsableSpace() < needed) {
			throw new Trouble("There is too little room on the disk. About " + Math.max(1, Math.round(needed / 1e9)) + " GB must be free while copying.");
		}

		Path mods = this.work.resolve("mods");
		Path input = this.work.resolve("save.zip");
		Path out = write(this.work);

		if (save != null) {
			copy(save, input);
			stage(ModList.of(input), mods);
		} else {
			stage(new ModList(new int[3], null), mods);
			Process made = start(this.work, "create", "--create", input.toString());

			while (!made.waitFor(250, TimeUnit.MILLISECONDS)) {
				going();
			}

			ended(made, this.work.resolve("create.log"));
		}

		// The lists of what there is in the game need no save and are made meanwhile.
		Path lists = this.work.resolve("lists");
		Path listMods = lists.resolve("mods");
		mod(listMods.resolve(ModList.EXPORTER));
		Files.copy(mods.resolve("mod-list.json"), listMods.resolve("mod-list.json"));
		Path listsOut = write(lists);
		this.tell.accept(CopyJob.Step.READ, 0f);
		Path raw = out.resolve("script-output").resolve("throughput");
		Process first = start(this.work, "read", "--benchmark", input.toString(), "--benchmark-ticks", "2");
		Process data = start(lists, "data", "--dump-data");
		Process names = null;
		boolean listed = false;

		while (true) {
			going();
			this.tell.accept(CopyJob.Step.READ, far(raw));

			if (!data.isAlive() && names == null) {
				ended(data, lists.resolve("data.log"));
				names = start(lists, "names", "--dump-prototype-locale");
			} else if (names != null && !names.isAlive() && !listed) {
				ended(names, lists.resolve("names.log"));
				listed = true;
			}

			if (first.waitFor(250, TimeUnit.MILLISECONDS)) {
				if (!Files.isRegularFile(raw.resolve("done.json"))) {
					going();
					throw said(this.work.resolve("read.log"));
				} else if (listed) {
					break;
				}

				Thread.sleep(100);
			}
		}

		this.tell.accept(CopyJob.Step.BUILD, 0f);
		Files.deleteIfExists(input);
		Path bundle = this.work.resolve("bundle");
		Files.createDirectories(bundle);
		assemble(raw, listsOut.resolve("script-output"), bundle);
		return bundle;
	}

	/** Reads the save and writes ours. That it is the same after as before shows that the game was not just writing it. */
	private void copy(FactorioSave save, Path to) throws IOException {
		byte[] buffer = new byte[1 << 20];
		long done = 0;

		try (InputStream in = Files.newInputStream(save.file()); OutputStream out = Files.newOutputStream(to)) {
			for (int n = in.read(buffer); n >= 0; n = in.read(buffer)) {
				going();
				out.write(buffer, 0, n);
				done += n;
				this.tell.accept(CopyJob.Step.COPY, (float) done / Math.max(1, save.size()));
			}
		} catch (NoSuchFileException e) {
			throw new Trouble("This save is no longer there. Factorio may have replaced or deleted it.");
		}

		FileTime now = Files.exists(save.file()) ? Files.getLastModifiedTime(save.file()) : null;

		if (now == null || now.toMillis() != save.played() || done != save.size()) {
			throw new Trouble("Factorio has just saved over this save. Please copy it again.");
		}
	}

	private void stage(ModList of, Path mods) throws IOException {
		var builtIn = ModList.builtIn(this.data);
		of.check(builtIn);
		mod(mods.resolve(ModList.EXPORTER));
		Files.writeString(mods.resolve("mod-list.json"), of.list(builtIn));
	}

	/** Our mod for Factorio, out of the jar. */
	private static void mod(Path to) throws IOException {
		Files.createDirectories(to.resolve("lib"));

		for (String f : MOD) {
			try (InputStream in = Export.class.getResourceAsStream("/" + ModList.EXPORTER + "/" + f)) {
				if (in == null) {
					throw new IOException("The jar lacks " + f);
				}

				Files.copy(in, to.resolve(f));
			}
		}
	}

	/** A configuration by which the game writes into {@code in/data} and nowhere else. */
	private Path write(Path in) throws IOException {
		Path out = in.resolve("data");
		Files.createDirectories(out);
		Files.writeString(in.resolve("config.ini"), "[path]\nread-data=" + this.data + "\nwrite-data=" + out + "\n");
		return out;
	}

	private Process start(Path in, String name, String... args) throws IOException {
		List<String> all = new ArrayList<>(List.of(this.program.toString(), "--config", in.resolve("config.ini").toString(), "--mod-directory", in.resolve("mods").toString(),
				"--disable-audio"));
		all.addAll(List.of(args));

		synchronized (this.lock) {
			going();

			if (this.started == null) {
				this.started = new Started(this.work);
			}

			Process p = new ProcessBuilder(all).directory(in.toFile()).redirectErrorStream(true).redirectOutput(in.resolve(name + ".log").toFile()).start();
			this.running.add(p);
			p.getOutputStream().close();
			this.started.note(p.toHandle());
			return p;
		}
	}

	private void ended(Process p, Path log) throws IOException {
		if (p.exitValue() != 0) {
			going();
			throw said(log);
		}
	}

	/** Of the time the game needs, its start is a small part, of which nothing is heard. */
	private static float far(Path raw) {
		try {
			return 0.05f + 0.95f * Float.parseFloat(Files.readString(raw.resolve("progress")).strip());
		} catch (IOException | NumberFormatException e) {
			return 0;
		}
	}

	/** What the game said last before it gave up, in our words where we know them. */
	static IOException said(Path log) throws IOException {
		String all = Files.isRegularFile(log) ? new String(Files.readAllBytes(log), StandardCharsets.UTF_8) : "";
		String last = all.lines().filter(l -> l.contains("Error") || l.contains("error")).findFirst().orElse("");

		if (all.contains("already running") || all.contains("Couldn't acquire exclusive lock")) {
			return new Trouble("Factorio could not be started a second time beside the one that is running. Close Factorio, then copy again.");
		} else if (all.contains("No space left") || all.contains("not enough space")) {
			return new Trouble("The disk is full.");
		} else if (all.contains("lower than the minimum input version")) {
			return new Trouble(ModList.TOO_OLD);
		} else if (all.contains("Map loading failed")) {
			return new Trouble("Factorio could not open this save. It may be damaged. Try whether it opens in Factorio itself.");
		}

		return new IOException("Factorio stopped before it had read the save" + (last.isEmpty() ? "" : ": " + last.strip()));
	}

	private void assemble(Path raw, Path lists, Path bundle) throws IOException {
		try (Assembly a = new Assembly()) {
			synchronized (this.lock) {
				going();
				this.assembly = a;
			}

			Thread watch = Thread.ofVirtual().start(() -> {
				try {
					while (true) {
						Thread.sleep(100);
						this.tell.accept(CopyJob.Step.BUILD, a.done());
					}
				} catch (InterruptedException e) {
					// It is done.
				}
			});

			try {
				if (!a.run(raw, lists, bundle)) {
					throw new CancellationException();
				}
			} finally {
				watch.interrupt();

				synchronized (this.lock) {
					this.assembly = null;
				}

				join(watch);
			}
		}
	}

	private static void join(Thread t) {
		try {
			t.join();
		} catch (InterruptedException e) {
			Thread.currentThread().interrupt();
		}
	}
}
