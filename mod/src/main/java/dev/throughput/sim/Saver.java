package dev.throughput.sim;

import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.List;
import java.util.function.Consumer;
import org.jspecify.annotations.Nullable;

/**
 * Writes saves on a thread of its own, one at a time. The files of a save are first
 * written beside the good ones and flushed to the disk; only once all of them are
 * there do they take their places. So what is on the disk is whole at every moment,
 * and a save that fails leaves the one before as it was. Called on the server thread.
 */
final class Saver {
	/** A file of a save. {@code content} runs on the writing thread. */
	record Entry(Path path, Content content) {
		private Path beside() {
			return this.path.resolveSibling(this.path.getFileName() + ".tmp");
		}
	}

	@FunctionalInterface
	interface Content {
		void write(Path file) throws IOException;
	}

	/** Told on the writing thread how each save went: null if it is on the disk. */
	private final Consumer<@Nullable Throwable> outcome;
	private @Nullable Thread writing;

	Saver(Consumer<@Nullable Throwable> outcome) {
		this.outcome = outcome;
	}

	/** Begins to write, after waiting for the save before this one. {@code after} runs in any case. */
	void write(List<Entry> files, Runnable after) {
		await();
		this.writing = new Thread(() -> {
			Throwable wrong = null;

			try {
				replace(files);
			} catch (Throwable t) {
				// Whatever it is, out of memory included: the save before is still there, and the player has to know.
				wrong = t;
			} finally {
				after.run();
			}

			this.outcome.accept(wrong);
		}, "Throughput save");
		this.writing.start();
	}

	/** Returns once nothing is being written any more. */
	void await() {
		boolean interrupted = false;

		while (this.writing != null) {
			try {
				this.writing.join();
				this.writing = null;
			} catch (InterruptedException e) {
				interrupted = true;
			}
		}

		if (interrupted) {
			Thread.currentThread().interrupt();
		}
	}

	private static void replace(List<Entry> files) throws IOException {
		try {
			for (Entry e : files) {
				Files.createDirectories(e.path.getParent());
				e.content.write(e.beside());

				try (FileChannel c = FileChannel.open(e.beside(), StandardOpenOption.WRITE)) {
					c.force(true);
				}
			}

			for (Entry e : files) {
				Files.move(e.beside(), e.path, StandardCopyOption.ATOMIC_MOVE);
			}
		} catch (Throwable t) {
			// Half a save helps nobody, and a full disk needs the room.
			for (Entry e : files) {
				try {
					Files.deleteIfExists(e.beside());
				} catch (IOException x) {
					t.addSuppressed(x);
				}
			}

			throw t;
		}
	}
}
