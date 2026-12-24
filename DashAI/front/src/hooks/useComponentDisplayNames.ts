import { useCallback, useEffect, useState } from "react";
import { getComponentById } from "../api/component";

const cache = new Map<string, Promise<string | undefined>>();

const loadDisplayName = (name: string) => {
  let entry = cache.get(name);
  if (!entry) {
    entry = getComponentById(name)
      .then((component) => component?.display_name || undefined)
      .catch(() => {
        cache.delete(name);
        return undefined;
      });
    cache.set(name, entry);
  }
  return entry;
};

export default function useComponentDisplayNames(
  names: (string | null | undefined)[],
) {
  const key = Array.from(
    new Set(names.filter((name): name is string => Boolean(name))),
  )
    .sort()
    .join("\n");
  const [displayNames, setDisplayNames] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!key) return undefined;
    let cancelled = false;
    const list = key.split("\n");
    Promise.all(
      list.map(async (name) => [name, await loadDisplayName(name)] as const),
    ).then((entries) => {
      if (cancelled) return;
      const found: Record<string, string> = {};
      entries.forEach(([name, value]) => {
        if (value) found[name] = value;
      });
      setDisplayNames(found);
    });
    return () => {
      cancelled = true;
    };
  }, [key]);

  return useCallback(
    (name: string | null | undefined) =>
      name ? (displayNames[name] ?? name) : "",
    [displayNames],
  );
}
