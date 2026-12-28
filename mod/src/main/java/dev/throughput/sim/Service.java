package dev.throughput.sim;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.Reader;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Properties;
import java.util.Set;
import java.util.function.UnaryOperator;
import org.jspecify.annotations.Nullable;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Lets a program on this computer ask a running factory about its statistics: {@code GET /statistics?kind=items&span=1h} is answered
 * with JSON. Off unless a setting gives it a port. It hears only this computer, answers questions and does nothing else: there is no
 * request that changes anything, runs a command, names a file or tells of a player. One question at a time, on a thread of its own.
 */
public final class Service implements AutoCloseable {
	private static final Logger LOG = LoggerFactory.getLogger("throughput");
	/** In {@code config/throughput.properties}. */
	static final String SETTING = "statistics-port";
	private static final String PATH = "/statistics";
	private static final int MOST_ASKED = 8192;
	/** Milliseconds from one answer to the next. */
	private static final int PAUSE = 50;
	private static final int PATIENCE = 2000;

	private static @Nullable Service running;

	private final ServerSocket door;
	private final UnaryOperator<String> core;
	private final Set<String> hosts;

	/** @param core takes a question and gives JSON, or throws {@link IllegalArgumentException} to say what is wrong with it */
	Service(int port, UnaryOperator<String> core) throws IOException {
		this.core = core;
		this.door = new ServerSocket();
		this.door.bind(new InetSocketAddress(InetAddress.getByAddress(new byte[] {127, 0, 0, 1}), port), 4);
		this.hosts = Set.of("127.0.0.1:" + port(), "localhost:" + port());
		Thread t = new Thread(this::run, "Throughput statistics service");
		t.setDaemon(true);
		t.setPriority(Thread.MIN_PRIORITY);
		t.start();
	}

	int port() {
		return this.door.getLocalPort();
	}

	/** Opens it if the setting says so. */
	public static void begin(Path config) {
		int port = setting(config.resolve("throughput.properties"));

		if (port > 0 && running == null) {
			try {
				running = new Service(port, question -> {
					SimHost host = SimHost.active();

					if (host == null) {
						throw new IllegalArgumentException("no factory is open");
					}

					return host.statistics(question);
				});
				LOG.info("Statistics can be asked for at http://127.0.0.1:{}{}", port, PATH);
			} catch (IOException e) {
				LOG.error("The statistics service could not take port {}", port, e);
			}
		}
	}

	public static void end() {
		if (running != null) {
			running.close();
			running = null;
		}
	}

	/** 0 unless there is a port to use. */
	static int setting(Path file) {
		if (!Files.isRegularFile(file)) {
			return 0;
		}

		Properties p = new Properties();

		try (Reader in = Files.newBufferedReader(file)) {
			p.load(in);
			int port = Integer.parseInt(p.getProperty(SETTING, "0").strip());
			return port > 1023 && port < 65536 ? port : 0;
		} catch (IOException | IllegalArgumentException e) {
			LOG.error("Could not read {}", file, e);
			return 0;
		}
	}

	@Override
	public void close() {
		try {
			this.door.close();
		} catch (IOException e) {
			LOG.warn("The statistics service did not close", e);
		}
	}

	private void run() {
		while (!this.door.isClosed()) {
			try (Socket s = this.door.accept()) {
				s.setSoTimeout(PATIENCE);
				answer(s);
				Thread.sleep(PAUSE);
			} catch (IOException e) {
				// Closed by us, or whoever asked has gone.
			} catch (InterruptedException e) {
				return;
			} catch (RuntimeException e) {
				LOG.warn("A question to the statistics service failed", e);
			}
		}
	}

	private void answer(Socket s) throws IOException {
		String head = head(s.getInputStream());
		String[] lines = head.split("\r\n");
		String[] first = lines[0].split(" ");
		String host = "";
		boolean page = false;

		for (int i = 1; i < lines.length; i++) {
			int colon = lines[i].indexOf(':');
			String k = colon < 0 ? "" : lines[i].substring(0, colon).strip().toLowerCase(Locale.ROOT);
			host = k.equals("host") ? lines[i].substring(colon + 1).strip().toLowerCase(Locale.ROOT) : host;
			// Sent along by a browser when some page asks behind its reader's back.
			page |= k.equals("origin") || k.equals("sec-fetch-site") && lines[i].contains("cross-site");
		}

		if (first.length != 3 || !first[2].startsWith("HTTP/1.")) {
			send(s, 400, error("that is no request"));
		} else if (page || !this.hosts.contains(host)) {
			// Nor may a name from outside be made to lead here.
			send(s, 403, error("only for programs on this computer"));
		} else if (!first[0].equals("GET")) {
			send(s, 405, error("there is nothing here but questions"));
		} else if (!first[1].equals(PATH) && !first[1].startsWith(PATH + "?")) {
			send(s, 404, error("ask " + PATH + "?kind=items, or kind=world for what there is"));
		} else {
			String question = first[1].length() > PATH.length() ? first[1].substring(PATH.length() + 1) : "kind=world";

			try {
				send(s, 200, this.core.apply(question));
			} catch (IllegalArgumentException e) {
				send(s, 400, error(String.valueOf(e.getMessage())));
			}
		}
	}

	/** Up to the empty line; what may follow is not read. */
	private static String head(InputStream in) throws IOException {
		ByteArrayOutputStream out = new ByteArrayOutputStream();
		long until = System.nanoTime() + PATIENCE * 1_000_000L;

		for (int end = 0; end < 4;) {
			int b = in.read();

			if (b < 0 || out.size() >= MOST_ASKED || System.nanoTime() > until) {
				throw new IOException("no whole request");
			}

			end = b == (end % 2 == 0 ? '\r' : '\n') ? end + 1 : b == '\r' ? 1 : 0;
			out.write(b);
		}

		return out.toString(StandardCharsets.ISO_8859_1);
	}

	private static String error(String why) {
		return "{\"error\":" + new com.google.gson.JsonPrimitive(why) + "}";
	}

	private static void send(Socket s, int code, String json) throws IOException {
		byte[] body = json.getBytes(StandardCharsets.UTF_8);
		String head = "HTTP/1.1 " + code + (code == 200 ? " OK" : " No") + "\r\nContent-Type: application/json; charset=utf-8\r\nContent-Length: " + body.length
				+ "\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nConnection: close\r\n\r\n";
		OutputStream out = s.getOutputStream();
		out.write(head.getBytes(StandardCharsets.ISO_8859_1));
		out.write(body);
		out.flush();
	}
}
