package dev.throughput.client.saves;

import com.google.gson.Gson;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.nat.NativeWorld;
import dev.throughput.sim.RuleBook;
import dev.throughput.world.WorldKind;
import java.io.IOException;
import java.nio.file.FileSystemException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.time.LocalDate;
import java.util.concurrent.CancellationException;
import java.util.function.Consumer;
import net.minecraft.util.FileUtil;
import org.jspecify.annotations.Nullable;

/**
 * Makes a world of a save, from first to last; without a save it only fetches the rules. All of it lies in {@code throughput/copying} of the game folder until it is
 * whole; only then does it go to the other worlds, in one step, so that no half of one is ever seen there.
 */
public final class Copying extends CopyJob {
	/** Writes a new world with nothing in it into a folder. */
	@FunctionalInterface
	public interface Land {
		void write(Path folder) throws IOException;
	}

	private final @Nullable FactorioSave from;
	private final Path work;
	private final Path world;
	private final Path worlds;
	private final String name;
	private final Export export;
	private final Thread thread;
	private Consumer<CopyJob> after = j -> {
	};
	/** Why it could not even begin. The thread tells of it, as of everything else that goes wrong. */
	private @Nullable IOException wrong;
	/** False while the folder may be that of another Minecraft. */
	private boolean ours;
	private volatile boolean cancelled;
	private volatile @Nullable String made;

	/**
	 * @param game the game folder
	 * @param worlds where Minecraft has its worlds
	 * @param name of the new one
	 */
	public Copying(@Nullable FactorioSave from, Path program, Path game, Path worlds, String name, Land land) {
		super(from == null ? null : from.name());
		this.from = from;
		this.worlds = worlds;
		this.name = name;
		this.work = game.resolve(Throughput.MOD_ID).resolve("copying").toAbsolutePath().normalize();
		this.world = this.work.resolve("world");
		Path export = this.work.resolve("export");

		try {
			// Of one that was ended with the game.
			Started.end(export);
			this.ours = true;
			delete(this.work);
			Files.createDirectories(export);
			land.write(this.world);
		} catch (IOException e) {
			this.wrong = e;
		}

		this.export = new Export(program, export, this::at);
		this.thread = Thread.ofPlatform().name("Throughput copying").daemon().priority(Thread.NORM_PRIORITY - 1).unstarted(this::run);
	}

	/** Only what machines there are and how they work, for worlds in which one begins with nothing. */
	public static Copying rules(Path program, Path game, Path worlds) {
		return new Copying(null, program, game, worlds, "", folder -> {
		});
	}

	/** @param after hears of the end, on the thread that did the work */
	public void start(Consumer<CopyJob> after) {
		this.after = after;
		this.thread.start();
	}

	private void at(Step step, float part) {
		this.step = step;
		this.part = part;
	}

	/** The folder of the world, once there is one. */
	public @Nullable String made() {
		return this.made;
	}

	@Override
	public void cancel() {
		this.cancelled = true;
		this.export.stop();
	}

	/** For the end of the game: nothing we started goes on after it. */
	public void cancelAndWait() {
		cancel();

		try {
			this.thread.join(5000);
		} catch (InterruptedException e) {
			Thread.currentThread().interrupt();
		}
	}

	private void going() {
		if (this.cancelled) {
			throw new CancellationException();
		}
	}

	private void run() {
		long start = System.nanoTime();
		End how;

		try {
			if (this.wrong != null) {
				throw this.wrong;
			}

			make(this.export.run(this.from));
			how = End.DONE;
			Throughput.LOG.info("Copied {} in {} s", this.save == null ? "the rules" : this.save, (System.nanoTime() - start) / 1_000_000_000);
		} catch (CancellationException e) {
			how = End.STOPPED;
		} catch (Trouble e) {
			this.why = e.getMessage();
			how = End.FAILED;
			Throughput.LOG.warn("Could not copy {}: {}", this.save, e.getMessage());
		} catch (IOException | InterruptedException | RuntimeException e) {
			this.why = String.valueOf(e.getMessage()).contains("disk is full") ? "The disk is full." : "Something went wrong. What it was is in Minecraft's log.";
			how = this.cancelled ? End.STOPPED : End.FAILED;
			Throughput.LOG.error("Could not copy {}", this.save, e);
		}

		this.export.stop();

		try {
			if (this.ours) {
				delete(this.work);
			}
		} catch (IOException e) {
			Throughput.LOG.warn("Could not clean up after copying; the next copy will", e);
		}

		this.end = how;
		this.after.accept(this);
	}

	private void make(Path bundle) throws IOException {
		going();
		at(Step.WORLD, 0);

		if (this.from == null) {
			try (NativeWorld empty = NativeWorld.fromBundle(bundle.toString())) {
				RuleBook.keep(bundle, empty, new RuleBook.About("Factorio", RuleBook.describe(bundle).game(), LocalDate.now().toString()));
			}

			return;
		}

		Path ours = Files.createDirectories(this.world.resolve(Throughput.MOD_ID));
		RuleBook.About about = new RuleBook.About(this.save, RuleBook.describe(bundle).game(), LocalDate.now().toString());

		try (NativeWorld factory = NativeWorld.fromBundle(bundle.toString())) {
			going();
			at(Step.WORLD, 0.7f);

			try (NativeWorld.Copy copy = factory.copy()) {
				copy.write(ours.resolve("core.tps"));
			}

			Files.writeString(ours.resolve("names.json"), Names.of(bundle.resolve("locale.json")));
			Files.writeString(ours.resolve("rules.json"), new Gson().toJson(about));
			new WorldKind(WorldKind.Kind.SAVE, this.save, this.from.played(), System.currentTimeMillis(), 0).write(this.world);
			going();
			at(Step.WORLD, 0.9f);
			RuleBook.keep(bundle, factory, about);
		}

		going();
		Files.createDirectories(this.worlds);
		String folder = FileUtil.findAvailableName(this.worlds, this.name, "");
		Files.move(this.world, this.worlds.resolve(folder));
		this.made = folder;
	}

	/** On Windows a program that has just been ended holds its files for a moment longer. */
	private static void remove(Path p) throws IOException {
		for (int i = 0;; i++) {
			try {
				Files.delete(p);
				return;
			} catch (FileSystemException e) {
				if (i == 20) {
					throw e;
				}
			}

			try {
				Thread.sleep(100);
			} catch (InterruptedException e) {
				Thread.currentThread().interrupt();
				throw new IOException(e);
			}
		}
	}

	/** Never follows a link out of the folder. */
	static void delete(Path folder) throws IOException {
		if (!Files.isDirectory(folder)) {
			return;
		}

		Files.walkFileTree(folder, new SimpleFileVisitor<>() {
			@Override
			public FileVisitResult visitFile(Path file, BasicFileAttributes a) throws IOException {
				remove(file);
				return FileVisitResult.CONTINUE;
			}

			@Override
			public FileVisitResult postVisitDirectory(Path dir, @Nullable IOException e) throws IOException {
				remove(dir);
				return FileVisitResult.CONTINUE;
			}
		});
	}
}
