"""Configure the privacyIDEA Twisted plugin without putting credentials in a ConfigMap."""
import os
from pathlib import Path
from configobj import ConfigObj

os.umask(0o077)
env = os.environ
# privacyIDEA can use a public issuer. The replica still trusts only /ca.
roots = Path("/etc/ssl/certs/ca-certificates.crt")
if roots.is_file():
    bundle = Path("/tmp/https-roots.pem")
    bundle.write_bytes(roots.read_bytes() + b"\n" + Path("/ca/ca.pem").read_bytes())
    env["SSL_CERT_FILE"] = str(bundle)
config = ConfigObj(interpolation=False)
config.filename = "/tmp/proxy.ini"
config["privacyidea"] = {"instance": env["PI_URL"], "verify": "true"}
config["ldap-backend"] = {
    "endpoint": "tls:host=" + env["BACKEND"] + ":port=636:trustRoots=/ca",
    "test-connection": "false",
}
config["service-account"] = {
    "dn": "cn=reader," + env["BASE_DN"], "password": env.pop("READER_PASSWORD"),
}
# Twisted loads only the leaf from certKey. Pass the remaining PEM chain separately.
endpoint = "ssl:port=1636:privateKey=/tls/tls.key:certKey=/tls/tls.crt"
chain = Path("/tls/tls.crt").read_text().partition("-----END CERTIFICATE-----")[2].strip()
if chain:
    Path("/tmp/chain.pem").write_text(chain + "\n")
    endpoint += ":extraCertChain=/tmp/chain.pem"
config["ldap-proxy"] = {
    "endpoint": endpoint,
    "passthrough-binds": [], "bind-service-account": "true", "allow-search": "true",
    "forward-anonymous-binds": "false", "allow-connection-reuse": "false",
}
config["user-mapping"] = {"strategy": "lookup", "attribute": "uid"}
config["realm-mapping"] = {"strategy": "static", "realm": env["PI_REALM"]}
config["bind-cache"] = {"enabled": "false"}
config["app-cache"] = {"enabled": "false"}
config.write()
os.execvp("twistd", ["twistd", "-n", "--pidfile=", "ldap-proxy", "-c", config.filename])
