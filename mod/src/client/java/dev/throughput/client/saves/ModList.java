package dev.throughput.client.saves;

import com.google.gson.Gson;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.InflaterInputStream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipException;
import java.util.zip.ZipFile;
import org.jspecify.annotations.Nullable;

/** What a save says of itself at its beginning: the version of the game that wrote it and the mods it was played with. */
record ModList(int[] version, @Nullable List<String> used) {
	static final String EXPORTER = "throughput-exporter";
	private static final int HEAD = 65536;
	/** The one Factorio that our mod for it is written for. Every other leaves it out, whatever the save. */
	private static final int[] KNOWN = {2, 1};
	/** What can be bought or left out of the game, by the name players know. */
	private static final Map<String, String> PARTS = Map.of("space-age", "Space Age", "quality", "Quality", "elevated-rails", "Elevated Rails", "recycler", "the recycler");
	static final String TOO_OLD = "This save is from a Factorio too old for the one on this computer. Open and save it there with a version in between, then copy again.";
	private static final String NAME = "[A-Za-z0-9_ -]+";
	/** Three numbers of a version, a byte each or 0xff and two more, and four bytes of a checksum. */
	private static final Pattern TAIL = Pattern.compile("(?:[\\x00-\\xfe]|\\xff..){3}.{4}", Pattern.DOTALL);
	/** One mod may need, wish for or refuse another. */
	private static final Pattern NEEDS = Pattern.compile("\\s*(\\+|~|\\?|\\(\\?\\)|!)?\\s*([A-Za-z0-9_-]+)");

	static ModList of(Path save) throws IOException {
		try (ZipFile zip = new ZipFile(save.toFile())) {
			ZipEntry level = entry(zip, "/level.dat0");
			level = level != null ? level : entry(zip, "/level-init.dat");
			// In one piece, as all were before 0.17. Later ones can be so too, and Factorio opens those.
			boolean whole = level == null;
			level = whole ? entry(zip, "/level.dat") : level;

			if (level == null) {
				throw new Trouble("This file is not a Factorio save.");
			}

			byte[] head;

			try (InputStream in = whole ? zip.getInputStream(level) : new InflaterInputStream(zip.getInputStream(level))) {
				head = in.readNBytes(HEAD);
			} catch (ZipException e) {
				// Not packed a second time.
				try (InputStream in = zip.getInputStream(level)) {
					head = in.readNBytes(HEAD);
				}
			}

			ModList of = read(head);

			if (whole && of.version[0] == 0) {
				throw new Trouble(TOO_OLD);
			}

			return of;
		} catch (ZipException e) {
			throw new Trouble("This save cannot be read. It may be damaged, or Factorio may just be writing it.");
		}
	}

	private static @Nullable ZipEntry entry(ZipFile zip, String end) {
		return zip.stream().filter(e -> e.getName().endsWith(end)).findFirst().orElse(null);
	}

	static ModList read(byte[] head) {
		int[] version = new int[3];

		for (int i = 0; i < 3 && 2 * i + 1 < head.length; i++) {
			version[i] = head[2 * i] & 0xFF | (head[2 * i + 1] & 0xFF) << 8;
		}

		// The first is always "base", and before it stands how many there are.
		String s = new String(head, StandardCharsets.ISO_8859_1);

		for (int start = s.indexOf("\4base"); start >= 0; start = s.indexOf("\4base", start + 1)) {
			List<String> found = new ArrayList<>();
			Matcher tail = TAIL.matcher(s);
			int at = start;

			while (at < s.length()) {
				int end = at + 1 + s.charAt(at);

				if (end > s.length() || !s.substring(at + 1, end).matches(NAME) || !tail.region(end, s.length()).lookingAt()) {
					break;
				}

				found.add(s.substring(at + 1, end));
				at = tail.end();
			}

			if (!found.isEmpty() && start > 0 && s.charAt(start - 1) == found.size()) {
				return new ModList(version, found);
			}
		}

		return new ModList(version, null);
	}

