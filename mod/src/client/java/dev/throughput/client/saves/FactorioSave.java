package dev.throughput.client.saves;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.stream.Stream;

/** A save in Factorio's folder, as one sees it without opening it. {@code played} is in milliseconds. */
public record FactorioSave(Path file, String name, long played, long size) {
	private static final int MOST = 8 << 20;

	/** The saves in a folder, the one played last first. Only looks. */
	public static List<FactorioSave> in(Path folder) throws IOException {
		List<FactorioSave> out = new ArrayList<>();

		try (Stream<Path> all = Files.list(folder)) {
			for (Path p : (Iterable<Path>) all::iterator) {
				String name = p.getFileName().toString();

				if (name.endsWith(".zip") && !name.startsWith(".")) {
					try {
						BasicFileAttributes a = Files.readAttributes(p, BasicFileAttributes.class);

						if (a.isRegularFile()) {
							out.add(new FactorioSave(p, name.substring(0, name.length() - 4), a.lastModifiedTime().toMillis(), a.size()));
						}
					} catch (IOException e) {
						// Gone between the two looks: the game writes a save beside and moves it.
					}
				}
			}
		}

		out.sort(Comparator.comparingLong(FactorioSave::played).reversed());
		return out;
	}

	/** The picture Factorio puts into a save, or nothing. */
	public byte[] picture() throws IOException {
		try (ZipFile zip = new ZipFile(this.file.toFile())) {
			ZipEntry e = zip.stream().filter(z -> z.getName().endsWith("/preview.jpg") || z.getName().endsWith("/preview.png")).findFirst().orElse(null);

			if (e == null || e.getSize() > MOST) {
				return new byte[0];
			}

			try (InputStream in = zip.getInputStream(e)) {
				return in.readNBytes(MOST);
			}
		}
	}
}
