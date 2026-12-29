package dev.throughput.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.Map;
import net.minecraft.nbt.CompoundTag;
import org.junit.jupiter.api.Test;

class OldKeysTest {
	@Test
	void keysSetUnderTheOldNameAreTodays() {
		CompoundTag all = new CompoundTag();
		all.putString("key_key.attack", "key.mouse.left");
		all.putString("key_key.oldest.hands", "key.keyboard.j");
		all.putString("key_key.oldest.map", "key.keyboard.n");
		all.putString("key_key.newest.map", "key.keyboard.o");
		Map<String, String> old = OldKeys.take(all, "key_key.oldest.", "key_key.newest.");
		assertEquals(Map.of("key_key.oldest.hands", "key.keyboard.j", "key_key.oldest.map", "key.keyboard.n"), old);
		assertEquals("key.keyboard.j", all.getStringOr("key_key.newest.hands", ""));
		// This one has been set since.
		assertEquals("key.keyboard.o", all.getStringOr("key_key.newest.map", ""));
		assertEquals("key.mouse.left", all.getStringOr("key_key.attack", ""));
		assertEquals(5, all.keySet().size());
	}

	@Test
	void whereTheNameIsTheSameNothingIsDone() {
		CompoundTag all = new CompoundTag();
		all.putString("key_key.oldest.hands", "key.keyboard.j");
		assertEquals(Map.of(), OldKeys.take(all, "key_key.oldest.", "key_key.oldest."));
		assertFalse(all.contains("key_key.newest.hands"));
	}
}
