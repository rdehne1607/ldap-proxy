"""Apply service-scoped validation to the pinned privacyIDEA LDAP proxy at build time."""
from pathlib import Path
from importlib.util import find_spec

source = Path(find_spec("pi_ldapproxy").origin).with_name("proxy.py")
code = source.read_text()
for original, updated in [
    ("success, message = result", "success, message = result\n        self.contact_bound = success is True"),
    ("if not self.factory.allow_search:", 'if not self.factory.allow_search or not getattr(self, "contact_bound", False):'),
    ("reply(pureldap.LDAPResult(ldaperrors.LDAPInsufficientAccessRights.resultCode,", """response = {
                pureldap.LDAPModifyRequest: pureldap.LDAPModifyResponse,
                pureldap.LDAPModifyDNRequest: pureldap.LDAPModifyDNResponse,
                pureldap.LDAPAddRequest: pureldap.LDAPAddResponse,
                pureldap.LDAPDelRequest: pureldap.LDAPDelResponse,
                pureldap.LDAPCompareRequest: pureldap.LDAPCompareResponse,
            }.get(type(request), pureldap.LDAPExtendedResponse)
            reply(response(ldaperrors.LDAPInsufficientAccessRights.resultCode,"""),
    ("Rejecting LDAP Search without successful privacyIDEA authentication", "Directory is read-only"),
    ("body = urllib.parse.urlencode(", "import os\n        body = urllib.parse.urlencode("),
    ("'pass': password})", "'pass': password, 'service_id': os.environ['PI_SERVICE_ID']})"),
    ("if body['result']['value']:", "if body['result']['value'] is True and (body.get('detail') or {}).get('type') == 'applspec':"),
]:
    if code.count(original) != 1:
        raise ValueError("Review the upstream validation method before building")
    code = code.replace(original, updated)
compile(code, str(source), "exec")
source.write_text(code)

# Current ldaptor returns a Deferred carrying ConnectionDone on orderly
# unbind. Do not let that cleanup result replace a completed UID lookup.
mapping = source.with_name("usermapping.py")
code = mapping.read_text()
original = "            yield client.unbind()"
if code.count(original) != 1:
    raise ValueError("Review the upstream lookup cleanup before building")
code = code.replace(original, """            from twisted.internet.error import ConnectionDone
            try:
                yield client.unbind()
            except ConnectionDone:
                pass""")
compile(code, str(mapping), "exec")
mapping.write_text(code)
