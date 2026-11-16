import socket
import unittest

from app.services.network_status_service import tcp_reachable


class NetworkStatusTests(unittest.TestCase):
    def test_tcp_reachability_reflects_listening_socket(self):
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        try:
            self.assertTrue(tcp_reachable("127.0.0.1", listener.getsockname()[1], 0.2))
        finally:
            listener.close()

