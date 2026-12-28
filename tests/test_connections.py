import socket
import socketserver
import threading
import time

from tests.support import Base, fresh_server


class ConnectionLimitsTest(Base):
    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.ui.Config.password_hash = ''
        self.patch(self.ui.Handler, 'timeout', 1)

    def start(self):
        self.server = self.ui.Server(('127.0.0.1', 0), self.ui.Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        return self.server.server_address[1]

    def wait_for(self, condition, what: str, seconds: float = 5) -> None:
        """Until condition() holds (a slow host is given time; a fixed sleep would guess)."""
        deadline = time.time() + seconds
        while not condition():
            if time.time() > deadline:
                self.fail(f'{what} did not happen in {seconds} s')
            time.sleep(0.02)

    def request(self, port, head: bytes) -> bytes:
        with socket.create_connection(('127.0.0.1', port), timeout=5) as s:
            s.sendall(head)
            return s.recv(200)

    def test_bad_content_length_is_refused_at_once(self):
        port = self.start()
        for value in (b'-1', b'abc', b'2000000', b'1 2'):
            started = time.time()
            answer = self.request(port, b'POST /api/x HTTP/1.1\r\nHost: evil\r\nContent-Length: ' + value + b'\r\n\r\n')
            self.assertTrue(answer.startswith(b'HTTP/1.0 413'), (value, answer))
            self.assertLess(time.time() - started, 1)

    def test_a_silent_client_is_dropped_after_the_timeout(self):
        port = self.start()
        with socket.create_connection(('127.0.0.1', port), timeout=5) as s:
            s.sendall(b'POST /api/x HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: 10\r\n\r\nabc')
            started = time.time()
            self.assertEqual(s.recv(200), b'')     # closed by the server, no answer
            self.assertLess(time.time() - started, 4)

    def closed(self, port) -> bool:
        with socket.create_connection(('127.0.0.1', port), timeout=5) as s:
            try:
                s.sendall(b'GET /session HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n')
                return s.recv(200) == b''
            except ConnectionError:                    # (Windows reports it as an abort)
                return True

    def hold(self, port, count: int) -> list:
        held = [socket.create_connection(('127.0.0.1', port), timeout=5) for _ in range(count)]
        self.addCleanup(lambda: [s.close() for s in held])
        self.wait_for(lambda: self.server.slots._value == self.ui.MAX_CONNECTIONS - count, 'taking the connections')
        return held

    def test_one_address_cannot_take_every_connection(self):
        self.patch(self.ui, 'MAX_PER_ADDRESS', 2)
        self.patch(self.ui.Handler, 'timeout', 5)
        port = self.start()
        held = self.hold(port, 2)
        self.assertTrue(self.closed(port))
        held[0].close()
        self.wait_for(lambda: self.server.slots._value == self.ui.MAX_CONNECTIONS - 1, 'freeing one')
        self.assertFalse(self.closed(port))

    def test_a_trusted_proxy_is_not_limited_per_address(self):
        self.patch(self.ui, 'MAX_PER_ADDRESS', 2)
        self.patch(self.ui.Config, 'trusted_proxies', self.ui.parse_proxies('127.0.0.1'))
        self.patch(self.ui.Handler, 'timeout', 5)
        port = self.start()
        self.hold(port, 2)
        self.assertFalse(self.closed(port))

    def test_a_thread_that_cannot_start_gives_its_place_back(self):
        server = self.ui.Server(('127.0.0.1', 0), self.ui.Handler)
        self.addCleanup(server.server_close)

        def no_thread(*args):
            raise RuntimeError("can't start new thread")
        self.patch(socketserver.ThreadingMixIn, 'process_request', no_thread)
        with self.assertRaises(RuntimeError):
            server.process_request(None, ('127.0.0.1', 1))
        self.assertEqual((server.open_from, server.slots._value), ({}, self.ui.MAX_CONNECTIONS))

    def test_open_connections_are_limited(self):
        self.patch(self.ui, 'MAX_CONNECTIONS', 2)
        self.patch(self.ui.Handler, 'timeout', 5)
        port = self.start()
        held = [socket.create_connection(('127.0.0.1', port), timeout=5) for _ in range(2)]
        self.addCleanup(lambda: [s.close() for s in held])
        self.wait_for(lambda: self.server.slots._value == 0, 'taking both connections')
        with socket.create_connection(('127.0.0.1', port), timeout=5) as s:
            s.sendall(b'GET /session HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n')
            try:
                self.assertEqual(s.recv(200), b'')     # over the limit: closed
            except ConnectionError:                    # (Windows reports it as an abort)
                pass
        held.pop().close()
        self.wait_for(lambda: self.server.slots._value > 0, 'freeing the closed connection')
        self.assertTrue(self.request(port, b'GET /session HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n').startswith(b'HTTP/1.0 200'))
