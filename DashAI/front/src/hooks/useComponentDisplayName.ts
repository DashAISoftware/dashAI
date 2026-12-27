import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { getComponents } from "../api/component";

const cache = new Map<string, Promise<string>>();

const loadDisplayName = (name: string, language: string) => {
  const key = `${language}:${name}`;
  let entry = cache.get(key);
  if (!entry) {
    entry = getComponents({ model: name })
      .then((component) => {
        const found = component as unknown as { display_name?: string | null };
        return found?.display_name || name;
      })
      .catch(() => {
        cache.delete(key);
        return name;
      });
    cache.set(key, entry);
  }
  return entry;
};

export default function useComponentDisplayName(
  name?: string | null,
): string | null {
  const { language } = useTranslation().i18n;
  const [label, setLabel] = useState<string | null>(name ?? null);
  useEffect(() => {
    if (!name) {
      setLabel(null);
      return undefined;
    }
    let active = true;
    setLabel(name);
    loadDisplayName(name, language).then((value) => {
      if (active) setLabel(value);
    });
    return () => {
      active = false;
    };
  }, [name, language]);
  return label;
}
