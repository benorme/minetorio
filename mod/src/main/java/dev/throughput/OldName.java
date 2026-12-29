package dev.throughput;

import dev.throughput.sim.Keeping;
import dev.throughput.sim.SimHost;
import dev.throughput.world.WorldKind;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.function.Consumer;
import java.util.stream.Stream;
import org.jspecify.annotations.Nullable;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * What this mod was called at first, and what players still have under that name: worlds and settings. Every name within
 * a world is read as today's by {@code IdentifierMixin}; nothing in it is written anew for that. Folders are the only thing
 * to change, when the world is opened. What lies outside of worlds is copied, so that the earlier version still starts as it was.
 *
 * <p>Until {@code scripts/rename.py} has been run both names are the same, and nothing here does anything.
 */
public final class OldName {
	/** In two pieces, or the script would change it too. */
	public static final String ID = "through" + "put";
	/** How many letters that has. Nearly every other name is told from it by this alone. */
	public static final int LETTERS = 10;
	/** As it was written for people. */
	public static final String WRITTEN = "Through" + "put";
	// Not the mod's own, which would register its blocks: tests use this without the game.
	private static final Logger LOG = LoggerFactory.getLogger("Throughput");

	private OldName() {
	}

	/** The mod's folder in that of a world, whether or not that has been opened since. For looking only. */
	public static Path in(Path world) {
		Path now = world.resolve(Throughput.MOD_ID);
		Path was = world.resolve(ID);
		return Files.notExists(now) && Files.exists(was) ? was : now;
	}

	/**
	 * Gives the folders in a world today's name. Only while the world is locked and before anything of its lands is read.
	 * Each takes one step, and what is done is seen from the folders themselves: whoever is stopped in between goes on here
	 * at the next opening. An error means that the world must not be opened, or empty lands would be made beside the old ones.
	 * A world whose factory this version cannot open keeps every folder and every byte, and says so with {@link Shut}.
	 */
	public static void world(Path world) throws IOException {
		if (!Files.notExists(world.resolve(ID)) && !WorldKind.read(world).known()) {
			throw new Shut(WorldKind.LATER, null);
		}

		world(world, ID, Throughput.MOD_ID, SimHost::tried, done -> {
		});
	}

	/** Why this version cannot go on with a world, in which nothing has been touched. */
	public static final class Shut extends IOException {
		Shut(String why, @Nullable Throwable cause) {
			super(why, cause);
		}
	}

	/** Reads a stored factory to its end, or says why that does not go. */
	interface Trial {
		void of(Path core) throws IOException;
	}

	static void world(Path world, String was, String now, Trial trial, Consumer<Path> each) throws IOException {
		if (was.equals(now)) {
			return;
		}

		Path core = world.resolve(was).resolve("core.tps");

		Path kept = null;

		// One that cannot be looked at is there all the same.
		if (!Files.notExists(core)) {
			// First of all, before anything has another name or is written: the version that made this world must still find
			// all of it if this one cannot go on with it.
			try {
				trial.of(core);
			} catch (IOException e) {
				throw new Shut(e.getMessage(), e);
			}

			// Then the factory as an older version left it is put by.
			kept = Keeping.ahead(core);
		}

		List<Path> done = new ArrayList<>();
		Consumer<Path> note = p -> {
			done.add(p);
			each.accept(p);
		};

		try {
			Path lands = world.resolve("dimensions");
			rename(world, lands, was, now, note);

			for (Path from : folders(lands)) {
				for (Path land : folders(from)) {
					rename(world, land.resolve("data"), was, now, note);
				}
			}

			rename(world, world.resolve("data"), was, now, note);
			// Last: as long as this one has the old name, the world has not been through here.
			rename(world, world, was, now, note);
		} catch (IOException e) {
			back(done, was, kept);
			throw e;
		}
	}

	/** One of the folders could not be renamed, so the others get their old names again: half a world is of use to no version. */
	private static void back(List<Path> done, String was, @Nullable Path kept) {
		try {
			for (Path p : done.reversed()) {
				Files.move(p, p.resolveSibling(was), StandardCopyOption.ATOMIC_MOVE);
			}

			if (kept != null) {
				delete(kept);
			}
		} catch (IOException e) {
			LOG.error("Could not give the folders their old names again. At the next opening it goes on from here", e);
		}
	}

	private static List<Path> folders(Path in) throws IOException {
		if (!Files.isDirectory(in)) {
			return List.of();
		}

		try (Stream<Path> all = Files.list(in)) {
			return all.filter(Files::isDirectory).sorted().toList();
		}
	}

	private static void rename(Path world, Path in, String was, String now, Consumer<Path> each) throws IOException {
		Path from = in.resolve(was);
		Path to = in.resolve(now);

		if (Files.notExists(from)) {
			return;
		}

		if (Files.exists(to)) {
			LOG.warn("There is {} and also {}. The first counts, the other is left as it is.", to, from);
			return;
		}

		try {
			Files.move(from, to, StandardCopyOption.ATOMIC_MOVE);
		} catch (IOException e) {
			throw new IOException("The folder " + world.getParent().relativize(from) + " could not be renamed to \"" + now
					+ "\". Another program may have a file in it open, or it may be protected.", e);
		}

		LOG.info("{} is called {} now", from, now);
		each.accept(to);
	}

	/** Copies what is kept on this computer for all worlds, unless today's name has it already. */
	static void computer(Path game, Path config) {
		computer(game, config, ID, Throughput.MOD_ID);
	}

	static void computer(Path game, Path config, String was, String now) {
		if (!was.equals(now)) {
			copy(config.resolve(was + ".properties"), config.resolve(now + ".properties"));
			copy(config.resolve(was + "-map.properties"), config.resolve(now + "-map.properties"));
			copy(game.resolve(was), game.resolve(now));
		}
	}

	private static void copy(Path from, Path to) {
		if (Files.notExists(from) || Files.exists(to)) {
			return;
		}

		// Whole or not at all, should the game be ended meanwhile.
		Path half = to.resolveSibling(to.getFileName() + ".new");

		try {
			delete(half);

			try (Stream<Path> all = Files.walk(from)) {
				// What was left of copying a save is large and of no use to anybody.
				all.filter(f -> !f.startsWith(from.resolve("copying"))).forEach(f -> one(f, half.resolve(from.relativize(f).toString())));
			}

			Files.move(half, to, StandardCopyOption.ATOMIC_MOVE);
			LOG.info("{} is taken over as {}; the old one stays for the earlier version", from, to.getFileName());
		} catch (IOException | UncheckedIOException e) {
			LOG.error("Could not take over {}", from, e);
		}
	}

	private static void one(Path from, Path to) {
		try {
			Files.copy(from, to, StandardCopyOption.COPY_ATTRIBUTES);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	private static void delete(Path folder) throws IOException {
		if (Files.exists(folder)) {
			try (Stream<Path> all = Files.walk(folder)) {
				for (Path p : all.sorted(Comparator.reverseOrder()).toList()) {
					Files.delete(p);
				}
			}
		}
	}
}
