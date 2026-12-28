package dev.throughput.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class SaverTest {
	@TempDir
	Path dir;
	private Path core;
	private Path players;
	private final List<Throwable> outcomes = Collections.synchronizedList(new ArrayList<>());
	private final AtomicInteger freed = new AtomicInteger();
	private Saver saver;

	@BeforeEach
	void aGoodSave() {
		this.core = this.dir.resolve("throughput/core.tps");
		this.players = this.dir.resolve("throughput/players.json");
		this.saver = new Saver(this.outcomes::add);
		save("one");
		this.saver.await();
		assertHolds("one");
		assertNull(this.outcomes.getFirst());
	}

	private void save(String what) {
		write(f -> Files.writeString(f, what), f -> Files.writeString(f, what));
	}

	private void write(Saver.Content core, Saver.Content players) {
		this.saver.write(List.of(new Saver.Entry(this.core, core), new Saver.Entry(this.players, players)), this.freed::incrementAndGet);
	}

	/** Both files of the same save, and nothing beside them. */
	private void assertHolds(String what) {
		try (Stream<Path> all = Files.list(this.core.getParent())) {
			assertEquals(what, Files.readString(this.core));
			assertEquals(what, Files.readString(this.players));
			assertEquals(2, all.count());
		} catch (IOException e) {
			throw new AssertionError(e);
		}
	}

	private static void pass(CountDownLatch latch) {
		try {
			latch.await();
		} catch (InterruptedException e) {
			throw new AssertionError(e);
		}
	}

	@Test
	void whatIsOnTheDiskIsWholeAtEveryMoment() throws Exception {
		CountDownLatch half = new CountDownLatch(1);
		CountDownLatch go = new CountDownLatch(1);
		write(f -> Files.writeString(f, "two"), f -> {
			Files.writeString(f, "tw");
			half.countDown();
			pass(go);
			Files.writeString(f, "two");
		});
		// The server has gone on. The core is written, the players only half: a crash now loses nothing.
		half.await();
		assertEquals("one", Files.readString(this.core));
		assertEquals("one", Files.readString(this.players));
		go.countDown();
		this.saver.await();
		assertHolds("two");
	}

	@Test
	void theNextSaveWaitsForTheLast() {
		AtomicInteger busy = new AtomicInteger();
		AtomicInteger most = new AtomicInteger();
		Saver.Content slow = f -> {
			most.accumulateAndGet(busy.incrementAndGet(), Math::max);
			Files.writeString(f, "slow");

			try {
				Thread.sleep(20);
			} catch (InterruptedException e) {
				throw new AssertionError(e);
			}

			busy.decrementAndGet();
		};

		for (int i = 0; i < 5; i++) {
			write(slow, slow);
		}

		save("last");
		this.saver.await();
		assertEquals(1, most.get());
		assertEquals(7, this.outcomes.size());
		assertEquals(7, this.freed.get());
		assertHolds("last");
	}

	@Test
	void leavingWaitsForTheDisk() {
		CountDownLatch go = new CountDownLatch(1);
		write(f -> {
			pass(go);
			Files.writeString(f, "two");
		}, f -> Files.writeString(f, "two"));
		// Not even an interrupt lets the game go before it is done.
		Thread.currentThread().interrupt();
		new Thread(go::countDown).start();
		this.saver.await();
		assertTrue(Thread.interrupted());
		assertHolds("two");
	}

	@Test
	void aFullDiskKeepsTheOldSave() {
		IOException full = new IOException("No space left on device");
		// The core is there already when the players' file finds no room.
		write(f -> Files.writeString(f, "two"), f -> {
			Files.writeString(f, "tw");
			throw full;
		});
		this.saver.await();
		assertSame(full, this.outcomes.getLast());
		assertHolds("one");
		assertEquals(2, this.freed.get());
		// Once there is room it goes on as before.
		save("three");
		this.saver.await();
		assertNull(this.outcomes.getLast());
		assertHolds("three");
	}

	@Test
	void aCrashWhileWritingKeepsTheOldSave() {
		for (Throwable crash : new Throwable[] {new OutOfMemoryError("test"), new IllegalStateException("test")}) {
			write(f -> {
				Files.writeString(f, "tw");
				SaverTest.<RuntimeException>sneak(crash);
			}, f -> Files.writeString(f, "two"));
			this.saver.await();
			assertSame(crash, this.outcomes.getLast());
			assertHolds("one");
		}

		assertEquals(3, this.freed.get());
	}

	@Test
	void whatACrashOfTheGameLeftBehindIsNoHindrance() throws Exception {
		Files.writeString(this.core.resolveSibling("core.tps.tmp"), "half of something much longer");
		save("two");
		this.saver.await();
		assertHolds("two");
	}

	@SuppressWarnings("unchecked")
	private static <T extends Throwable> void sneak(Throwable t) throws T {
		throw (T) t;
	}
}
