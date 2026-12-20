"""Optional LDAPS smoke tests in disposable, network-isolated Docker containers."""
from pathlib import Path
import subprocess
import tempfile
import sys


def smoke(image, entrypoint, checks):
    with tempfile.TemporaryDirectory() as temp:
        def openssl(*args):
            subprocess.run(["openssl", *args], cwd=temp, check=True, stderr=subprocess.DEVNULL)

        openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                "-keyout", "root.key", "-out", "root.pem", "-subj", "/CN=Test root",
                "-addext", "basicConstraints=critical,CA:TRUE")
        for name, ca, extensions in [
            ("issuer", "root", "basicConstraints=critical,CA:TRUE"),
            ("localhost", "issuer", "basicConstraints=CA:FALSE\nsubjectAltName=DNS:localhost"),
        ]:
            Path(temp, "extensions").write_text(extensions + "\n")
            openssl("req", "-new", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=" + name,
                    "-keyout", name + ".key", "-out", "request")
            openssl("x509", "-req", "-in", "request", "-CA", ca + ".pem", "-CAkey", ca + ".key",
                    "-CAcreateserial", "-extfile", "extensions", "-days", "1", "-out", name + ".pem")
        files = {"/ca/ca.pem": Path(temp, "root.pem").read_text(),
                 "/tls/tls.crt": Path(temp, "localhost.pem").read_text() + Path(temp, "issuer.pem").read_text(),
                 "/tls/tls.key": Path(temp, "localhost.key").read_text()}
    files["/tmp/proxy.py"] = Path(__file__).with_name("proxy.py").read_text()
    setup = f"""import os, ssl, socket, sys, time, subprocess
from pathlib import Path
for path, text in {files!r}.items():
    Path(path).write_text(text)
sys.path.insert(0, "/tmp")
base = "ou=People,dc=lab,dc=test"
os.environ.update(BASE_DN=base, READER_PASSWORD="test-read", WRITER_PASSWORD="test-write",
                  PI_URL="https://localhost", PI_REALM="lab", PI_SERVICE_ID="homelab-address-book", BACKEND="localhost",
                  SSL_CERT_FILE="/ca/ca.pem")
server = subprocess.Popen(["python3", "/tmp/{entrypoint}.py"])
context = ssl.create_default_context(cafile="/ca/ca.pem")
for attempt in range(80):
    if server.poll() is not None:
        raise RuntimeError("LDAPS server exited")
    try:
        with context.wrap_socket(socket.create_connection(("127.0.0.1", 1636), timeout=2),
                                 server_hostname="localhost"):
            break
    except ConnectionRefusedError:
        time.sleep(0.1)
else:
    raise RuntimeError("LDAPS handshake timed out")
"""
    mounts = [flag for path in ("/data", "/tmp", "/ca", "/tls")
              for flag in ("--tmpfs", path + ":uid=10001,gid=10001,mode=0700")]
    subprocess.run(["docker", "run", "--rm", "-i", "--pull=never", "--read-only",
                    "--network=none", "--cap-drop=ALL", *mounts, image, "python3", "-"],
                   input=setup + checks, text=True, check=True, timeout=45)


smoke(sys.argv[1] if len(sys.argv) > 1 else "homelab-ldap-proxy:0.1.3", "proxy", """
from pi_ldapproxy.config import load_config
config = load_config("/tmp/proxy.ini")
assert not config["ldap-proxy"]["passthrough-binds"]
assert not config["ldap-proxy"]["forward-anonymous-binds"]
assert config["ldap-proxy"]["bind-service-account"]
from pi_ldapproxy.proxy import TwoFactorAuthenticationProxy
from ldaptor.protocols import pureldap
from ldaptor.protocols.ldap import ldaperrors
proxy = TwoFactorAuthenticationProxy()
proxy.factory = type("Factory", (), {"allow_search": True})()
replies = []
proxy.handleBeforeForwardRequest(pureldap.LDAPSearchRequest(), None, replies.append)
assert replies[-1].resultCode == ldaperrors.LDAPInsufficientAccessRights.resultCode
proxy.contact_bound = True
query = pureldap.LDAPSearchRequest()
assert proxy.handleBeforeForwardRequest(query, None, replies.append) == (query, None)
proxy.handleBeforeForwardRequest(pureldap.LDAPModifyRequest(object="uid=test", modification=[]), None, replies.append)
assert isinstance(replies[-1], pureldap.LDAPModifyResponse)
assert replies[-1].resultCode == ldaperrors.LDAPInsufficientAccessRights.resultCode
print("Passed LDAPS startup, configuration, search gating and write denial.")
""")
