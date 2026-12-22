"""Make a self-signed cert for the LAN address and run the phi relay over HTTPS."""
import datetime
import ipaddress
import os
import ssl

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

HERE = os.path.dirname(os.path.abspath(__file__))
CERT = os.path.join(HERE, "relay-cert.pem")
KEY = os.path.join(HERE, "relay-key.pem")


def ensure_cert(ip="127.0.0.1"):
    if os.path.exists(CERT) and os.path.exists(KEY):
        return
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, ip),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Phi Relay"),
    ])
    san = x509.SubjectAlternativeName([
        x509.IPAddress(ipaddress.ip_address(ip)),
        x509.DNSName("localhost"),
        x509.DNSName("ultima-relay.local"),
    ])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=3650))
        .add_extension(san, critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    with open(KEY, "wb") as f:
        f.write(key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        ))
    with open(CERT, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    print("wrote", CERT, KEY)


if __name__ == "__main__":
    ensure_cert()
    import relay
    from http.server import ThreadingHTTPServer

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(CERT, KEY)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2

    port = int(os.environ.get("PHI_TLS_PORT", "8443"))
    srv = ThreadingHTTPServer((relay.BIND, port), relay.Handler)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    print(f"phi relay TLS on {relay.BIND}:{port} -> {relay.OLLAMA} model={relay.MODEL}",
          flush=True)
    srv.serve_forever()
