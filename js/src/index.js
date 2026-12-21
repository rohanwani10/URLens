import { toASCII } from "tr46";
const defaults = new Map(
  Object.entries({ https: "443", http: "80", wss: "443", ws: "80", ftp: "21" }),
);
const querySet = ' "#<>',
  pathSet = querySet + "?^\x60{}",
  userSet = pathSet + "/:;=@[\\]|";
const forbidden = /[\x00\t\n\r #/:<>?@\[\\\]\^|]/;
const utf8 = new TextEncoder();
const fail = (code) => {
  throw new SyntaxError(code);
};
function encode(s, extra = "") {
  let out = "";
  for (const c of s) {
    if (c >= " " && c <= "\x7e" && !extra.includes(c)) out += c;
    else
      for (const b of utf8.encode(c))
        out += "%" + b.toString(16).toUpperCase().padStart(2, "0");
  }
  return out;
}
function decode(s, fatal) {
  const bytes = utf8.encode(s);
  let j = 0;
  for (let i = 0; i < bytes.length; i++) {
    if (bytes[i] === 37 && i + 2 < bytes.length) {
      const pair = String.fromCharCode(bytes[i + 1], bytes[i + 2]);
      if (/^[0-9a-f]{2}$/i.test(pair)) {
        bytes[j++] = parseInt(pair, 16);
        i += 2;
        continue;
      }
    }
    bytes[j++] = bytes[i];
  }
  try {
    return new TextDecoder("utf-8", { fatal, ignoreBOM: true }).decode(
      bytes.subarray(0, j),
    );
  } catch {
    fail("domain-idna");
  }
}
function form(s) {
  const component = (value) =>
    encodeURIComponent(decode(value.replaceAll("+", " "), false))
      .replace(
        /[!'()~]/g,
        (c) => "%" + c.charCodeAt(0).toString(16).toUpperCase(),
      )
      .replaceAll("%20", "+");
  return (s || "")
    .split("&")
    .filter(Boolean)
    .map((p) => {
      const [k, v] = split(p, "=");
      return component(k) + "=" + component(v ?? "");
    })
    .join("&");
}
function split(s, c) {
  const i = s.indexOf(c);
  return i < 0 ? [s, null] : [s.slice(0, i), s.slice(i + 1)];
}
function ipv4(domain) {
  const parts = domain.replace(/\.$/, "").split(".");
  if (!/^(?:[0-9]+|0x[0-9a-f]*)$/.test(parts.at(-1))) return domain;
  if (parts.length > 4 || parts.includes("")) fail("ipv4-parts");
  const nums = parts.map((raw) => {
    const radix = raw.startsWith("0x")
      ? 16
      : raw.length > 1 && raw[0] === "0"
        ? 8
        : 10;
    const digits = raw.slice(radix === 16 ? 2 : 0);
    if (
      !(
        radix === 16 ? /^[0-9a-f]*$/ : radix === 8 ? /^[0-7]*$/ : /^[0-9]*$/
      ).test(digits)
    )
      fail("ipv4-digit");
    const val = parseInt(digits || "0", radix);
    if (val > 0xffffffff) fail("ipv4-range");
    return val;
  });
  let n = nums.pop();
  if (n >= 256 ** (4 - nums.length) || nums.some((x) => x > 255))
    fail("ipv4-range");
  nums.forEach((x, i) => {
    n += x * 256 ** (3 - i);
  });
  return [24, 16, 8, 0].map((shift) => (n >>> shift) & 255).join(".");
}
function ipv6(raw) {
  const invalid = () => fail("ipv6-invalid");
  if (!raw.endsWith("]")) invalid();
  let value = raw.slice(1, -1);
  if (value.includes(".")) {
    const i = value.lastIndexOf(":");
    const octets = value.slice(i + 1).split(".");
    if (
      i < 0 ||
      octets.length !== 4 ||
      octets.some((v) => !/^(?:0|[1-9]\d{0,2})$/.test(v) || +v > 255)
    )
      invalid();
    const pair = (i) => (octets[i] * 256 + Number(octets[i + 1])).toString(16);
    value = value.slice(0, i + 1) + pair(0) + ":" + pair(2);
  }
  const halves = value.split("::");
  if (halves.length > 2) invalid();
  const words = (x) => (x ? x.split(":") : []);
  const a = words(halves[0]),
    b = words(halves[1]),
    gap = 8 - a.length - b.length;
  if (halves.length === 1 ? gap !== 0 : gap < 1) invalid();
  const fields = [...a, ...Array(gap).fill("0"), ...b].map((x) => {
    if (!/^[a-f0-9]{1,4}$/i.test(x)) invalid();
    return parseInt(x, 16).toString(16);
  });
  let start = -1,
    size = 1;
  for (let i = 0; i < 8; ) {
    if (fields[i] !== "0") {
      i++;
      continue;
    }
    const begin = i;
    while (fields[i] === "0") i++;
    if (i - begin > size) {
      size = i - begin;
      start = begin;
    }
  }
  return (
    "[" +
    (start < 0
      ? fields.join(":")
      : fields.slice(0, start).join(":") +
        "::" +
        fields.slice(start + size).join(":")) +
    "]"
  );
}
export function domainToASCII(input) {
  // The ASCII shortcut applies only when the entire domain is ASCII.
  let domain = input.toLowerCase();
  if (/[^\x00-\x7f]/.test(input)) {
    // Bidi validation depends on sibling labels. Only diagnose individual
    // labels after the complete domain has failed.
    const options = { checkBidi: true, checkJoiners: true };
    domain = toASCII(input, options);
    if (domain === null) {
      for (const label of input.split(/[.\u3002\uff0e\uff61]/)) {
        if (toASCII(label, options) !== null) continue;
        if (/^xn--/i.test(label)) fail("invalid-ace");
        if (/[\u200c\u200d]/.test(label) && toASCII(label, { checkBidi: true }) !== null)
          fail("domain-joiner");
        break;
      }
      fail("domain-idna");
    }
  }
  if (forbidden.test(domain) || /[\x00-\x20%\x7f]/.test(domain))
    fail("domain-invalid");
  return domain;
}
function host(raw, special) {
  if (raw.startsWith("[")) return ipv6(raw);
  if (!special) {
    if (forbidden.test(raw)) fail("opaque-host");
    return encode(raw);
  }
  const domain = domainToASCII(decode(raw, true));
  if (!domain) fail("host-missing");
  return ipv4(domain);
}
// Accept either a string or the scalar array used for original offsets.
function portSeparator(host) {
  if (host[0] !== "[") return host.indexOf(":");
  const end = host.indexOf("]");
  return end < 0 ? -1 : host.indexOf(":", end + 1);
}
function authority(r, raw, special, step) {
  const at = raw.lastIndexOf("@");
  if (at !== -1) {
    step("credentials");
    const [user, pw] = split(raw.slice(0, at), ":");
    r.username = encode(user, userSet);
    r.password = encode(pw ?? "", userSet);
    raw = raw.slice(at + 1);
  }
  step("host");
  const colon = portSeparator(raw),
    hasPort = colon >= 0;
  const name = hasPort ? raw.slice(0, colon) : raw;
  if (!name && (at !== -1 || hasPort || special)) fail("host-missing");
  r.hostname = host(name, special);
  if (hasPort && colon + 1 < raw.length) {
    step("port");
    let port = raw.slice(colon + 1);
    if (!/^\d+$/.test(port)) fail("port-invalid");
    port = port.replace(/^0+/, "") || "0";
    if (+port > 65535) fail("port-range");
    if (port !== defaults.get(r.scheme)) r.port = port;
  }
}
const drive = (s) => /^[a-z][:|]$/i.test(s);
function path(s, step, file = false) {
  const parts = s.slice(1).split("/"),
    out = [];
  parts.forEach((part, i) => {
    const dot = part.replace(/%2e/gi, ".");
    if (dot === "." || dot === "..") {
      step(dot === ".." ? "shorten" : "skip-dot");
      if (dot === ".." && !(file && out.length === 1 && drive(out[0])))
        out.pop();
      if (i === parts.length - 1) out.push("");
    } else
      out.push(
        file && !out.length && drive(part)
          ? part[0] + ":"
          : encode(part, pathSet),
      );
  });
  return "/" + out.join("/");
}
function filePath(r, s, base, step) {
  step("file");
  r.hostname = "";
  if (s.startsWith("//")) {
    step("file-host");
    const [raw, tail] = split(s.slice(2), "/");
    if (drive(raw)) s = s.slice(1);
    else {
      if (raw) {
        const h = host(raw, true);
        r.hostname = h === "localhost" ? "" : h;
      }
      s = "/" + (tail ?? "");
    }
  } else if (base?.scheme === "file") {
    r.hostname = base.hostname;
    const root = base.pathname.split("/")[1];
    if (!s) {
      r.query = base.query;
      s = base.pathname;
    } else if (s.startsWith("/")) {
      if (drive(root) && !drive(s.split("/")[1])) s = "/" + root + s;
    } else if (drive(s.split("/")[0])) s = "/" + s;
    else if (base.pathname === "/" + root && drive(root))
      s = base.pathname + "/" + s;
    else s = base.pathname.slice(0, base.pathname.lastIndexOf("/") + 1) + s;
  } else if (!s.startsWith("/")) s = "/" + s;
  step("path");
  r.pathname = path(s, step, true);
}
function construct(input, base, step) {
  step("preprocess");
  if (
    typeof input !== "string" ||
    input.length > 8192 ||
    Array.from(input).length > 4096
  )
    fail("input-limit");
  return constructChecked(input, base, step);
}
// A parser-generated blob path can expand beyond the raw input limit.
function constructChecked(input, base, step) {
  if (/[\ud800-\udfff]/u.test(input)) fail("non-scalar");
  let s = input
    .replace(/^[\x00-\x20]+|[\x00-\x20]+$/g, "")
    .replace(/[\t\n\r]/g, "");
  step("scheme");
  const match = /^[a-z][a-z0-9+.-]*:/i.exec(s);
  const scheme = match ? match[0].slice(0, -1).toLowerCase() : base?.scheme;
  if (!scheme) fail("missing-scheme");
  const special = defaults.has(scheme) || scheme === "file";
  if (match) s = s.slice(match[0].length);
  const [main, f] = split(s, "#"),
    [body, q] = split(main, "?");
  s = special ? body.replaceAll("\\", "/") : body;
  let r = {
    scheme,
    hostname: null,
    port: "",
    username: "",
    password: "",
    pathname: "",
    query: null,
    fragment: null,
    opaque: false,
  };
  if (scheme === "file") filePath(r, s, base, step);
  else {
    const relative =
      !match || (special && base?.scheme === scheme && !s.startsWith("//"));
    const newAuthority = s.startsWith("//") || (special && !relative);
    if (relative) {
      step("relative");
      if (base.opaque && (s || q !== null || f === null)) fail("opaque-base");
      if (!newAuthority) {
        r = { ...base };
        if (s) {
          r.query = null;
          if (!s.startsWith("/"))
            s =
              r.pathname.slice(0, Math.max(0, r.pathname.lastIndexOf("/"))) +
              "/" +
              s;
        }
      }
    }
    if (newAuthority) {
      step("authority");
      const [raw, tail] = split(
        special ? s.replace(/^\/+/, "") : s.slice(2),
        "/",
      );
      authority(r, raw, special, step);
      s = tail !== null || special ? "/" + (tail ?? "") : "";
    } else if (!relative && !s.startsWith("/")) {
      step("opaque-path");
      r.opaque = true;
      r.pathname = encode(s).replace(/ $/, "%20");
      s = "";
    }
    if (s) {
      step("path");
      r.pathname = path(s, step);
    }
  }
  if (q !== null) {
    step("query");
    r.query = encode(q, querySet + (special ? "'" : ""));
  }
  if (f !== null) step("fragment");
  r.fragment = f === null ? null : encode(f, ' "<>\x60');
  return r;
}
const endpoint = (r) => r.hostname + (r.port ? ":" + r.port : "");
function serialize(r) {
  let out = r.scheme + ":";
  if (r.hostname !== null) {
    out += "//";
    if (r.username || r.password)
      out += r.username + (r.password ? ":" + r.password : "") + "@";
    out += endpoint(r);
  } else if (!r.opaque && r.pathname.startsWith("//")) out += "/.";
  return (
    out +
    r.pathname +
    (r.query === null ? "" : "?" + r.query) +
    (r.fragment === null ? "" : "#" + r.fragment)
  );
}
function origin(r) {
  if (r.scheme === "blob") {
    try {
      r = constructChecked(r.pathname, null, () => {});
    } catch {
      return "null";
    }
    if (!["http", "https"].includes(r.scheme)) return "null";
  }
  return defaults.has(r.scheme) ? r.scheme + "://" + endpoint(r) : "null";
}
export function parse(value, base = null) {
  return parseWithParent(value, base, null);
}
// Positions count Unicode scalars in the unmodified source, even after trimming.
function errorPosition(raw, state, code, parent) {
  if (code === "input-limit") return typeof raw === "string" ? 4096 : 0;
  const chars = Array.from(raw);
  if (code === "non-scalar") return chars.findIndex(c => /[\ud800-\udfff]/u.test(c));
  let start = 0, end = chars.length;
  while (start < end && chars[start] <= " ") start++;
  if (!["host", "file-host", "port"].includes(state)) return start;
  while (end > start && chars[end-1] <= " ") end--;
  const indices = [], clean = [];
  for (let i = start; i < end; i++) {
    if ("\t\r\n".includes(chars[i])) continue;
    indices.push(i);
    clean.push(chars[i]);
  }
  indices.push(end);
  let first = clean.join("").match(/^[a-zA-Z][a-zA-Z0-9+.-]*:/)?.[0].length ?? 0;
  if (state === "file-host") return indices[first+2];
  const protocol = first ? clean.slice(0, first-1).join("").toLowerCase() : parent?.scheme;
  const special = defaults.has(protocol);
  if (special) {
    while (clean[first] === "/" || clean[first] === "\\") first++;
  } else first += 2;
  let offset = first;
  let stop = first;
  for (; stop < clean.length && !(special ? "/\\?#" : "/?#").includes(clean[stop]); stop++) {
    if (clean[stop] === "@") offset = stop + 1;
  }
  if (state === "port") offset += portSeparator(clean.slice(offset, stop)) + 1;
  if (code === "port-invalid") while (/[0-9]/.test(clean[offset])) offset++;
  return indices[offset];
}

function parseWithParent(value, base, parent) {
  const trace = [],
    step = (s) => trace.push(s);
  let source = base === null ? "input" : "base";
  try {
    if (base !== null) parent = construct(base, null, step);
    source = "input";
    step(source);
    const record = construct(value, parent, step);
    step("serialize");
    return {
      ok: true,
      href: serialize(record),
      origin: origin(record),
      record,
      searchParams: form(record.query),
      trace,
    };
  } catch (e) {
    if (!(e instanceof SyntaxError)) throw e;
    return {
      ok: false,
      error: { code: e.message, source, state: trace.at(-1), position: errorPosition(source === "base" ? base : value, trace.at(-1), e.message, parent) },
      trace,
    };
  }
}
export const validate = (value, base) => parse(value, base).ok;
export class URLParseError extends TypeError {
  constructor(result) {
    super(
      result.error.source + "/" + result.error.state + ": " + result.error.code,
    );
    this.name = "URLParseError";
    Object.assign(this, result.error);
    this.trace = result.trace;
  }
}
const records = new WeakMap();
function initialize(instance, result) {
  if (!result.ok) throw new URLParseError(result);
  records.set(instance, result.record);
  Object.assign(instance, result.record, {
    href: result.href,
    origin: result.origin,
    searchParams: result.searchParams,
  });
  return Object.freeze(instance);
}
export class URL {
  constructor(value, base) {
    initialize(this, parse(value, base));
  }
  resolve(reference) {
    return initialize(
      Object.create(URL.prototype),
      parseWithParent(reference, null, records.get(this)),
    );
  }
  toString() {
    return this.href;
  }
  toJSON() {
    return this.href;
  }
}