	/** The mods that come with the game, by name, with what each says it needs. {@code data} is only read. */
	static Map<String, JsonObject> builtIn(Path data) throws IOException {
		Map<String, JsonObject> out = new TreeMap<>();

		try (DirectoryStream<Path> all = Files.newDirectoryStream(data, Files::isDirectory)) {
			for (Path p : all) {
				Path info = p.resolve("info.json");

				if (Files.isRegularFile(info)) {
					JsonObject o = new Gson().fromJson(Files.readString(info), JsonObject.class);
					String name = o.get("name").getAsString();

					if (!name.equals("core")) {
						out.put(name, o);
					}
				}
			}
		} catch (JsonParseException e) {
			throw new IOException(e);
		}

		if (!out.containsKey("base")) {
			throw new Trouble("The Factorio found on this computer is not complete.");
		}

		return out;
	}

	private static int[] numbers(String version) {
		int[] n = Arrays.stream(version.split("\\.")).mapToInt(Integer::parseInt).toArray();
		return Arrays.copyOf(n, 3);
	}

	private static String text(int[] version) {
		return version[0] + "." + version[1] + "." + version[2];
	}

	/** Says so in plain words if this game cannot be asked, or cannot open the save. */
	void check(Map<String, JsonObject> builtIn) throws Trouble {
		int[] game = numbers(builtIn.get("base").get("version").getAsString());
		int known = Arrays.compare(Arrays.copyOf(game, 2), KNOWN);

		if (known != 0) {
			String both = "The Factorio on this computer is " + text(game) + ", and this Minetorio can read " + KNOWN[0] + "." + KNOWN[1] + " only. ";
			throw new Trouble(both + (known < 0 ? "Update Factorio, then try again." : "A newer Minetorio is needed."));
		} else if (Arrays.compare(this.version, game) > 0) {
			throw new Trouble("This save is from Factorio " + text(this.version) + ", and the Factorio on this computer is " + text(game) + ". Update Factorio, then copy again.");
		}

		List<String> missing = this.used == null ? List.of() : this.used.stream().filter(m -> !builtIn.containsKey(m)).toList();
		List<String> foreign = missing.stream().filter(m -> !PARTS.containsKey(m)).toList();

		if (!foreign.isEmpty()) {
			String some = String.join(", ", foreign.subList(0, Math.min(3, foreign.size())));
			throw new Trouble("This save uses mods, which Minetorio does not know yet: " + some + (foreign.size() > 3 ? " and " + (foreign.size() - 3) + " more." : "."));
		} else if (!missing.isEmpty()) {
			String part = PARTS.get(missing.contains("space-age") ? "space-age" : missing.getFirst());
			throw new Trouble("This save was played with " + part + ", which the Factorio on this computer does not have.");
		}
	}

	/** Factorio's mod-list.json: those of the save, what they have come to need since, and ours. */
	String list(Map<String, JsonObject> builtIn) {
		TreeSet<String> on = new TreeSet<>();
		Deque<String> queue = new ArrayDeque<>(this.used == null ? builtIn.keySet() : this.used);

		while (!queue.isEmpty()) {
			String name = queue.pop();
			JsonObject info = builtIn.get(name);

			if (info != null && on.add(name) && info.get("dependencies") instanceof JsonArray needs) {
				needs.forEach(n -> {
					Matcher m = NEEDS.matcher(n.getAsString());

					if (m.lookingAt() && (m.group(1) == null || m.group(1).equals("+") || m.group(1).equals("~"))) {
						queue.push(m.group(2));
					}
				});
			}
		}

		JsonArray mods = new JsonArray();
		builtIn.keySet().forEach(name -> mods.add(mod(name, on.contains(name))));
		mods.add(mod(EXPORTER, true));
		JsonObject all = new JsonObject();
		all.add("mods", mods);
		return new Gson().toJson(all);
	}

	private static JsonObject mod(String name, boolean on) {
		JsonObject o = new JsonObject();
		o.addProperty("name", name);
		o.addProperty("enabled", on);
		return o;
	}
}
