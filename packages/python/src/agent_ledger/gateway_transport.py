"""Bounded HTTP transport for a separately deployed trusted gateway."""
import json
import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from .secure_gateway import SecureGateway


def serve(gateway: SecureGateway, host: str = '127.0.0.1', port: int = 8765, *, tls: ssl.SSLContext | None = None, max_workers: int = 16) -> None:
    if max_workers < 1 or (tls is None and host not in ('127.0.0.1', 'localhost', '::1')):
        raise ValueError('remote gateway requires TLS and positive worker limit')
    class Handler(BaseHTTPRequestHandler):
        def setup(self) -> None:
            super().setup()
            self.connection.settimeout(10)

        def do_POST(self) -> None:
            try:
                if self.path != '/v1/execute' or self.headers.get('Transfer-Encoding'):
                    raise ValueError('invalid endpoint')
                length = int(self.headers['Content-Length'])
                if not 0 < length <= 131072:
                    raise ValueError('size')
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict) or set(data) - {'envelope', 'approval', 'delegation'}:
                    raise ValueError('invalid request')
                result: Any = gateway.execute(**data)
                status, payload = 200, {'result': result}
            except Exception:
                status, payload = 403, {'error': 'execution denied or outcome unknown; do not retry blindly'}
            raw = json.dumps(payload, allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
    class BoundedServer(ThreadingHTTPServer):
        slots = threading.BoundedSemaphore(max_workers)

        def process_request(self, request, client_address):
            if not self.slots.acquire(blocking=False):
                self.shutdown_request(request)
                return
            try:
                super().process_request(request, client_address)
            except BaseException:
                self.slots.release()
                raise

        def process_request_thread(self, request, client_address):
            try:
                request.settimeout(10)
                if tls is not None:
                    request = tls.wrap_socket(request, server_side=True)
                super().process_request_thread(request, client_address)
            except OSError:
                self.shutdown_request(request)
            finally:
                self.slots.release()

    with BoundedServer((host, port), Handler) as server:
        server.serve_forever()
