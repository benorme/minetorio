package dev.throughput.client.render;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Marks;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import dev.throughput.world.Volume;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import org.jspecify.annotations.Nullable;

/**
 * Lays out what machines show in the Alt view, as {@code marks.vsh} takes it. The
 * unit is half a machine's icon, counted from the middle of it, up and to the right.
 */
final class AltMarks {
	private static final int INTS = 17;
	/** What the shader makes of a quad. */
	private static final int SPOT = 0;
	private static final int PICTURE = 1;
	private static final int LETTER = 2;
	private static final int ARROW = 3;
	private static final int DIAMOND = 4;
	private static final int STRIKE = 5;
	private static final int PLATE = 6;
	/** What an arrow does at its end. */
	private static final float INTO = 0.25f;
	private static final float OUT_OF = 0.5f;

	private static final int BLACK = 0xA8000000;
	private static final int PLAIN = 0xFFFFFFFF;
	/** As the screens have them. */
	private static final int AMBER = 0xFFE0A030;
	private static final int TEXT = 0xFFE8E4D8;
	/** Of better quality: neither the shape nor the colour of the bars by which icons tell a fast belt from a slow one. */
	private static final int VIOLET = 0xFFC9A0FF;
	private static final int UNDER_VIOLET = 0xFF2A2433;
	/** What flows. */
	private static final int BLUE = 0xFF7FB8E6;
	private static final int RED = 0xE0D03A30;
	/** Over what is switched off. */
	private static final int DIM = 0x90000000;
	/** Blocks an arm stands high with all that moves. */
	private static final double ARM = 3;
	/** How far a spot fades out beyond what is on it. */
	private static final float SOFT = 0.55f;
	/** A picture named in a text, as {@code [item=iron-plate]}. */
	private static final Pattern TAG = Pattern.compile("\\[([a-z-]+)=([^],]*)[^]]*]");
	private static final String[] OPS = {"*", "/", "+", "-", "%", "^", "<<", ">>", "AND", "OR", "XOR"};
	/** The font has signs for "at least" and "at most" where the old one of the PC had them. */
	private static final String[] CMPS = {"<", ">", "=", "\u00F2", "\u00F3", "!="};
	private static final String[] SELECTS = {"MAX", "MIN", "#", "ANY", "STACK", "LOAD", "QUAL", "TIME"};

	private int[] ints = new int[INTS * 256];
	private int count;
	private Protos protos;
	private double cornerX;
	private double cornerZ;
	/** Of the machine being laid out: where it is, how far it reaches to the eye, and blocks to a unit. */
	private float x;
	private float y;
	private float z;
	private float reach;
	private float unit;

	void begin(Protos protos, double cornerX, double cornerZ) {
		this.protos = protos;
		this.cornerX = cornerX;
		this.cornerZ = cornerZ;
		this.count = 0;
	}

	int count() {
		return this.count;
	}

	int[] ints() {
		return this.ints;
	}

	// ---- one machine ----

