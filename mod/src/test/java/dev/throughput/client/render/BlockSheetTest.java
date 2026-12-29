package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.DataInputStream;
import java.io.IOException;
import java.net.JarURLConnection;
import java.net.URI;
import java.net.URL;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import net.minecraft.client.renderer.texture.Stitcher;
import net.minecraft.resources.Identifier;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

/**
 * The game lays all pictures of blocks, its own and ours, onto one sheet whose sides are powers of two. Here it does so by its own rules,
 * without a window: a few pictures too many double the memory the sheet takes, and further on some graphics chips cannot hold it at all.
 */
class BlockSheetTest {
	/** 340 MB on the graphics chip, with the smaller copies for what is far off. The next step takes twice that. */
	private static final int SIDE = 8192;
	/** Many chips take no larger one. */
	private static final int LARGEST = 16384;
	/** How often the game halves the sheet for what is far off, and so the number that sides have to be whole multiples of. */
	private static final int HALVINGS = 4;
	private static final List<Picture> ALL = new ArrayList<>();

	private record Picture(Identifier name, int width, int height) implements Stitcher.Entry {
		int texels() {
			return this.width * this.height;
		}
	}

	@BeforeAll
	static void gather() throws IOException {
		gather(Path.of("src/main/resources/assets/throughput/textures"), "throughput");
		URL stone = Stitcher.class.getResource("/assets/minecraft/textures/block/stone.png");
		URI jar = URI.create("jar:" + ((JarURLConnection) stone.openConnection()).getJarFileURL());

		try (FileSystem game = FileSystems.newFileSystem(jar, Map.of())) {
			gather(game.getPath("assets/minecraft/textures"), "minecraft");
		}

		assertTrue(ALL.size() > 1500, "only " + ALL.size() + " pictures found");
	}

	private static void gather(Path textures, String space) throws IOException {
		try (Stream<Path> files = Files.walk(textures.resolve("block"))) {
			for (Path f : files.filter(p -> p.toString().endsWith(".png")).toList()) {
				String name = textures.relativize(f).toString().replace('\\', '/').replace(".png", "");
				int w;
				int h;

				try (DataInputStream in = new DataInputStream(Files.newInputStream(f))) {
					in.skipNBytes(16);
					w = in.readInt();
					h = in.readInt();
				}

				Path more = f.resolveSibling(f.getFileName() + ".mcmeta");
				JsonObject moves = Files.exists(more) ? JsonParser.parseString(Files.readString(more)).getAsJsonObject().getAsJsonObject("animation") : null;

				// Of a moving picture one frame lies on the sheet.
				if (moves != null) {
					int least = Math.min(w, h);
					w = moves.has("width") ? moves.get("width").getAsInt() : least;
					h = moves.has("height") ? moves.get("height").getAsInt() : least;
				}

				ALL.add(new Picture(Identifier.fromNamespaceAndPath(space, name), w, h));
			}
		}
	}

	/** The sheet as the game lays it out; {@code smoothing} is its setting for faces seen at a slant, 1 to 4 or 0 for none: the higher, the wider the rim round each picture. */
	private static Stitcher<Picture> laidOut(int smoothing) {
		Stitcher<Picture> out = new Stitcher<>(LARGEST, LARGEST, HALVINGS, smoothing);
		ALL.forEach(out::registerSprite);
		out.stitch();
		return out;
	}

	private static String largest() {
		return ALL.stream().sorted(Comparator.comparingInt(Picture::texels).reversed()).limit(12).map(p -> p.name() + " " + p.width() + "x" + p.height()).collect(Collectors.joining(", "));
	}

	@Test
	void theSheetStaysWithinItsSize() {
		Stitcher<Picture> sheet = laidOut(0);
		assertTrue(sheet.getWidth() <= SIDE && sheet.getHeight() <= SIDE, () -> "all pictures of blocks together take " + sheet.getWidth() + " by " + sheet.getHeight()
				+ " and no longer " + SIDE + " by " + SIDE + ": twice the memory on every player's graphics chip. Ours are "
				+ ALL.stream().filter(p -> p.name().getNamespace().equals("throughput")).mapToLong(Picture::texels).sum() * 100 / SIDE / SIDE
				+ " % of that sheet without their rims. The largest: " + largest());
	}

	/** With every setting there is; the stitcher throws if it does not fit, and then the game does not start. */
	@Test
	void theGameStartsOnEveryChip() {
		for (int wanted = 0; wanted <= 4; wanted++) {
			int smoothing = SheetSize.smoothing(ALL, LARGEST, LARGEST, HALVINGS, wanted);
			assertTrue(smoothing <= wanted && smoothing >= Math.min(wanted, 3), "smoothing " + wanted + " became " + smoothing);
			laidOut(smoothing);
		}
	}

	/** On a chip that takes half as much the rim is narrower than what is set. */
	@Test
	void aSheetTooSmallGetsNarrowerRims() {
		int smoothing = SheetSize.smoothing(ALL, LARGEST, LARGEST / 2, HALVINGS, 4);
		assertTrue(smoothing < 4, "with " + smoothing);
		assertEquals(0, SheetSize.smoothing(ALL, 64, 64, HALVINGS, 0));
		assertEquals(1, SheetSize.smoothing(ALL, 64, 64, HALVINGS, 4));
	}

	/** One picture whose sides are not would keep the game from halving any of them as often as it wants to. */
	@Test
	void sidesAreWholeSixteens() {
		assertEquals(List.of(), ALL.stream().filter(p -> p.name().getNamespace().equals("throughput") && (p.width() % 16 != 0 || p.height() % 16 != 0)).toList());
	}
}
