FROM python:3.11-slim@sha256:d53230baf257e695b3d3096b8bfe47bb24ebde171eb74b9d3c5164cf017849cf
ARG PROXY_COMMIT=cc789242daf4bd0e08675208ae524700d676761e
COPY constraints.txt /tmp/constraints.txt
RUN pip install --no-cache-dir -c /tmp/constraints.txt service-identity \
    "https://codeload.github.com/privacyidea/privacyidea-ldap-proxy/zip/${PROXY_COMMIT}#sha256=52abd43b5b6f1b0a65e18f4ef92e81167452f746275116cc4c4733ad6caeb739"
COPY service-password.py /tmp/service-password.py
RUN python3 /tmp/service-password.py
USER 10001:10001
