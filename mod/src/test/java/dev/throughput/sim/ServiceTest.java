package dev.throughput.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.net.Socket;
import java.net.SocketException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ServiceTest {
	private static String ask(Service s, String request) throws IOException {
		try (Socket k = new Socket("127.0.0.1", s.port())) {
			k.setSoTimeout(5000);
			k.getOutputStream().write(request.getBytes(StandardCharsets.UTF_8));
			return new String(k.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
		}
	}

	private static String get(Service s, String path) throws IOException {
		return ask(s, "GET " + path + " HTTP/1.1\r\nHost: 127.0.0.1:" + s.port() + "\r\n\r\n");
	}

	@Test
	void answersQuestionsAndNothingElse() throws IOException {
		List<String> asked = new ArrayList<>();

		try (Service s = new Service(0, q -> {
			asked.add(q);

			if (q.contains("nonsense")) {
				throw new IllegalArgumentException("no kind \"nonsense\"");
			}

			return "{\"rows\":[]}";
		})) {
			String good = get(s, "/statistics?kind=items&span=1h");
			assertTrue(good.startsWith("HTTP/1.1 200") && good.endsWith("\r\n\r\n{\"rows\":[]}"), good);
			assertTrue(get(s, "/statistics").startsWith("HTTP/1.1 200"));
			String bad = get(s, "/statistics?kind=nonsense");
			assertTrue(bad.startsWith("HTTP/1.1 400") && bad.contains("no kind \\\"nonsense\\\""), bad);
			assertTrue(get(s, "/").startsWith("HTTP/1.1 404"));
			assertTrue(get(s, "/../../etc/passwd").startsWith("HTTP/1.1 404"));
			String host = "Host: 127.0.0.1:" + s.port() + "\r\n";
			assertTrue(ask(s, "POST /statistics?kind=items HTTP/1.1\r\n" + host + "\r\n").startsWith("HTTP/1.1 405"));
			assertTrue(ask(s, "GET /statistics?kind=items HTTP/1.1\r\nHost: evil.example\r\n\r\n").startsWith("HTTP/1.1 403"));
			assertTrue(ask(s, "GET /statistics?kind=items HTTP/1.1\r\n" + host + "Origin: http://evil.example\r\n\r\n").startsWith("HTTP/1.1 403"));
			assertTrue(ask(s, "nothing\r\n\r\n").startsWith("HTTP/1.1 400"));
			// It does not listen for ever: it hangs up on the rest, which the asker may see as an error.
			try {
				assertEquals("", ask(s, "x".repeat(9000)));
			} catch (SocketException e) {
				assertTrue(get(s, "/").startsWith("HTTP/1.1 404"), "and goes on with the next");
			}

			assertEquals(List.of("kind=items&span=1h", "kind=world", "kind=nonsense"), asked);
		}
	}

	@Test
	void isOffUnlessTheSettingNamesAPort(@TempDir Path folder) throws IOException {
		Path file = folder.resolve("throughput.properties");
		assertEquals(0, Service.setting(file));

		for (String s : List.of("", "statistics-port=", "statistics-port=yes", "statistics-port=80", "statistics-port=99999", "other=8157")) {
			Files.writeString(file, s);
			assertEquals(0, Service.setting(file), s);
		}

		Files.writeString(file, "statistics-port = 8157\n");
		assertEquals(8157, Service.setting(file));
	}
}
