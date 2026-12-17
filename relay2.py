"""Phi relay: HTTP on 8088 and TLS on 8443, logging every request to a file."""
import os
import ssl
import threading
from http.server import ThreadingHTTPServer

import relay
from relay_tls import CERT, KEY, ensure_cert

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "relay2.log")


class LoggedHandler(relay.Handler):
    def log_message(self, fmt, *args):
        line = "relay: " + (fmt % args) + "\n"
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line)
            f.flush()
        print(line, end="", flush=True)

    def do_POST(self):
        body_len = self.headers.get("Content-Length")
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"HIT {self.command} {self.path} len={body_len} from={self.client_address[0]}\n")
            f.flush()
        return super().do_POST()

    def do_GET(self):
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"HIT {self.command} {self.path} from={self.client_address[0]}\n")
            f.flush()
        return super().do_GET()


def serve_http(port):
    ThreadingHTTPServer((relay.BIND, port), LoggedHandler).serve_forever()


def serve_tls(port):
    ensure_cert()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(CERT, KEY)
    ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    srv = ThreadingHTTPServer((relay.BIND, port), LoggedHandler)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    srv.serve_forever()


if __name__ == "__main__":
    open(LOG, "w", encoding="utf-8").close()
    threading.Thread(target=serve_http, args=(8088,), daemon=True).start()
    threading.Thread(target=serve_tls, args=(8443,), daemon=True).start()
    print(f"phi relay: http :8088  https :8443 -> {relay.OLLAMA} model={relay.MODEL}",
          flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"started model={relay.MODEL}\n")
    threading.Event().wait()
