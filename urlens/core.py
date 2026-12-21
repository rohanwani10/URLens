"""Constructor-mode parser. No URL library or network I/O."""

import ipaddress
import re
import unicodedata
from dataclasses import asdict, dataclass

from urlens.domain import check_bidi, remap, valid_joiner

DEFAULT = {"http": "80", "https": "443", "ftp": "21", "ws": "80", "wss": "443"}
LIMIT = 4096
TRIM = "".join(map(chr, range(33)))
QUERY = ' "#<>'
PATH = QUERY + "?^\x60{}"
USER = PATH + "/:;=@[\\]|"
FORBIDDEN = "\0\t\n\r #/:<>?@[\\]^|"


def encode(s, extra=""):
    return "".join(
        c
        if 32 <= ord(c) < 127 and c not in extra
        else "".join(f"%{b:02X}" for b in c.encode())
        for c in s
    )


def number(s):
    radix = 10
    if s.startswith("0x"):
        radix, s = 16, s[2:]
    elif len(s) > 1 and s.startswith("0"):
        radix, s = 8, s[1:]
    if any(c not in "0123456789abcdef"[:radix] for c in s):
        raise ValueError("ipv4-digit")
    s = s.lstrip("0")
    if len(s) > 11:
        raise ValueError("ipv4-range")
    value = int(s or "0", radix)
    if value > 0xFFFFFFFF:
        raise ValueError("ipv4-range")
    return value


def ipv4(domain):
    parts = domain.removesuffix(".").split(".")
    if not re.fullmatch(r"[0-9]+|0x[0-9a-f]*", parts[-1]):
        return domain
    if len(parts) > 4 or "" in parts:
        raise ValueError("ipv4-parts")
    *prefix, last = map(number, parts)
    if any(x > 255 for x in prefix) or last >= 256 ** (4 - len(prefix)):
        raise ValueError("ipv4-range")
    return str(
        ipaddress.IPv4Address(
            last + sum(x << (24 - i * 8) for i, x in enumerate(prefix))
        )
    )


def hostname(raw, special):
    if raw.startswith("["):
        try:
            if not raw.endswith("]") or "%" in raw:
                raise ValueError
            return f"[{ipaddress.IPv6Address(raw[1:-1])}]"
        except ValueError:
            raise ValueError("ipv6-invalid") from None
    if not special:
        if any(c in FORBIDDEN for c in raw):
            raise ValueError("opaque-host")
        return encode(raw)
    try:
        data = re.sub(
            rb"%([a-fA-F0-9]{2})", lambda m: bytes([int(m[1], 16)]), raw.encode()
        ).decode()
        domain = domain_to_ascii(data)
    except UnicodeError:
        raise ValueError("domain-idna") from None
    if not domain:
        raise ValueError("host-missing")
    return ipv4(domain)


def _check_direction(label: str) -> None:
    # Unicode 18 DerivedBidiClass assigns L to these Plane 3 ideographs
    # and Small Seal characters. Python 3.12's Unicode 15 database lacks
    # some of them. Use a class representative only for the bidi check.
    bidi = re.sub("[\U00030000-\U00033479\U0003d000-\U0003fc3f]", "L", label)
    check_bidi(bidi)


def _unicode_label(raw: str) -> str:
    label = remap(raw)
    if label.startswith("xn--"):
        decoded = label[4:].encode("ascii").decode("punycode")
        if decoded.isascii() or remap(decoded) != decoded:
            raise ValueError("domain-idna")
        label = decoded
    if label.isascii():
        return label
    if unicodedata.category(label[0]).startswith("M"):
        raise UnicodeError("initial combining mark")
    # Preserve the label-specific error before checking joiner context.
    if any(unicodedata.bidirectional(c) in ("R", "AL", "AN") for c in label):
        _check_direction(label)
    for i, c in enumerate(label):
        if c in "\u200c\u200d" and not valid_joiner(label, i):
            raise ValueError("domain-joiner")
    return label


def domain_to_ascii(data: str) -> str:
    """The URL standard's ASCII shortcut applies to the entire domain."""
    domain = data.lower()
    if not data.isascii():
        labels = []
        for raw in re.split("[.\u3002\uff0e\uff61]", data):
            try:
                labels.append(_unicode_label(raw))
            except ValueError:
                if raw[:4].lower() == "xn--":
                    raise ValueError("invalid-ace") from None
                raise
        # UTS #46 applies RFC 5893 to every nonempty label of a Bidi domain,
        # including LTR siblings of a decoded right-to-left A-label.
        if any(
            unicodedata.bidirectional(c) in ("R", "AL", "AN")
            for label in labels
            for c in label
        ):
            for label in labels:
                if label:
                    _check_direction(label)
        domain = ".".join(
            label if label.isascii() else "xn--" + label.encode("punycode").decode()
            for label in labels
        )
    if any(c in FORBIDDEN + "%" or ord(c) < 33 or ord(c) == 127 for c in domain):
        raise ValueError("domain-invalid")
    return domain


