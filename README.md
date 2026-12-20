# Read-only LDAPS address book proxy

The proxy accepts LDAPS connections for a replicated OpenLDAP address book. A bind resolves the contact's UID, sends the supplied application password and service ID to privacyIDEA over HTTPS, and requires a successful `applspec` result. After validation the proxy performs searches as a restricted reader. Give this reader access only to the intended subtree and contact attributes.

## Public image

```sh
docker pull ghcr.io/rdehne1607/ldap-proxy:0.1.3
python3 test.py ghcr.io/rdehne1607/ldap-proxy:0.1.3
```

The [GHCR release](https://github.com/users/rdehne1607/packages/container/ldap-proxy) targets Linux amd64. Its immutable reference is `ghcr.io/rdehne1607/ldap-proxy@sha256:fa0f1c060dbac50871129b2d047d5e35567b5fcd8698a0b4e8024fcafb412c6d`.

## Build and test

```sh
docker build -t homelab-ldap-proxy:0.1.3 .
python3 test.py
```

The test requires Python 3, Docker and OpenSSL. It uses a disposable certificate chain, starts the TLS listener in a network-isolated container, verifies the configuration, and checks that searches require a successful bind and writes return LDAP insufficient access rights. Test application passwords and revocation with a disposable user in your own directory before deployment.

## Runtime configuration

Mount [proxy.py](proxy.py) read-only at `/scripts/proxy.py` and run `python3 /scripts/proxy.py` as the container command. The image expects this external configuration script. Provide a writable private `/tmp`, a full certificate chain at `/tls/tls.crt`, its private key at `/tls/tls.key`, and the backend CA at `/ca/ca.pem`. UID 10001 must be able to read these files. The listener uses port 1636. Use TCP passthrough for external LDAPS on 636.

| Environment variable | Purpose |
| --- | --- |
| `PI_URL` | HTTPS base URL of privacyIDEA |
| `PI_REALM` | Realm used to resolve the account |
| `PI_SERVICE_ID` | Registered service for application passwords, e.g. `homelab-address-book` |
| `BACKEND` | OpenLDAP DNS name matching its TLS certificate, port 636 |
| `BASE_DN` | Contact subtree, e.g. `ou=People,dc=example,dc=net` |
| `READER_PASSWORD` | Runtime secret for the reader DN formed by prepending `cn=reader,` to the base DN |

## Source and licensing

[privacyIDEA LDAP Proxy](https://github.com/privacyidea/privacyidea-ldap-proxy/tree/cc789242daf4bd0e08675208ae524700d676761e) is distributed under the [GNU AGPL v3](LICENSE). The unmodified runtime modules are included in [upstream](upstream). The Docker build installs the full upstream archive at that revision, including its Twisted plugin. [service-password.py](service-password.py) applies the local modifications dated 2026-12-20. They enforce service-scoped application passwords, gate searches, return operation-specific errors for writes and handle orderly ldaptor disconnects during UID lookup.

[Dockerfile.release](Dockerfile.release) records the original release build. The default Dockerfile additionally pins the release base digest, upstream archive checksum and Python dependency versions. Both builds use the same patch. No site credentials or directory records are required to build the image.
