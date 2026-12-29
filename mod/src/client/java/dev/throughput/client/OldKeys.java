package dev.throughput.client;

import dev.throughput.OldName;
import dev.throughput.Throughput;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.nbt.CompoundTag;

/** The keys a player had set under the mod's first name. */
public final class OldKeys {
	private OldKeys() {
	}

	/** Sets today's keys as the old ones are, unless they are in the file themselves. Returns the old lines as they stand there. */
	public static Map<String, String> take(CompoundTag all) {
		return take(all, "key_key." + OldName.ID + ".", "key_key." + Throughput.MOD_ID + ".");
	}

	static Map<String, String> take(CompoundTag all, String was, String now) {
		Map<String, String> old = new TreeMap<>();

		if (!was.equals(now)) {
			for (String key : List.copyOf(all.keySet())) {
				if (key.startsWith(was)) {
					String value = all.getStringOr(key, "");
					String today = now + key.substring(was.length());
					old.put(key, value);

					if (!all.contains(today)) {
						all.putString(today, value);
					}
				}
			}
		}

		return old;
	}
}
