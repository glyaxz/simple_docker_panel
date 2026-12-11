import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import urlopen
from unittest.mock import patch

import server


class FakeResponse:
    def __init__(self, status, payload):
        self.status = status
        self.payload = payload

    def read(self):
        return self.payload


class FakeConnection:
    response = None
    requested = None

    def __init__(self, socket_path):
        self.socket_path = socket_path

    def request(self, method, path, headers):
        type(self).requested = (method, path, headers)

    def getresponse(self):
        return type(self).response

    def close(self):
        pass


class DockerContainersTests(unittest.TestCase):
    def test_reads_and_normalizes_container_list(self):
        FakeConnection.response = FakeResponse(
            200,
            json.dumps(
                [
                    {
                        "Id": "b" * 64,
                        "Names": ["/zeta"],
                        "Image": "example/zeta:latest",
                        "State": "running",
                        "Status": "Up 3 minutes",
                        "Created": 123,
                        "Ports": [{"PrivatePort": 8080, "PublicPort": 80, "Type": "tcp"}],
                    },
                    {
                        "Id": "a" * 64,
                        "Names": ["/alpha"],
                        "Image": "example/alpha:1",
                        "State": "exited",
                        "Status": "Exited (0)",
                        "Created": 100,
                    },
                ]
            ).encode(),
        )
        with patch.object(server, "DOCKER_SOCKET", "/test/docker.sock"), patch.object(
            server, "UnixHTTPConnection", FakeConnection
        ):
            containers = server.docker_containers()

        self.assertEqual(FakeConnection.requested[0:2], ("GET", "/containers/json?all=1"))
        self.assertEqual([container["name"] for container in containers], ["alpha", "zeta"])
        self.assertEqual(containers[0]["ports"], [])
        self.assertEqual(containers[1]["id"], "b" * 12)

    def test_surfaces_docker_api_errors(self):
        FakeConnection.response = FakeResponse(403, b"permission denied")
        with patch.object(server, "UnixHTTPConnection", FakeConnection):
            with self.assertRaisesRegex(RuntimeError, "HTTP 403"):
                server.docker_containers()


class HandlerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.httpd.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.thread.join()
        cls.httpd.server_close()

    def test_api_returns_container_list(self):
        expected = [{"id": "abc", "name": "sample"}]
        with patch.object(server, "docker_containers", return_value=expected):
            with urlopen(f"{self.base_url}/api/containers") as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(json.load(response), {"containers": expected})

    def test_health_endpoint_does_not_require_docker(self):
        with urlopen(f"{self.base_url}/healthz") as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.read(), b"ok")


if __name__ == "__main__":
    unittest.main()
