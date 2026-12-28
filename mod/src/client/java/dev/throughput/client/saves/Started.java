package dev.throughput.client.saves;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.jspecify.annotations.Nullable;

/**
 * Which programs a copy has started, written down beside its files. A Minecraft that is closed by force cannot end them any more: Factorio reads on, and would write into
 * the files of the next copy. So the next copy ends them first, and only them: a number alone may by then belong to another program, so the time it began must be right too.
 */
final class Started {
	private static final String FILE = "started";
	/** How exactly the time is known at which a program began, in milliseconds. */
	private static final long NEAR = 1000;
	private final Path file;

	/** The first line is the Minecraft that copies. */
	Started(Path work) throws IOException {
		this.file = work.resolve(FILE);
		note(ProcessHandle.current());
	}

	synchronized void note(ProcessHandle p) throws IOException {
		Files.writeString(this.file, p.pid() + " " + since(p) + "\n", StandardOpenOption.CREATE, StandardOpenOption.APPEND);
	}

	/** Ends what an earlier copy has left running in this folder. One that another Minecraft is making right now is left alone. */
	static void end(Path work) throws IOException {
		Path file = work.resolve(FILE);

		if (!Files.isRegularFile(file)) {
			return;
		}

		boolean first = true;

		for (String line : Files.readAllLines(file)) {
			ProcessHandle p = running(line);

			if (p != null && p.pid() != ProcessHandle.current().pid()) {
				if (first) {
					throw new Trouble("Another Minecraft is copying a save right now. Wait until it is done, then copy again.");
				}

				p.destroyForcibly();

				try {
					p.onExit().get(5, TimeUnit.SECONDS);
				} catch (TimeoutException | ExecutionException e) {
					throw new Trouble("Factorio is still busy with an earlier copy. Wait a few minutes, then copy again.");
				} catch (InterruptedException e) {
					Thread.currentThread().interrupt();
					throw new IOException(e);
				}
			}

			first = false;
		}
	}

	/** The program of a line, if it is still the same one. */
	private static @Nullable ProcessHandle running(String line) {
		try {
			int gap = line.indexOf(' ');
			long since = Long.parseLong(line.substring(gap + 1));
			return since == 0 ? null
					: ProcessHandle.of(Long.parseLong(line.substring(0, Math.max(gap, 0)))).filter(p -> p.isAlive() && Math.abs(since(p) - since) < NEAR).orElse(null);
		} catch (NumberFormatException e) {
			// Closed in the middle of the line.
			return null;
		}
	}

	private static long since(ProcessHandle p) {
		return p.info().startInstant().map(Instant::toEpochMilli).orElse(0L);
	}
}