	void entity(Marks.Entity e) {
		Protos.EntityProto p = this.protos.entity(e.proto());

		if (p == null) {
			return;
		}

		ChunkData.Entity body = new ChunkData.Entity(e.id(), e.proto(), e.x(), e.z(), e.dir(), e.quality(), 0);
		double w = Scale.block(body.width(p));
		double d = Scale.block(body.depth(p));
		// What swings above an arm's foot is no part of its body.
		double top = p.is(Layout.PF_ARM) ? ARM : Math.max(0.5, Volume.of(p).top());
		boolean carriage = p.entityClass() == Layout.CLASS_STOCK;
		this.x = (float) (Scale.blocks(e.x() / 256.0) - this.cornerX);
		this.z = (float) (Scale.blocks(e.z() / 256.0) - this.cornerZ);
		this.y = (float) (carriage ? 3 : 0.25 + 0.6 * top);
		this.reach = (float) Math.sqrt(w * w + d * d + top * top) / 2 + 0.5f;
		this.unit = 0.575f * (float) Math.pow(Math.min(w, d) / Scale.BLOCKS_PER_TILE, 0.67);

		List<Marks.Mark> main = new ArrayList<>();
		List<Marks.Mark> modules = new ArrayList<>();
		List<Marks.Mark> joints = new ArrayList<>();
		Marks.Mark[] parts = new Marks.Mark[Layout.MARK_SAYS + 1];
		int results = 0;

		for (Marks.Mark m : e.marks()) {
			switch (m.place()) {
			case Layout.MARK_MODULE -> modules.add(m);
			case Layout.MARK_JOINT -> joints.add(m);
			case Layout.MARK_MAKES, Layout.MARK_FILTER, Layout.MARK_HOLDS, Layout.MARK_ASKS, Layout.MARK_AMMO -> main.add(m);
			case Layout.MARK_RESULT -> {
				main.add(m);
				results++;
			}
			default -> parts[m.place()] = m;
			}
		}

		float low = 0;

		if (parts[Layout.MARK_SIGN] != null) {
			low = combinator(parts, main);
		} else if (parts[Layout.MARK_SIDE_IN] != null || parts[Layout.MARK_SIDE_OUT] != null) {
			splitter(e, parts, main);
		} else if (!main.isEmpty()) {
			low = cluster(main, 0, 0, main.getFirst().place() == Layout.MARK_FILTER && p.is(Layout.PF_ARM) ? 0.8f : 1);
		}

		if (parts[Layout.MARK_CARRIES] != null) {
			// An arm carries against the way it faces.
			way(e.dir() + 8 & 15, 0, main.isEmpty() ? 0 : low - 0.7f, 0.5f, 0);
		} else if (parts[Layout.MARK_WAY_IN] != null) {
			way(e.dir(), INTO, 0, 0.8f, 0);
		} else if (parts[Layout.MARK_WAY_OUT] != null) {
			way(e.dir(), OUT_OF, 0, 0.8f, 0);
		}

		if (!modules.isEmpty()) {
			modules(modules, main.isEmpty() ? 0 : low - 0.62f, main.isEmpty() ? 0.62f : 0.42f);
		}

		if (parts[Layout.MARK_SAYS] != null) {
			says(parts[Layout.MARK_SAYS].text(), main.isEmpty() ? 0 : low - 0.6f);
		}

		if (steps(e.quality()) > 0 && !main.isEmpty()) {
			// Its own, beside what it makes.
			spot(-1.75f, -0.8f, 0.4f, 0.25f, 0.35f, 0.7f);
			quality(e.quality(), -2.25f, -1.1f, 0.7f);
		}

		joints.forEach(m -> joint(m, w, d));
	}

	/** On the edge where a pipe joins: what flows there, and which way. Its own machine may hide it, or nobody could tell on which side it is. */
	private void joint(Marks.Mark m, double w, double d) {
		float x = this.x;
		float y = this.y;
		float z = this.z;
		float reach = this.reach;
		float unit = this.unit;
		int way = m.id() >> 24 & 3;
		int fluid = m.id() & 0xFFFF;
		this.x += (float) (Scale.blocks((m.id() >> 16 & 15) + 0.5 + (way == 1 ? 0.5 : way == 3 ? -0.5 : 0)) - w / 2);
		this.z += (float) (Scale.blocks((m.id() >> 20 & 15) + 0.5 + (way == 2 ? 0.5 : way == 0 ? -0.5 : 0)) - d / 2);
		this.y = 1.2f;
		this.reach = 0.8f;
		this.unit = 0.45f;
		boolean both = (m.flags() & Layout.MARK_TAKES) != 0 && (m.flags() & Layout.MARK_GIVES) != 0;
		float low = fluid == 0xFFFF ? 0 : -0.62f;

		if (fluid != 0xFFFF) {
			spot(0, 0.45f, 0.45f, 0.45f, SOFT * 0.8f, 0.6f);
			fluid(fluid, 0, 0.45f, 0.6f);
		}

		if ((m.flags() & Layout.MARK_TAKES) != 0) {
			way(way * 4 + 8 & 15, 0, both ? -0.45f : 0, low, 0.42f, BLUE);
		}

		if ((m.flags() & Layout.MARK_GIVES) != 0) {
			way(way * 4, 0, both ? 0.45f : 0, low, 0.42f, BLUE);
		}

		this.x = x;
		this.y = y;
		this.z = z;
		this.reach = reach;
		this.unit = unit;
	}

	/** Pictures in the middle, as large as there is room for; how low they reach. */
	private float cluster(List<Marks.Mark> marks, float x, float y, float scale) {
		int n = marks.size();
		int wide = n <= 1 ? 1 : n <= 4 ? 2 : 3;
		int rows = (n + wide - 1) / wide;
		float half = scale * (n == 1 ? 1 : n == 2 ? 0.72f : n <= 4 ? 0.6f : 0.46f);
		float step = half * 2.1f;
		spot(x, y, (wide - 1) * step / 2 + half * 0.8f, (rows - 1) * step / 2 + half * 0.8f, SOFT * scale, half);

		for (int i = 0; i < n; i++) {
			int row = i / wide;
			int inRow = Math.min(wide, n - row * wide);
			icon(marks.get(i), x + (i % wide - (inRow - 1) / 2f) * step, y + ((rows - 1) / 2f - row) * step, half);
		}

		return y - (rows - 1) * step / 2 - half;
	}

