"""Shared WebDAV responses and disposable queue data for worker tests."""

import io
import urllib.error
import urllib.parse
import xml.etree.ElementTree as ET
from email.message import Message
from unittest.mock import Mock

DAY = 86400
NOW = 2_000_000_000
ID = "00000007ocinstance123"
ETAG = '"5f8abcd"'
DATA = b"%PDF-1.4 test document"
NAME = "Report [pages=1,3].pdf"
CONFIG = {
    "nextcloudUsername": "test user",
    "nextcloudAppPassword": "test password",
    "printerUrl": "ipp://127.0.0.1:631/ipp/print",
}
ENV = {"NEXTCLOUD_BRIDGE_ADDRESS": "http://127.0.0.1:12345", "NEXTCLOUD_HOST_HEADER": "localhost"}


def href(name=NAME, folder="Printed", account=CONFIG["nextcloudUsername"]):
    return "/remote.php/dav/files/" + urllib.parse.quote(account, safe="") + "/Cloud%20Print/" + folder + "/" + urllib.parse.quote(name, safe="")


def properties(path, file_id=ID, etag=ETAG, size=len(DATA), folder=False, status="200 OK"):
    root = ET.Element("{DAV:}multistatus")
    response = ET.SubElement(root, "{DAV:}response")
    ET.SubElement(response, "{DAV:}href").text = path
    propstat = ET.SubElement(response, "{DAV:}propstat")
    prop = ET.SubElement(propstat, "{DAV:}prop")
    resource = ET.SubElement(prop, "{DAV:}resourcetype")
    if folder:
        ET.SubElement(resource, "{DAV:}collection")
    ET.SubElement(prop, "{http://owncloud.org/ns}id").text = file_id
    ET.SubElement(prop, "{DAV:}getetag").text = etag
    ET.SubElement(prop, "{DAV:}getcontentlength").text = str(size)
    ET.SubElement(propstat, "{DAV:}status").text = "HTTP/1.1 " + status
    return ET.tostring(root, encoding="utf-8")


def reply(status, body=b"", **headers):
    response = Mock()
    response.status = status
    response.headers = Message()
    for key, value in headers.items():
        response.headers[key] = value
    response.read = io.BytesIO(body).read
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    return response


def error(code):
    return urllib.error.HTTPError("http://localhost/", code, "test", {}, None)
