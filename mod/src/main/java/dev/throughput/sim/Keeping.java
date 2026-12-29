package dev.throughput.sim;

import dev.throughput.nat.NativeWorld;
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.List;
import java.util.stream.Stream;
import org.jspecify.annotations.Nullable;

/** Keeps the files of a world that its next save would take away for good. */
public final class Keeping {
	private Keeping() {
	}

	/** Where the files of an older version are kept, one folder for each form of the factory's file. */
	static Path folder(Path core, int form) {
		return core.resolveSibling("form-" + form);
	}

	/** The same before anything is saved, for a factory that is about to be moved. An error means that it must not be moved. Returns the folder if there was none before. */
	public static @Nullable Path ahead(Path core) throws IOException {
		int form = NativeWorld.form(core);

		if (form == 0) {
			return null;
		}

		Path to = folder(core, form);
		boolean there = Files.exists(to);
		older(core, form, Files.getFileStore(core).getUsableSpace());
		return there ? null : to;
	}

	/**
	 * Keeps all that lies beside a factory of an older form, as it is, before the first save in today's form takes its
	 * place. An error means that it is not kept whole, and nothing may be written over it.
	 *
	 * @param room bytes that are free on the disk, or 0 if that is not known
	 */
	static void older(Path core, int form, long room) throws IOException {
		Path to = folder(core, form);
		Path there = to.resolve(core.getFileName());

		if (NativeWorld.form(core) != form || Files.isRegularFile(there) && Files.mismatch(core, there) < 0) {
			return;
		}

		List<Path> files;
		long size = 0;

		try (Stream<Path> all = Files.list(core.getParent())) {
			files = all.filter(f -> Files.isRegularFile(f) && !f.toString().endsWith(".tmp")).toList();
		}

		for (Path f : files) {
			size += Files.size(f);
		}

		// Itself, and the save that is written beside the one before it, now and from then on.
		if (room > 0 && room < 2 * size) {
			throw new IOException("the disk has no room to keep the factory as the earlier version of Throughput left it, which takes " + (2 * size / 1_000_000 + 1) + " MB");
		}

		Path next = to.resolveSibling(to.getFileName() + ".tmp");
		RuleBook.delete(next);
		Files.createDirectories(next);

		for (Path f : files) {
			Path copy = next.resolve(f.getFileName());
			Files.copy(f, copy, StandardCopyOption.COPY_ATTRIBUTES);

			try (FileChannel c = FileChannel.open(copy, StandardOpenOption.WRITE)) {
				c.force(true);
			}
		}

		// There already is one only if somebody went back to the earlier version for a while. That is what came before this.
		RuleBook.delete(to);
		Files.move(next, to, StandardCopyOption.ATOMIC_MOVE);
	}

	/** Copies a file that cannot be read, so that the next save does not take it away. Returns the name it is kept under. */
	static String damaged(Path file) throws IOException {
		for (int i = 1;; i++) {
			Path to = file.resolveSibling(file.getFileName() + ".damaged" + (i == 1 ? "" : "-" + i));

			if (Files.notExists(to)) {
				Files.copy(file, to);
			} else if (Files.mismatch(file, to) >= 0) {
				continue;
			}

			return to.getFileName().toString();
		}
	}
}