	private void modules(List<Marks.Mark> marks, float y, float half) {
		int wide = marks.size() <= 4 ? 4 : (marks.size() + 1) / 2;
		float step = half * 2.15f;
		int rows = (marks.size() + wide - 1) / wide;
		int longest = Math.min(wide, marks.size());
		spot(0, y - (rows - 1) * step / 2, (longest - 1) * step / 2 + half * 0.8f, (rows - 1) * step / 2 + half * 0.8f, SOFT * 0.7f, half);

		for (int i = 0; i < marks.size(); i++) {
			int row = i / wide;
			int inRow = Math.min(wide, marks.size() - row * wide);
			icon(marks.get(i), (i % wide - (inRow - 1) / 2f) * step, y - row * step, half);
		}
	}

	/** Above what it reckons with, below what it puts out. */
	private float combinator(Marks.Mark[] parts, List<Marks.Mark> results) {
		Marks.Mark first = parts[Layout.MARK_FIRST];
		Marks.Mark second = parts[Layout.MARK_SECOND];
		float half = 0.55f;
		float up = results.isEmpty() ? 0 : 0.65f;
		spot(0, up, first == null && second == null ? 0.9f : 1.6f, 0.45f, SOFT * 0.8f, half);

		if (first != null) {
			icon(first, -1.35f, up, half);
		}

		if (second != null) {
			icon(second, 1.35f, up, half);
		}

		int sign = parts[Layout.MARK_SIGN].id();
		String s = sign >= Layout.SIGN_SWITCH ? sign == Layout.SIGN_SWITCH ? "OFF" : "ON" : sign >= Layout.SIGN_SELECT ? SELECTS[sign - Layout.SIGN_SELECT]
				: sign >= Layout.SIGN_CMP ? CMPS[sign - Layout.SIGN_CMP] : OPS[sign];
		letters(s, 0, up, s.length() > 2 ? 0.34f : 0.5f, AMBER);
		return results.isEmpty() ? up - half : cluster(results, 0, -0.6f, results.size() == 1 ? 0.6f : 0.75f);
	}

	/** An arrow on each side that comes first, and what it sorts out over the side that goes to. */
	private void splitter(Marks.Entity e, Marks.Mark[] parts, List<Marks.Mark> filter) {
		float x = this.x;
		float z = this.z;
		double turn = e.dir() * Math.PI / 8;
		float aheadX = (float) Math.sin(turn);
		float aheadZ = (float) -Math.cos(turn);

		for (int end = 0; end < 2; end++) {
			Marks.Mark side = parts[end == 0 ? Layout.MARK_SIDE_IN : Layout.MARK_SIDE_OUT];

			if (side == null) {
				continue;
			}

			// Left of the way it runs is a quarter turn back.
			float over = side.id() == 0 ? -1 : 1;
			float along = end == 0 ? -0.7f : 0.7f;
			this.x = x - aheadZ * over + aheadX * along;
			this.z = z + aheadX * over + aheadZ * along;

			if (end == 1 && !filter.isEmpty()) {
				cluster(filter, 0, 0, 0.7f);
			} else {
				way(e.dir(), 0, 0, 0.55f, AMBER);
			}
		}

		this.x = x;
		this.z = z;

		if (parts[Layout.MARK_SIDE_OUT] == null && !filter.isEmpty()) {
			cluster(filter, 0, 0, 0.7f);
		}
	}

	private void way(int dir, float end, float y, float half, int color) {
		way(dir, end, 0, y, half, color);
	}

	private void way(int dir, float end, float x, float y, float half, int color) {
		spot(x, y, half * 0.75f, half * 0.75f, SOFT * 0.7f, half);
		put(x, y, half, half, 0, 0, 1, 1, ARROW, dir + end, half, color == 0 ? AMBER : color);
	}

