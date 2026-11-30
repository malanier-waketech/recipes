"""Read published Recipe JSON-LD from public HTTPS sources."""
import http.client
import ipaddress
import json
import re
import socket
import ssl
from html.parser import HTMLParser
from urllib.parse import urlsplit


class RecipeScripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.parts = []
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.active = dict(attrs).get("type", "").lower() == "application/ld+json"
            self.parts = []

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.active:
            self.scripts.append("".join(self.parts))
            self.active = False


def minutes(value):
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value)
    if not match or not any(match.groups()):
        return None
    h, m, s = (int(x or 0) for x in match.groups())
    result = h * 60 + m + (s + 59) // 60
    return result if result <= 10080 else None


def servings(value):
    if isinstance(value, list):
        values = {servings(v) for v in value} - {None}
        return values.pop() if len(values) == 1 else None
    match = re.fullmatch(r"(?:serves\s+)?(\d+)(?:\s+(?:servings?|people|persons?))?", str(value).strip(), re.I)
    if match:
        n = int(match[1])
        return n if 1 <= n <= 1000 else None
    return None


def recipe_nodes(value):
    if isinstance(value, list):
        for item in value:
            yield from recipe_nodes(item)
    elif isinstance(value, dict):
        types = value.get("@type", [])
        if isinstance(types, str):
            types = [types]
        if isinstance(types, list) and any(t in ("Recipe", "https://schema.org/Recipe", "http://schema.org/Recipe") for t in types):
            yield value
        yield from recipe_nodes(value.get("@graph", []))


def parse_metadata(html, title):
    parser = RecipeScripts()
    parser.feed(html)
    nodes = []
    for script in parser.scripts:
        try:
            nodes.extend(recipe_nodes(json.loads(script)))
        except (ValueError, RecursionError):
            continue
    matches = [n for n in nodes if str(n.get("name", "")).strip().casefold() == title.strip().casefold()]
    if len(matches) != 1:
        return {}
    node = matches[0]
    return {"prep_time": minutes(node.get("prepTime")), "cook_time": minutes(node.get("cookTime")), "published_total": minutes(node.get("totalTime")), "servings": servings(node.get("recipeYield"))}


class PublicHTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        # Connect to the validated IP directly; retain hostname for TLS verification.
        addresses = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
        ips = [ipaddress.ip_address(a[4][0]) for a in addresses]
        if not ips or any(not ip.is_global or ip.is_multicast or getattr(ip, "ipv4_mapped", None) for ip in ips):
            raise ValueError("Non-public source address")
        raw = socket.create_connection((str(ips[0]), 443), timeout=self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise


def fetch_metadata(url, title):
    conn = None
    try:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None, 443):
            return {}
        conn = PublicHTTPSConnection(parsed.hostname, timeout=5, context=ssl.create_default_context())
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        conn.request("GET", path, headers={"User-Agent": "CtrlAltEat/1.0", "Accept": "text/html"})
        response = conn.getresponse()
        # No redirects, cookies, credentials or unbounded downloads.
        if response.status != 200 or "text/html" not in response.getheader("Content-Type", "").lower():
            return {}
        data = response.read(2_000_001)
        if len(data) > 2_000_000:
            return {}
        return parse_metadata(data.decode("utf-8", errors="replace"), title)
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        return {}
    finally:
        if conn:
            conn.close()
