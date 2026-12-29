package dev.throughput;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeSet;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

/** The game does not start when one of these lists names a class that is not there, and no other unit test would tell. */
class PartsTest {
	@ParameterizedTest
	@ValueSource(strings = {"src/main/resources/throughput.mixins.json", "src/gametest/resources/throughput-test.mixins.json"})
	void everyMixinIsListedAndThere(String file) throws IOException {
		JsonObject list = read(file);
		String folder = list.get("package").getAsString().replace('.', '/');
		List<String> named = new ArrayList<>();

		for (String side : List.of("mixins", "client", "server")) {
			if (list.has(side)) {
				list.getAsJsonArray(side).forEach(e -> named.add(e.getAsString()));
			}
		}

		TreeSet<String> there = new TreeSet<>();

		for (Path source : sources()) {
			Path root = source.resolve(folder);

			if (Files.isDirectory(root)) {
				try (Stream<Path> files = Files.walk(root)) {
					files.map(f -> root.relativize(f).toString().replace('\\', '/')).filter(f -> f.endsWith(".java"))
						.forEach(f -> there.add(f.substring(0, f.length() - 5).replace('/', '.')));
				}
			}
		}

		assertFalse(there.isEmpty());
		assertEquals(there, new TreeSet<>(named));
		assertEquals(there.size(), named.size(), "one is named twice");
	}

	@ParameterizedTest
	@ValueSource(strings = {"src/main/resources/fabric.mod.json", "src/gametest/resources/fabric.mod.json"})
	void everyStartIsThere(String file) throws IOException {
		TreeSet<String> missing = new TreeSet<>();

		for (JsonElement starts : read(file).getAsJsonObject("entrypoints").asMap().values()) {
			for (JsonElement start : starts.getAsJsonArray()) {
				String path = start.getAsString().replace('.', '/') + ".java";

				if (sources().stream().noneMatch(s -> Files.isRegularFile(s.resolve(path)))) {
					missing.add(start.getAsString());
				}
			}
		}

		assertEquals(new TreeSet<>(), missing);
	}

	private static JsonObject read(String file) throws IOException {
		return JsonParser.parseString(Files.readString(Path.of(file))).getAsJsonObject();
	}

	private static List<Path> sources() {
		return Stream.of("main", "client", "gametest").map(s -> Path.of("src", s, "java")).toList();
	}
}
