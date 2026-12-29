package dev.throughput.client;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;

import dev.throughput.nat.ChunkData;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Semaphore;
import org.junit.jupiter.api.Test;

class StaticCacheTest {
	/** Each reading waits until it may, as on a computer that has much to do. */
	private final Semaphore may = new Semaphore(0);
	private final List<SimClient.Statics> read = new ArrayList<>();
	private final StaticCache cache = new StaticCache((SimClient) Proxy.newProxyInstance(SimClient.class.getClassLoader(), new Class<?>[] {SimClient.class}, (self, method, args) -> {
		this.may.acquire();
		SimClient.Statics s = new SimClient.Statics(new ChunkData.Entity[0], new short[1024], new short[1024], null, new ChunkData.Wire[0], new ChunkData.Rail[0], null);
		this.read.add(s);
		return s;
	}));

	@Test
	void whatIsBeingReadAgainIsKnownAsItWas() throws InterruptedException {
		assertNull(this.cache.latest(0, 1, 2), "nobody has looked there yet");
		this.may.release();
		SimClient.Statics first = this.cache.chunk(0, 1, 2);
		assertSame(first, this.cache.latest(0, 1, 2));

		// Changed twice, before it could be read again.
		this.cache.invalidate(0, 32, 64, 33, 64);
		assertNull(this.cache.peek(0, 1, 2), "nothing older than the last event for whoever draws");
		assertSame(first, this.cache.latest(0, 1, 2));
		this.cache.invalidate(0, 40, 70, 40, 70);
		assertSame(first, this.cache.latest(0, 1, 2));
		assertNull(this.cache.latest(0, 0, 2), "the chunk beside it");

		this.may.release(8);
		SimClient.Statics second = this.cache.chunk(0, 1, 2);
		assertNotNull(second);

		for (int i = 0; i < 200 && this.cache.peek(0, 1, 2) == null; i++) {
			Thread.sleep(10);
		}

		assertSame(this.cache.peek(0, 1, 2), this.cache.latest(0, 1, 2));
		assertSame(second, this.cache.latest(0, 1, 2));
	}
}
