package dev.throughput.client.saves;

import com.google.gson.Gson;
import com.google.gson.JsonParseException;
import dev.throughput.Throughput;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import net.fabricmc.loader.api.FabricLoader;
import org.jspecify.annotations.Nullable;

/**
 * Where Factorio is on this computer: its folder of saves and its program. Found where Steam and Factorio's own
 * installers put them, or told by the player, which is kept in {@code throughput/factorio.json}. Nothing here writes
 * into Factorio's folders.
 *
 * @param saves null if there is no such folder
 * @param program null if there is none
 */
public record Factorio(@Nullable Path saves, @Nullable Path program) {
	/** What the player has said; {@code agreed} that Factorio may be started. */
	private record Told(@Nullable String saves, @Nullable String program, boolean agreed) {
	}

	enum System {
		MAC, WINDOWS, LINUX;

		static System here() {
			String os = java.lang.System.getProperty("os.name").toLowerCase(Locale.ROOT);
			return os.contains("mac") ? MAC : os.contains("win") ? WINDOWS : LINUX;
		}
	}

	private static final Gson GSON = new Gson();
	private static @Nullable Factorio found;

	private static Path file() {
		return FabricLoader.getInstance().getGameDir().resolve(Throughput.MOD_ID).resolve("factorio.json");
	}

	private static Told told() {
		try {
			Told t = Files.isRegularFile(file()) ? GSON.fromJson(Files.readString(file()), Told.class) : null;
			return t == null ? new Told(null, null, false) : t;
		} catch (IOException | JsonParseException e) {
			Throughput.LOG.warn("Could not read {}", file(), e);
			return new Told(null, null, false);
		}
	}

	private static void tell(Told t) {
		try {
			Files.createDirectories(file().getParent());
			Files.writeString(file(), GSON.toJson(t));
		} catch (IOException e) {
			Throughput.LOG.error("Could not write {}", file(), e);
		}

		found = null;
	}

	/** Where it is, as far as one can tell now. */
	public static synchronized Factorio get() {
		if (found == null) {
			Told t = told();
			Path home = Path.of(java.lang.System.getProperty("user.home"));
			Factorio f = find(System.here(), home, java.lang.System.getenv());
			found = new Factorio(t.saves != null ? Path.of(t.saves) : f.saves, t.program != null ? Path.of(t.program) : f.program);
		}

		return found;
	}

	/** Looks again: something may have been installed since. */
	public static synchronized void forget() {
		found = null;
	}

	/** Takes a folder of saves, or Factorio's own that has one in it. */
	public static synchronized void saves(Path folder) {
		Path inside = folder.resolve("saves");
		Told t = told();
		tell(new Told((Files.isDirectory(inside) ? inside : folder).toString(), t.program, t.agreed));
	}

	/** Takes what a player points at, be it the program, the app on a Mac or the folder it lies in; false if there is no Factorio in it. */
	public static synchronized boolean program(Path at) {
		Path p = program(System.here(), at);

		if (p == null) {
			return false;
		}

		Told t = told();
		tell(new Told(t.saves, p.toString(), t.agreed));
		return true;
	}

	/** Whether the player has agreed to Factorio being started. */
	public static synchronized boolean agreed() {
		return told().agreed;
	}

	public static synchronized void agree() {
		Told t = told();
		tell(new Told(t.saves, t.program, true));
	}

	/** The folder with the game's own data, which belongs to a program. */
	static Path data(Path program) {
		// On a Mac Contents/MacOS/factorio and Contents/data; elsewhere bin/x64/factorio and data, or /usr/share/factorio.
		Path beside = program.getParent().resolveSibling("data");
		Path above = program.getParent().getParent() == null ? beside : program.getParent().getParent().resolveSibling("data");
		return Files.isDirectory(beside) ? beside : Files.isDirectory(above) ? above : Path.of("/usr/share/factorio");
	}

