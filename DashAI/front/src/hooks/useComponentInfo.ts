import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { getComponents } from "../api/component";
import type { ParamSchemas } from "../utils/paramDisplay";

export interface ComponentInfo {
  displayName: string;
  properties: ParamSchemas;
}

const cache = new Map<string, Promise<ComponentInfo>>();

const loadInfo = (name: string, language: string) => {
  const key = `${language}:${name}`;
  let entry = cache.get(key);
  if (!entry) {
    entry = getComponents({ model: name })
      .then((component) => {
        const found = component as unknown as {
          display_name?: string | null;
          schema?: { properties?: ParamSchemas } | null;
        };
        return {
          displayName: found?.display_name || name,
          properties: found?.schema?.properties ?? {},
        };
      })
      .catch(() => {
        cache.delete(key);
        return { displayName: name, properties: {} };
      });
    cache.set(key, entry);
  }
  return entry;
};

/**
 * What a component is called and what its parameters are, for showing one that
 * is only known by its class name: a classifier plugged into another model, a
 * run's optimizer.
 */
export default function useComponentInfo(name?: string | null): ComponentInfo {
  const { language } = useTranslation().i18n;
  const [info, setInfo] = useState<ComponentInfo>({
    displayName: name ?? "",
    properties: {},
  });
  useEffect(() => {
    if (!name) {
      setInfo({ displayName: "", properties: {} });
      return undefined;
    }
    let active = true;
    loadInfo(name, language).then((value) => {
      if (active) setInfo(value);
    });
    return () => {
      active = false;
    };
  }, [name, language]);
  return info;
}