	/** One line, with the pictures its tags name. */
	private void says(String text, float y) {
		List<Object> run = new ArrayList<>();
		Matcher m = TAG.matcher(text);
		int from = 0;

		while (m.find()) {
			run.add(text.substring(from, m.start()));
			run.add(ItemIcons.byName(m.group(2)));
			from = m.end();
		}

		run.add(text.substring(from));
		float half = 0.4f;
		float wide = 0;

		for (Object o : run) {
			wide += o instanceof String s ? width(s, half) : half * 2.2f;
		}

		spot(0, y, wide / 2, half * 0.7f, SOFT * 0.7f, half);
		float x = -wide / 2;

		for (Object o : run) {
			if (o instanceof String s) {
				x = letters(s, x + width(s, half) / 2, y, half, TEXT);
			} else {
				sprite((TextureAtlasSprite) o, x + half * 1.1f, y, half, PLAIN);
				x += half * 2.2f;
			}
		}
	}

	// ---- one picture ----

	/** How far above the ordinary. */
	private int steps(int quality) {
		return quality < 0 || quality == this.protos.baseQuality || quality >= this.protos.qualities.size() ? 0
				: Math.clamp(this.protos.qualities.get(quality).level(), 1, 5);
	}

	/** A diamond for each step, up to three in a row, from the lower left corner of a picture. */
	private void quality(int quality, float x, float y, float half) {
		float px = half / 8;

		for (int part = 0; part < 2; part++) {
			float size = (part == 0 ? 2.7f : 1.7f) * px;

			for (int i = 0; i < steps(quality); i++) {
				put(x + (2.4f + i % 3 * 3.4f) * px, y + (2.2f + i / 3 * 3.4f) * px, size, size, 0, 0, 1, 1, DIAMOND, 0, half, part == 0 ? UNDER_VIOLET : VIOLET);
			}
		}
	}

	private void icon(Marks.Mark m, float x, float y, float half) {
		int quality = m.quality();
		boolean off = m.leave() && m.place() == Layout.MARK_HOLDS;

		switch (m.kind()) {
		case Layout.MARK_ITEM -> item(m.id(), x, y, half);
		case Layout.MARK_FLUID -> fluid(m.id(), x, y, half);
		case Layout.MARK_RECIPE -> recipe(m.id(), x, y, half);
		case Layout.MARK_RESOURCE -> {
			Protos.ResourceProto r = m.id() < this.protos.resources.size() ? this.protos.resources.get(m.id()) : null;

			if (r != null && this.protos.item(r.item()) != null) {
				item(r.item(), x, y, half);
			} else if (r != null) {
				named(r.name(), x, y, half);
			}
		}
		case Layout.MARK_SIGNAL -> {
			signal(this.protos.signal(m.id()), x, y, half, off);
			quality = this.protos.signalQuality(m.id());
		}
		case Layout.MARK_CHUNK -> this.protos.signals.stream().filter(s -> s.kind() == Protos.SignalKind.CHUNK && s.index() == m.id()).findFirst()
				.ifPresent(s -> named(s.name(), x, y, half));
		case Layout.MARK_NUMBER -> letters(number(m.id()), x, y, half * 0.6f, TEXT);
		default -> {
		}
		}

		quality(quality, x - half, y - half, half);

		if (m.leave() && !off) {
			put(x, y, half, half, 0, 0, 1, 1, STRIKE, 0, half, RED);
		}
	}

	private static String number(int n) {
		long a = Math.abs((long) n);
		return a < 10_000 ? Integer.toString(n) : a < 10_000_000 ? n / 1000 + "k" : n / 1_000_000 + "M";
	}

	private void item(int id, float x, float y, float half) {
		if (this.protos.item(id) != null) {
			named(this.protos.item(id).name(), x, y, half);
		}
	}

	private void fluid(int id, float x, float y, float half) {
		if (id < this.protos.fluids.size()) {
			named(this.protos.fluids.get(id).name(), x, y, half);
		}
	}

	/** What comes out of it first, as on the screens. */
	private void recipe(int id, float x, float y, float half) {
		if (id >= this.protos.recipes.size()) {
			return;
		}

		Protos.RecipeProto r = this.protos.recipes.get(id);

		if (r.out().isEmpty()) {
			named(r.name(), x, y, half);
		} else if (r.out().getFirst().fluid()) {
			fluid(r.out().getFirst().id(), x, y, half);
		} else {
			item(r.out().getFirst().id(), x, y, half);
		}
	}

