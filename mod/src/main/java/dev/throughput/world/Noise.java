package dev.throughput.world;

import java.util.Arrays;

/** Randomness that depends on nothing but the place, so that ground comes out the same whoever lays it and when. */
final class Noise {
	private static final int STEPS = 256;
	/** Smooth noise gathers about its middle; this spreads it out evenly, so that a share of a mix is that share of the ground. */
	private static final float[] EVEN = even();

	private Noise() {
	}

	static int hash(int x, int z, int seed) {
		int h = x * 0x27D4EB2D ^ z * 0x165667B1 ^ seed * 0x9E3779B1;
		h = (h ^ h >>> 15) * 0x85EBCA6B;
		h = (h ^ h >>> 13) * 0xC2B2AE35;
		return h ^ h >>> 16;
	}

	/** From 0 up to 1. */
	static float at(int x, int z, int seed) {
		return (hash(x, z, seed) >>> 8) * 0x1p-24f;
	}

	/** From 0 up to 1, changing smoothly over {@code size} blocks. */
	static float smooth(float x, float z, float size, int seed) {
		float fx = x / size;
		float fz = z / size;
		int ix = floor(fx);
		int iz = floor(fz);
		float u = ease(fx - ix);
		float v = ease(fz - iz);
		float a = at(ix, iz, seed);
		float b = at(ix + 1, iz, seed);
		float c = at(ix, iz + 1, seed);
		float d = at(ix + 1, iz + 1, seed);
		float ab = a + (b - a) * u;
		return ab + (c + (d - c) * u - ab) * v;
	}

	/** As {@link #smooth}, but every value is as common as any other. */
	static float patch(float x, float z, float size, int seed) {
		return EVEN[(int) (smooth(x, z, size, seed) * STEPS)];
	}

	private static float[] even() {
		float[] samples = new float[1 << 16];

		for (int i = 0; i < samples.length; i++) {
			samples[i] = smooth((i & 255) * 0.37f, (i >> 8) * 0.37f, 1, 1);
		}

		Arrays.sort(samples);
		float[] out = new float[STEPS];

		for (int i = 0, n = 0; i < STEPS; i++) {
			while (n < samples.length && samples[n] < (i + 0.5f) / STEPS) {
				n++;
			}

			out[i] = Math.min(n / (float) samples.length, 0.9999f);
		}

		return out;
	}

	private static int floor(float v) {
		int i = (int) v;
		return v < i ? i - 1 : i;
	}

	private static float ease(float t) {
		return t * t * (3 - 2 * t);
	}
}
