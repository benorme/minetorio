package dev.throughput.nat;

import java.nio.BufferUnderflowException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.BiConsumer;
import java.util.function.Function;

/** Reads and writes the core's own encoding: little-endian, lists and strings after a u32 length. */
public final class Bytes {
	private Bytes() {
	}

	/** Throws {@link BufferUnderflowException} past the end. */
	public static final class In {
		private final ByteBuffer b;

		public In(byte[] bytes) {
			this.b = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
		}

		public int u8() {
			return Byte.toUnsignedInt(this.b.get());
		}

		public boolean bool() {
			return this.b.get() != 0;
		}

		public int u16() {
			return Short.toUnsignedInt(this.b.getShort());
		}

		/** A u16 id, -1 for none. */
		public int id16() {
			int id = u16();
			return id == 0xFFFF ? -1 : id;
		}

		/** An i32, or a u32 with all ones for none, which reads as -1. */
		public int i32() {
			return this.b.getInt();
		}

		public long i64() {
			return this.b.getLong();
		}

		/** Of a list or string, whose entries take a byte or more each. */
		private int length() {
			int n = this.b.getInt();

			if (n < 0 || n > this.b.remaining()) {
				throw new BufferUnderflowException();
			}

			return n;
		}

		public String string() {
			byte[] s = new byte[length()];
			this.b.get(s);
			return new String(s, StandardCharsets.UTF_8);
		}

		/** Mutable, so that an editor may change it. */
		public <T> List<T> list(Function<In, T> one) {
			int n = length();
			List<T> out = new ArrayList<>(n);

			for (int i = 0; i < n; i++) {
				out.add(one.apply(this));
			}

			return out;
		}

		public int left() {
			return this.b.remaining();
		}
	}

	public static final class Out {
		private byte[] buf = new byte[64];
		private int n;

		private Out raw(long v, int size) {
			if (this.n + size > this.buf.length) {
				this.buf = Arrays.copyOf(this.buf, Math.max(this.buf.length * 2, this.n + size));
			}

			for (int i = 0; i < size; i++) {
				this.buf[this.n++] = (byte) (v >> 8 * i);
			}

			return this;
		}

		public Out u8(int v) {
			return raw(v, 1);
		}

		public Out bool(boolean v) {
			return raw(v ? 1 : 0, 1);
		}

		public Out u16(int v) {
			return raw(v, 2);
		}

		public Out i32(int v) {
			return raw(v, 4);
		}

		public Out i64(long v) {
			return raw(v, 8);
		}

		public Out string(String s) {
			byte[] utf = s.getBytes(StandardCharsets.UTF_8);
			i32(utf.length);

			for (byte c : utf) {
				u8(c);
			}

			return this;
		}

		public <T> Out list(List<T> list, BiConsumer<T, Out> one) {
			i32(list.size());
			list.forEach(t -> one.accept(t, this));
			return this;
		}

		public byte[] done() {
			return Arrays.copyOf(this.buf, this.n);
		}
	}
}