@dataclass
class Record:
    scheme: str
    hostname: str | None = None
    port: str = ""
    username: str = ""
    password: str = ""
    pathname: str = ""
    query: str | None = None
    fragment: str | None = None
    opaque: bool = False

    def serialize(self):
        out = self.scheme + ":"
        if self.hostname is not None:
            out += "//"
            if self.username or self.password:
                out += (
                    self.username + (":" + self.password if self.password else "") + "@"
                )
            out += self.hostname + (":" + self.port if self.port else "")
        elif not self.opaque and self.pathname.startswith("//"):
            out += "/."
        out += self.pathname
        if self.query is not None:
            out += "?" + self.query
        if self.fragment is not None:
            out += "#" + self.fragment
        return out


def _port_separator(host):
    # Only colons inside an IPv6 literal belong to the hostname.
    if not host.startswith("["):
        return host.find(":")
    try:
        end = host.index("]")
    except ValueError:
        raise ValueError("ipv6-invalid") from None
    return host.find(":", end)


def authority(r, raw, step):
    auth, at, host = raw.rpartition("@")
    if at:
        step("credentials")
        user, _, pw = auth.partition(":")
        r.username, r.password = encode(user, USER), encode(pw, USER)
    step("host")
    colon = _port_separator(host)
    h, p = (host[:colon], host[colon + 1 :]) if colon >= 0 else (host, "")
    if not h and (at or colon >= 0 or r.scheme in DEFAULT):
        raise ValueError("host-missing")
    r.hostname = hostname(h, r.scheme in DEFAULT)
    if p:
        step("port")
        if not p.isascii() or not p.isdigit():
            raise ValueError("port-invalid")
        p = p.lstrip("0") or "0"
        if len(p) > 5 or int(p) > 65535:
            raise ValueError("port-range")
        r.port = "" if p == DEFAULT.get(r.scheme) else p


def drive(segment):
    return bool(re.fullmatch("[A-Za-z][:|]", segment))


def file_path(s, base, step):
    step("file")
    r = Record("file", hostname="")
    if s.startswith("//"):
        step("file-host")
        raw, _, tail = s[2:].partition("/")
        if drive(raw):
            s = s[1:]
        else:
            if raw:
                host = hostname(raw, True)
                r.hostname = "" if host == "localhost" else host
            s = "/" + tail
    elif base and base.scheme == "file":
        r.hostname = base.hostname
        root = base.pathname.split("/")[1]
        if not s:
            r.query = base.query
            s = base.pathname
        elif s.startswith("/"):
            if drive(root) and not drive(s[1:].partition("/")[0]):
                s = "/" + root + s
        elif drive(s.partition("/")[0]):
            s = "/" + s
        elif base.pathname == "/" + root and drive(root):
            s = base.pathname + "/" + s
        else:
            s = base.pathname.rpartition("/")[0] + "/" + s
    elif not s.startswith("/"):
        s = "/" + s
    step("path")
    r.pathname = path(s, step, True)
    return r


def path(s, step, file=False):
    parts = s[1:].split("/")
    out: list[str] = []
    for i, part in enumerate(parts):
        dot = part.lower().replace("%2e", ".")
        if dot in (".", ".."):
            step("shorten" if dot == ".." else "skip-dot")
            if dot == ".." and out and not (file and len(out) == 1 and drive(out[0])):
                out.pop()
            if i == len(parts) - 1:
                out.append("")
        else:
            if file and not out and drive(part):
                part = part[0] + ":"
            out.append(encode(part, PATH))
    return "/" + "/".join(out)


def construct(value, base, step):
    step("preprocess")
    if not isinstance(value, str) or len(value) > LIMIT:
        raise ValueError("input-limit")
    return _construct(value, base, step)


