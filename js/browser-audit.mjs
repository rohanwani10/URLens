import { isDeepStrictEqual } from "node:util";

// Compare complete observations by input, independent of corpus ordering.
export function conflictChanges(expected, conflicts) {
  const pending = new Map();
  for (const [value, base, ...pairs] of expected) {
    const key = JSON.stringify([value, base]);
    if (pending.has(key)) throw new Error("Duplicate browser fixture " + key);
    pending.set(key, pairs);
  }
  const changes = [];
  for (const {value, base, python, chromium, firefox, webkit} of conflicts) {
    const key = JSON.stringify([value, base]);
    const before = pending.get(key) ?? null;
    const after = [python, chromium, firefox, webkit];
    if (!isDeepStrictEqual(before, after)) changes.push({value, base, before, after});
    pending.delete(key);
  }
  for (const [key, before] of pending) {
    const [value, base] = JSON.parse(key);
    changes.push({value, base, before, after: null});
  }
  return changes;
}

export function unmatchedFields({python, chromium, firefox, webkit}) {
  const engines = [chromium, firefox, webkit];
  if (engines.some(pair => isDeepStrictEqual(pair, python))) return [];
  const fields = ["href", "origin"].filter((_, i) =>
    engines.every(pair => pair[i] !== python[i]));
  return fields.length ? fields : ["combination"];
}
