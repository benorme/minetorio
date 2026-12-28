package dev.throughput.client.saves;

import dev.throughput.world.WorldKind;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import net.minecraft.client.Minecraft;
import net.minecraft.network.chat.Component;
import net.minecraft.world.level.storage.LevelSummary;

/** What a list says of the kind of a world. */
public final class Kinds {
	private static final DateTimeFormatter DAY = DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM);
	private static final int SAVE = 0xFFD9A441;
	private static final int FLAT = 0xFFC08A5A;
	private static final int FIELDS = 0xFF7FB2D9;
	private static final int PLAIN = 0xFF7DB358;

	private Kinds() {
	}

	/** The year only where it is another than this one. */
	private static String text(long millis, String skeleton) {
		ZonedDateTime at = Instant.ofEpochMilli(millis).atZone(ZoneId.systemDefault());

		if (at.getYear() == ZonedDateTime.now().getYear()) {
			try {
				return DateTimeFormatter.ofLocalizedPattern(skeleton).format(at);
			} catch (DateTimeException e) {
				// Not every language says how it writes that.
			}
		}

		return DAY.format(at);
	}

	public static String day(long millis) {
		return text(millis, "MMMd");
	}

	/** With the time of day, unless it is long ago. */
	public static String time(long millis) {
		return text(millis, "MMMdjm");
	}

	public static WorldKind of(LevelSummary summary) {
		return WorldKind.read(Minecraft.getInstance().getLevelSource().getLevelPath(summary.getLevelId()));
	}

	public static Component before(LevelSummary summary, Component info) {
		return Component.empty().append(name(of(summary))).append(Component.literal(" - ").withColor(0xFF606060)).append(info);
	}

	static Component name(WorldKind kind) {
		return switch (kind.kind()) {
		case SAVE -> Component.translatable("throughput.kind.list.save", kind.save(), day(kind.played())).withColor(SAVE);
		case FLAT -> Component.translatable("throughput.kind.list.flat").withColor(FLAT);
		case FIELDS -> Component.translatable("throughput.kind.list.fields").withColor(FIELDS);
		case PLAIN -> Component.translatable("throughput.kind.list.plain").withColor(PLAIN);
		};
	}
}
