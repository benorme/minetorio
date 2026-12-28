package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.google.gson.JsonParser;
import net.minecraft.core.Direction;
import org.junit.jupiter.api.Test;

class VolumeTest {
	private static ModelBox box(String json, int pixels) {
		return ModelBox.read(JsonParser.parseString(json).getAsJsonObject(),
				ModelBox.unit(JsonParser.parseString("{\"pixels_per_block\":" + pixels + "}").getAsJsonObject()));
	}

	@Test
	void finerModelsFillTheSameBlocks() {
		Volume v = new Volume(2, 1);
		v.add(box("{\"from\":[0,0,0],\"to\":[32,48,32]}", 32));
		assertEquals(0x24, v.at(0, 0));
		assertEquals(0, v.at(1, 0));
	}

	/** A post three tiles tall laid on its side, west to east. */
	@Test
	void aTurnedBoxFillsWhereItLies() {
		Volume v = new Volume(3, 1);
		v.add(box("{\"from\":[0,0,0],\"to\":[16,48,16],\"rotation\":{\"axis\":[0,0,1],\"angle\":-90,\"origin\":[0,0,0]}}", 16).fitted(1, 0, 0));
		assertEquals(0, v.at(0, 0), "below the ground");
		v.add(box("{\"from\":[0,0,0],\"to\":[16,48,16],\"rotation\":{\"axis\":[0,0,1],\"angle\":-90,\"origin\":[8,8,8]}}", 16));

		for (int x = 0; x < 3; x++) {
			assertEquals(4, v.at(x, 0), "tile " + x);
		}
	}

	/** A brace at 45 degrees must not fill the corner above it. */
	@Test
	void aBraceLeavesTheAirAboveItFree() {
		Volume v = new Volume(3, 1);
		v.add(box("{\"from\":[0,0,4],\"to\":[4,66,12],\"rotation\":{\"axis\":[0,0,1],\"angle\":-45,\"origin\":[0,0,8]}}", 16));
		assertEquals(0, v.at(0, 0) >> 8, "nothing two blocks above its foot");
		assertEquals(0, v.at(2, 0) & 15, "nothing under its top");
		assertEquals(4, v.at(2, 0) >> 4 & 15);
	}

	@Test
	void turnedFacesTakeTheNearestDirection() {
		assertEquals(Direction.UP, ModelBox.nearest(0.5f, 0.6f, 0));
		assertEquals(Direction.NORTH, ModelBox.nearest(0.7f, 0, -0.7f));
		assertEquals(Direction.WEST, ModelBox.nearest(-0.9f, 0.1f, 0.2f));
	}
}
