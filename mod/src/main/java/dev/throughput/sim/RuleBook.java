package dev.throughput.sim;

import com.google.gson.Gson;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.nat.NativeWorld;
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.BasicFileAttributes;
import java.time.LocalDate;
import java.util.List;
import net.fabricmc.loader.api.FabricLoader;
import org.jspecify.annotations.Nullable;

/**
 * The rules of the factory file that was opened last on this computer: what there is to build and to make, and how it
 * works, without the factory itself. Every new world begins by them. They are the player's own, from their own game,
 * and lie beside it; none come with the mod.
 */
public final class RuleBook {
	/** Where the rules are from, for people. A world keeps it beside its factory. {@code game} is the version of the game they are of, or empty. */
	public record About(String file, String game, String kept) {
	}

	/** What the importer reads of an export besides the factory. */
	private static final List<String> RULES = List.of("prototypes.json", "defines.json", "combat.json", "space.json", "footprints.json", "forces.jsonl", "locale.json");
	/** What is empty where there is no factory. */
	private static final List<String> FACTORY = List.of("trains.jsonl", "logistics.jsonl", "circuits.jsonl", "electric.jsonl", "platforms.jsonl", "players.jsonl", "pods.jsonl",
			"requests.jsonl");

	private RuleBook() {
	}

	private static Path folder() {
		return FabricLoader.getInstance().getGameDir().resolve("throughput").resolve("rules");
	}

	/** Null if there are no rules on this computer. */
	public static synchronized @Nullable About about() {
		return about(folder().resolve("about.json"));
	}

	static @Nullable About about(Path file) {
		try {
			return Files.isRegularFile(file) ? new Gson().fromJson(Files.readString(file), About.class) : null;
		} catch (IOException | JsonParseException e) {
			Throughput.LOG.warn("Could not read {}", file, e);
			return null;
		}
	}

	/** What a file is called when it is told of, and the version of the game it was made with. */
	public static About describe(Path source) {
		String game = "";

		try {
			Path manifest = source.resolve("manifest.json");
			JsonObject o = Files.isRegularFile(manifest) ? new Gson().fromJson(Files.readString(manifest), JsonObject.class) : new JsonObject();
			game = o.has("game_version") ? o.get("game_version").getAsString() : "";
		} catch (IOException | JsonParseException e) {
			// The core says what is wrong with it, if it is of any use at all.
			Throughput.LOG.debug("No version in {}", source, e);
		}

		return new About(source.getFileName().toString(), game, LocalDate.now().toString());
	}

	/** Takes the rules of a file that has just been opened. That they cannot be kept is no reason not to play. */
	static void keep(Path source, NativeWorld opened) {
		keep(source, opened, Names.saved().get(), describe(source));
	}

	/** Takes the rules of an export that was read while another world may be running, whose names stay as they are. */
	public static void keep(Path bundle, NativeWorld opened, About about) {
		keep(bundle, opened, Names.of(bundle.resolve("locale.json")), about);
	}

	/** Not while a world begins by them: there is a moment in which the old ones are gone and the new ones not yet there. */
	private static synchronized void keep(Path source, NativeWorld opened, String names, About about) {
		Path now = folder();
		Path next = now.resolveSibling("rules.new");

		try {
			delete(next);
			Files.createDirectories(next);

			if (Files.isDirectory(source)) {
				// As they were written, for the core's own file is of no use to another version of the mod.
				bundle(source, next.resolve("export"));
			}

			write(next.resolve("core.tps"), opened);
			Files.writeString(next.resolve("names.json"), names);
			Files.writeString(next.resolve("about.json"), new Gson().toJson(about));
			delete(now);
			Files.move(next, now, StandardCopyOption.ATOMIC_MOVE);
		} catch (IOException | JsonParseException e) {
			Throughput.LOG.error("Could not keep the rules of {} for new worlds", source, e);
		}
	}

	private static void write(Path file, NativeWorld of) throws IOException {
		try (NativeWorld bare = of.fresh(true); NativeWorld.Copy copy = bare.copy()) {
			copy.write(file);
		}
	}

	/** An export with nothing built. */
	static void bundle(Path from, Path to) throws IOException {
		Files.createDirectories(to);
		JsonObject manifest = new Gson().fromJson(Files.readString(from.resolve("manifest.json")), JsonObject.class);
		manifest.add("surfaces", new JsonArray());
		manifest.add("totals", new JsonObject());
		Files.writeString(to.resolve("manifest.json"), new Gson().toJson(manifest));

		for (String f : RULES) {
			// Older exports lack some.
			if (Files.isRegularFile(from.resolve(f))) {
				Files.copy(from.resolve(f), to.resolve(f));
			}
		}

		for (String f : FACTORY) {
			Files.createFile(to.resolve(f));
		}
	}

	/** An empty world by these rules, whose names are the current ones from then on. Null if there are none. */
	static synchronized @Nullable NativeWorld open(boolean researched) throws IOException {
		Path from = folder();
		Path core = from.resolve("core.tps");

		if (!Files.isRegularFile(core)) {
			return null;
		}

		NativeWorld read;

		try {
			read = NativeWorld.load(core);
		} catch (IOException e) {
			if (!Files.isDirectory(from.resolve("export"))) {
				throw e;
			}

			// Written by another version of the mod.
			read = NativeWorld.fromBundle(from.resolve("export").toString());
			write(core, read);
		}

		Names.load(from.resolve("names.json"));

		try (NativeWorld all = read) {
			return all.fresh(researched);
		}
	}

	/** True once on every computer: for what is said only to somebody new. */
	static boolean first(String what) {
		Path file = folder().resolveSibling(what + ".told");

		try {
			if (Files.exists(file)) {
				return false;
			}

			Files.createDirectories(file.getParent());
			Files.createFile(file);
		} catch (IOException e) {
			Throughput.LOG.debug("Could not remember that it was told", e);
		}

		return true;
	}

	private static void delete(Path folder) throws IOException {
		if (!Files.isDirectory(folder)) {
			return;
		}

		Files.walkFileTree(folder, new SimpleFileVisitor<>() {
			@Override
			public FileVisitResult visitFile(Path file, BasicFileAttributes a) throws IOException {
				Files.delete(file);
				return FileVisitResult.CONTINUE;
			}

			@Override
			public FileVisitResult postVisitDirectory(Path dir, @Nullable IOException e) throws IOException {
				Files.delete(dir);
				return FileVisitResult.CONTINUE;
			}
		});
	}
}