	static Factorio find(System os, Path home, Map<String, String> env) {
		Path saves = switch (os) {
		case MAC -> home.resolve("Library/Application Support/factorio/saves");
		case WINDOWS -> path(env.get("APPDATA"), home.resolve("AppData/Roaming")).resolve("Factorio/saves");
		case LINUX -> home.resolve(".factorio/saves");
		};
		Path program = null;

		for (Path p : places(os, home, env)) {
			program = program == null ? program(os, p) : program;
		}

		// The one without an installer keeps its saves beside itself.
		if (!Files.isDirectory(saves) && program != null) {
			Path own = data(program).resolveSibling("saves");
			saves = Files.isDirectory(own) ? own : saves;
		}

		return new Factorio(Files.isDirectory(saves) ? saves : null, program);
	}

	private static Path path(@Nullable String s, Path otherwise) {
		try {
			return s == null || s.isBlank() ? otherwise : Path.of(s);
		} catch (InvalidPathException e) {
			return otherwise;
		}
	}

	/** Folders that Factorio may lie in, the likeliest first. */
	private static List<Path> places(System os, Path home, Map<String, String> env) {
		List<Path> out = new ArrayList<>();
		List<Path> steam = new ArrayList<>();

		switch (os) {
		case MAC -> steam.add(home.resolve("Library/Application Support/Steam"));
		case WINDOWS -> {
			steam.add(path(env.get("ProgramFiles(x86)"), Path.of("C:/Program Files (x86)")).resolve("Steam"));
			steam.add(path(env.get("ProgramFiles"), Path.of("C:/Program Files")).resolve("Steam"));
		}
		case LINUX -> {
			steam.add(home.resolve(".steam/steam"));
			steam.add(home.resolve(".local/share/Steam"));
			steam.add(home.resolve(".var/app/com.valvesoftware.Steam/.local/share/Steam"));
		}
		}

		for (Path s : steam) {
			out.add(s.resolve("steamapps/common/Factorio"));
			libraries(s).forEach(l -> out.add(l.resolve("steamapps/common/Factorio")));
		}

		switch (os) {
		case MAC -> {
			out.add(Path.of("/Applications"));
			out.add(home.resolve("Applications"));
		}
		case WINDOWS -> {
			out.add(path(env.get("ProgramFiles"), Path.of("C:/Program Files")).resolve("Factorio"));
			out.add(path(env.get("ProgramFiles(x86)"), Path.of("C:/Program Files (x86)")).resolve("Factorio"));
		}
		case LINUX -> {
			out.add(home.resolve("factorio"));
			out.add(home.resolve("Games/factorio"));
			out.add(Path.of("/opt/factorio"));
			out.add(Path.of("/usr/bin/factorio"));
		}
		}

		return out;
	}

	private static final Pattern LIBRARY = Pattern.compile("\"path\"\\s+\"((?:[^\"\\\\]|\\\\.)*)\"");

	/** The other folders in which Steam has games. */
	private static List<Path> libraries(Path steam) {
		List<Path> out = new ArrayList<>();
		Path file = steam.resolve("steamapps/libraryfolders.vdf");

		try {
			Matcher m = LIBRARY.matcher(Files.isRegularFile(file) ? Files.readString(file) : "");

			while (m.find()) {
				out.add(Path.of(m.group(1).replace("\\\\", "\\")));
			}
		} catch (IOException | InvalidPathException e) {
			Throughput.LOG.debug("Could not read Steam's list of folders", e);
		}

		return out;
	}

	/** The program in a folder, or the folder's own if it is one; null if there is none. */
	static @Nullable Path program(System os, Path at) {
		List<String> inside = switch (os) {
		case MAC -> List.of("", "Contents/MacOS/factorio", "factorio.app/Contents/MacOS/factorio", "Factorio.app/Contents/MacOS/factorio");
		case WINDOWS -> List.of("", "bin/x64/factorio.exe", "x64/factorio.exe", "factorio.exe");
		case LINUX -> List.of("", "bin/x64/factorio", "x64/factorio", "factorio");
		};

		for (String s : inside) {
			Path p = s.isEmpty() ? at : at.resolve(s);
			String name = String.valueOf(p.getFileName()).toLowerCase(Locale.ROOT);

			if (Files.isRegularFile(p) && (name.equals("factorio") || name.equals("factorio.exe"))) {
				return p.toAbsolutePath().normalize();
			}
		}

		return null;
	}
}