def _construct(value, base, step):
    """Parse checked input or a parser-generated, percent-expanded blob path."""
    s = value.strip(TRIM).translate({9: None, 10: None, 13: None})
    if re.search("[\ud800-\udfff]", s):
        raise ValueError("non-scalar")
    step("scheme")
    match = re.match("[a-zA-Z][a-zA-Z0-9+.-]*:", s)
    scheme = match[0][:-1].lower() if match else base.scheme if base else ""
    if not scheme:
        raise ValueError("missing-scheme")
    special = scheme in DEFAULT or scheme == "file"
    if match:
        s = s[match.end() :]
    s, hashmark, f = s.partition("#")
    s, qmark, q = s.partition("?")
    if special:
        s = s.replace("\\", "/")
    relative = not match or (
        special and base and scheme == base.scheme and not s.startswith("//")
    )
    new_authority = s.startswith("//") or special and not relative
    r = Record(scheme)
    if scheme == "file":
        r = file_path(s, base, step)
        s = ""
        new_authority = False
        relative = True
    elif relative:
        step("relative")
        if base.opaque and (s or qmark or not hashmark):
            raise ValueError("opaque-base")
        if not s.startswith("//"):
            r = Record(**asdict(base))
            if s:
                r.query = None
                if not s.startswith("/"):
                    s = r.pathname.rpartition("/")[0] + "/" + s
    if new_authority:
        step("authority")
        raw, slash, tail = (s.lstrip("/") if special else s[2:]).partition("/")
        authority(r, raw, step)
        s = ("/" + tail) if slash or special else ""
    elif not relative and not s.startswith("/"):
        step("opaque-path")
        r.opaque = True
        r.pathname = encode(s[:-1]) + "%20" if s.endswith(" ") else encode(s)
        s = ""
    if s:
        step("path")
        r.pathname = path(s, step)
    if qmark:
        step("query")
        r.query = encode(q, QUERY + ("'" if special else ""))
    if hashmark:
        step("fragment")
    r.fragment = encode(f, ' "<>\x60') if hashmark else None
    return r


def origin(r):
    if r.scheme == "blob":
        try:
            r = _construct(r.pathname, None, lambda state: None)
        except ValueError:
            return "null"
        if r.scheme not in ("http", "https"):
            return "null"
    if r.scheme not in DEFAULT:
        return "null"
    return r.scheme + "://" + r.hostname + (":" + r.port if r.port else "")


def form_component(value):
    raw = re.sub(
        rb"%([a-fA-F0-9]{2})",
        lambda m: bytes([int(m[1], 16)]),
        value.replace("+", " ").encode(),
    )
    return "".join(
        chr(b)
        if chr(b).isascii() and (chr(b).isalnum() or chr(b) in "*-._")
        else "+"
        if b == 32
        else f"%{b:02X}"
        for b in raw.decode(errors="replace").encode()
    )


def search_params(query):
    pairs = []
    for pair in (query or "").split("&"):
        if pair:
            name, _, value = pair.partition("=")
            pairs.append(form_component(name) + "=" + form_component(value))
    return "&".join(pairs)


def parse(value: str, base: str | None = None) -> dict:
    return _parse(value, base)


def _position(raw: str, state: str, code: str, parent: Record | None) -> int:
    """Map the failed component back to raw scalar offsets, only on rejection."""
    if code == "input-limit":
        return LIMIT if isinstance(raw, str) else 0
    if code == "non-scalar":
        return next(re.finditer("[\ud800-\udfff]", raw)).start()
    start = len(raw) - len(raw.lstrip(TRIM))
    if state not in ("host", "file-host", "port"):
        return start
    indices = [i for i in range(start, len(raw.rstrip(TRIM))) if raw[i] not in "\t\r\n"]
    s = "".join(raw[i] for i in indices)
    indices.append(len(raw.rstrip(TRIM)))
    scheme = re.match("[a-zA-Z][a-zA-Z0-9+.-]*:", s)
    first = scheme.end() if scheme else 0
    protocol = s[: first - 1].lower() if scheme else getattr(parent, "scheme", "")
    rest = s[first:]
    if protocol in DEFAULT:
        rest = rest.replace("\\", "/")
        first += len(rest) - len(rest.lstrip("/"))
        rest = rest.lstrip("/")
    else:
        first += 2
        rest = rest[2:]
    authority = rest.partition("/")[0].partition("?")[0].partition("#")[0]
    if state == "file-host":
        return indices[first]
    offset = authority.rfind("@") + 1
    if state == "port":
        offset += _port_separator(authority[offset:]) + 1
        if code == "port-invalid":
            offset += next(
                i for i, c in enumerate(authority[offset:]) if c not in "0123456789"
            )
    return indices[first + offset]


def _parse(value: str, base: str | None, parent: Record | None = None) -> dict:
    trace: list[str] = []

    def step(name):
        trace.append(name)

    b = None
    source = "base"
    raw = value
    try:
        if base is not None:
            raw = base
            b = construct(base, None, step)
        else:
            b = parent
        raw = value
        source = "input"
        step(source)
        r = construct(value, b, step)
        step("serialize")
        return dict(
            ok=True,
            href=r.serialize(),
            record=asdict(r),
            origin=origin(r),
            searchParams=search_params(r.query),
            trace=trace,
        )
    except ValueError as e:
        return dict(
            ok=False,
            error=dict(
                code=str(e),
                source=source,
                state=trace[-1],
                position=_position(
                    raw,
                    trace[-1],
                    str(e),
                    b,
                ),
            ),
            trace=trace,
        )