	private void signal(Protos.@Nullable SignalProto s, float x, float y, float half, boolean off) {
		if (s == null) {
			return;
		}

		switch (s.kind()) {
		case ITEM -> item(s.index(), x, y, half);
		case FLUID -> fluid(s.index(), x, y, half);
		case RECIPE -> recipe(s.index(), x, y, half);
		case ENTITY, CHUNK -> named(s.name(), x, y, half);
		case VIRTUAL -> {
			switch (s.special()) {
			case 1 -> plate("EACH", AMBER, 0xFF4A3A18, x, y, half);
			case 2 -> plate("ANY", 0xFF9FC46A, 0xFF28361A, x, y, half);
			case 3 -> plate("ALL", 0xFFE07A6A, 0xFF401C18, x, y, half);
			default -> plate(s.colour() >= 0 ? "" : initials(s.name().replaceFirst("^signal[-_]", "")), TEXT, s.colour() >= 0 ? 0xFF000000 | s.colour() : 0xFF39424A, x,
					y, half);
			}
		}
		case LOCATION, QUALITY -> plate(initials(s.name()), TEXT, 0xFF45394A, x, y, half);
		}

		if (off) {
			put(x, y, half, half, 0, 0, 1, 1, PLATE, 0, half, DIM);
		}
	}

	private static String initials(String name) {
		String[] words = name.split("[-_ ]+");
		return (words[0].isEmpty() ? "?" : words[0].substring(0, 1) + (words.length > 1 && !words[1].isEmpty() ? words[1].substring(0, 1) : ""))
				.toUpperCase(Locale.ROOT);
	}

	private void named(String name, float x, float y, float half) {
		if (ItemIcons.missing(name)) {
			plate(initials(name), TEXT, 0xFF3A4644, x, y, half);
		} else {
			sprite(ItemIcons.byName(name), x, y, half, PLAIN);
		}
	}

	private void plate(String s, int color, int back, float x, float y, float half) {
		put(x, y, half * 0.88f, half * 0.88f, 0, 0, 1, 1, PLATE, 0, half, back);
		letters(s, x, y, half * (s.length() > 2 ? 0.36f : 0.6f), color);
	}

	private void sprite(TextureAtlasSprite s, float x, float y, float half, int color) {
		put(x, y, half, half, s.getU0(), s.getV0(), s.getU1(), s.getV1(), PICTURE, 0, half, color);
	}

	/** Behind all of a cluster; {@code by} is half the size of a picture on it, with which it fades. */
	private void spot(float x, float y, float halfX, float halfY, float soft, float by) {
		put(x, y, halfX + soft, halfY + soft, halfX, halfY, 0, 0, SPOT, 0, by, BLACK);
	}

	/** The letter of the game's font as its picture has it, which is the old one of the PC. */
	private static int cell(char c) {
		return c < 0x7F || c == '\u00F2' || c == '\u00F3' ? c : '?';
	}

	private static float width(char c, float half) {
		// Letters are eight pixels high with the room below them, and as wide as the game says.
		return (c > 0x7F ? 7 : Minecraft.getInstance().font.width(String.valueOf(c))) / 4f * half;
	}

	private static float width(String s, float half) {
		float all = 0;

		for (int i = 0; i < s.length(); i++) {
			all += width(s.charAt(i), half);
		}

		return all;
	}

	/** About a middle; where the line ends. */
	private float letters(String s, float x, float y, float half, int color) {
		float at = x - width(s, half) / 2;

		for (int i = 0; i < s.length(); i++) {
			int c = cell(s.charAt(i));

			if (c > ' ') {
				float u = (c & 15) / 16f;
				float v = (c >> 4) / 16f;
				put(at + half, y - half * 0.12f, half, half, u, v, u + 1 / 16f, v + 1 / 16f, LETTER, 0, half * 1.4f, color);
			}

			at += width(s.charAt(i), half);
		}

		return at;
	}

	private void put(float ox, float oy, float hx, float hy, float u0, float v0, float u1, float v1, int kind, float turn, float by, int color) {
		int o = this.count++ * INTS;

		if (o + INTS > this.ints.length) {
			this.ints = Arrays.copyOf(this.ints, this.ints.length * 2);
		}

		float[] all = {this.x, this.y, this.z, this.reach, ox, oy, hx, hy, u0, v0, u1, v1, this.unit, kind, turn, by};

		for (int i = 0; i < all.length; i++) {
			this.ints[o + i] = Float.floatToRawIntBits(all[i]);
		}

		// Red first, as the chip reads bytes.
		this.ints[o + 16] = color & 0xFF00FF00 | (color & 0xFF) << 16 | color >> 16 & 0xFF;
	}
}
