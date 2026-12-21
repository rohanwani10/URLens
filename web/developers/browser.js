// Browser-only adapter. URL construction performs no navigation or resolution over DNS.
function read(value, base) {
  try {
    const url = new URL(value, base ?? undefined);
    return { href: url.href, origin: url.origin };
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return null;
  }
}

// Pass the original inputs and their URLens result. Never infer permission to
// fetch from a match. A serialized opaque origin of "null" is not an identity.
export function compareBrowser(value, base, result) {
  const native = read(value, base);
  const differences = [];
  if (result.ok !== Boolean(native)) differences.push("acceptance");
  else if (result.ok) {
    if (native.href !== result.href) differences.push("href");
    if (native.origin !== result.origin) differences.push("origin");
  }
  const serialized = result.ok ? read(result.href) : null;
  const compatibleHref =
    serialized && serialized.href === result.href && serialized.origin === result.origin
      ? result.href
      : null;
  return { native, differences, serialized, compatibleHref };
}
