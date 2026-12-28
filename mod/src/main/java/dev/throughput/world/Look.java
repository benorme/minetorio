package dev.throughput.world;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.Throughput;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import net.minecraft.resources.Identifier;
import net.minecraft.util.StringRepresentable;
import net.minecraft.world.level.material.MapColor;

/**
 * Colour of a machine for whoever only sees blocks: maps, and distant terrain, which takes it
 * from {@link #sprite}. The tones, and which of them each model has, are the art build's: it
 * measures what the models show from above ({@code art/tones.py}). Darkest first.
 */
public enum Look implements StringRepresentable {
	L00, L01, L02, L03, L04, L05, L06, L07, L08, L09, L10, L11,
	L12, L13, L14, L15, L16, L17, L18, L19, L20, L21, L22, L23,
	L24, L25, L26, L27, L28, L29, L30, L31, L32, L33, L34, L35,
	L36, L37, L38, L39, L40, L41, L42, L43, L44, L45, L46, L47;

	private final int tone;
	public final MapColor map;
	/** A plain square of the tone. */
	public final Identifier sprite;

	Look() {
		JsonArray tones = Table.JSON.getAsJsonArray("tones");
		this.tone = Integer.parseInt(tones.get(ordinal()).getAsString(), 16);
		this.map = mapColor(this.tone);
		this.sprite = Identifier.fromNamespaceAndPath(Throughput.MOD_ID, String.format(Locale.ROOT, "block/tone/%02d", ordinal()));
	}

	/** Apart, for the names above are made before anything of this class. */
	private static final class Table {
		private static final JsonObject JSON = read();

		private static JsonObject read() {
			try (InputStream in = Look.class.getResourceAsStream("/assets/" + Throughput.MOD_ID + "/tones.json")) {
				return JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject();
			} catch (IOException e) {
				throw new UncheckedIOException(e);
			}
		}
	}

	/** Red, green and blue. */
	public int tone() {
		return this.tone;
	}

	private static int distance(int a, int b) {
		int dr = (a >> 16 & 255) - (b >> 16 & 255);
		int dg = (a >> 8 & 255) - (b >> 8 & 255);
		int db = (a & 255) - (b & 255);
		return 2 * dr * dr + 4 * dg * dg + 3 * db * db;
	}

	private static MapColor mapColor(int tone) {
		MapColor best = MapColor.STONE;

		// Zero is "nothing here"; ids end where byId starts returning that.
		for (int id = 1; id < 64; id++) {
			MapColor c = MapColor.byId(id);

			if (c != MapColor.NONE && distance(c.col, tone) < distance(best.col, tone)) {
				best = c;
			}
		}

		return best;
	}

	private static Look nearest(int rgb) {
		Look best = values()[0];

		for (Look l : values()) {
			best = distance(l.tone, rgb) < distance(best.tone, rgb) ? l : best;
		}

		return best;
	}

	/** Of a model, by its name. */
	static Look of(String model) {
		JsonObject own = Table.JSON.getAsJsonObject("models");
		return own.has(model) ? values()[own.get(model).getAsInt()] : plain();
	}

	/** Of a floor, whichever it is. */
	public static Look floor() {
		return nearest(0x605F58);
	}

	/** For things without a model. */
	public static Look plain() {
		return nearest(0x4F514F);
	}

	@Override
	public String getSerializedName() {
		return name().toLowerCase(Locale.ROOT);
	}
}
