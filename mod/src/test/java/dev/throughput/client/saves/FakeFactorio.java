package dev.throughput.client.saves;

import java.io.IOException;
import java.net.URISyntaxException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;

/** A made-up Factorio: a program of its own that runs on every computer the tests run on, and does one thing. */
public final class FakeFactorio {
	enum Does {
		/** Ends at once, as if all were well. */
		NOTHING,
		/** Leaves a file where it was started. */
		LEAVE_A_FILE,
		/** Says what the real one says of a save from before 1.0. */
		TOO_OLD,
		/** The same of a damaged one. */
		DAMAGED,
		/** Writes down what it was started with, and fails. */
		WRITE_ARGUMENTS,
		/** Where the lists are made it writes when the other has long given up; elsewhere it fails. */
		WRITE_LATE,
		SLEEP
	}

	private FakeFactorio() {
	}

	static boolean windows() {
		return System.getProperty("os.name").toLowerCase(Locale.ROOT).contains("win");
	}

	private static List<String> command(Does does) {
		try {
			return List.of(Path.of(System.getProperty("java.home"), "bin", "java").toString(), "-Xshare:auto", "-XX:TieredStopAtLevel=1", "-cp",
					Path.of(FakeFactorio.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toString(), FakeFactorio.class.getName(), does.name());
		} catch (URISyntaxException e) {
			throw new IllegalStateException(e);
		}
	}

	/** Puts it into a folder, where it is started like the real one. */
	static Path install(Path folder, Does does) throws IOException {
		String line = String.join(" ", command(does).stream().map(s -> '"' + s + '"').toList());
		Path p = folder.resolve(windows() ? "factorio.cmd" : "factorio");
		Files.writeString(p, windows() ? "@" + line + " %*\r\n" : "#!/bin/sh\nexec " + line + " \"$@\"\n");

		if (!windows() && !p.toFile().setExecutable(true)) {
			throw new IOException("not executable: " + p);
		}

		return p;
	}

	static Process start(Does does) throws IOException {
		return new ProcessBuilder(command(does)).start();
	}

	public static void main(String[] args) throws Exception {
		Path here = Path.of("").toAbsolutePath();

		switch (Does.valueOf(args[0])) {
		case NOTHING -> {
		}
		case LEAVE_A_FILE -> Files.createFile(here.resolve("was-started"));
		case TOO_OLD -> fail("Error Util.cpp:81: Map version 0.16.51-4 cannot be loaded because it is lower than the minimum input version (1.0.0-0).");
		case DAMAGED -> fail("Warning Map.cpp:372: Map loading failed: Invalid bool loaded from input file.");
		case WRITE_ARGUMENTS -> {
			Files.writeString(here.resolve("args"), String.join(" ", List.of(args).subList(1, args.length)) + "\n");
			fail("Error: made up");
		}
		case WRITE_LATE -> {
			if (!here.endsWith("lists")) {
				fail("Error: made up");
			}

			Thread.sleep(2000);
			Files.createFile(here.resolve("late"));
		}
		case SLEEP -> Thread.sleep(60_000);
		}
	}

	private static void fail(String said) {
		System.out.println(said);
		System.exit(1);
	}
}
