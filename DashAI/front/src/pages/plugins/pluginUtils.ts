import { PluginStatus, type IPlugin } from "../../types/plugin";

export type PluginAction = "install" | "uninstall" | "update";

export type PluginFilters = Record<string, string[]>;

export const VERIFIED_FILTER = "verified";
export const TAG_FILTER = "tags";

export function pluginDisplayName(plugin: Pick<IPlugin, "name">): string {
  return plugin.name.replace(/^dashai-/, "");
}

export function isPluginInstalled(plugin: Pick<IPlugin, "status">): boolean {
  return plugin.status === PluginStatus.INSTALLED;
}

export function pluginHasUpdate(
  plugin: Pick<IPlugin, "status" | "installed_version" | "lastest_version">,
): boolean {
  return (
    isPluginInstalled(plugin) &&
    Boolean(plugin.installed_version) &&
    Boolean(plugin.lastest_version) &&
    plugin.installed_version !== plugin.lastest_version
  );
}

export interface PluginLicense {
  name: string | null;
}

export function pluginLicense(
  plugin: Pick<IPlugin, "license">,
): PluginLicense | null {
  if (typeof plugin.license !== "string") return null;
  const name = plugin.license.trim();
  return { name: name && name !== "Unknown" ? name : null };
}

export function pluginTagNames(plugin: Pick<IPlugin, "tags">): string[] {
  return (plugin.tags ?? []).map((tag) => tag.name);
}

function normalize(text: string): string {
  return text.toLowerCase().replace(/-/g, " ");
}

export function pluginMatches(
  plugin: IPlugin,
  query: string,
  filters: PluginFilters,
): boolean {
  if (query && !normalize(plugin.name).includes(normalize(query.trim())))
    return false;
  if ((filters[VERIFIED_FILTER] ?? []).length > 0 && !plugin.verified)
    return false;
  const tags = filters[TAG_FILTER] ?? [];
  if (
    tags.length > 0 &&
    !pluginTagNames(plugin).some((tag) => tags.includes(tag))
  )
    return false;
  return true;
}

export function pluginVersion(plugin: IPlugin): string {
  return (
    (isPluginInstalled(plugin)
      ? plugin.installed_version
      : plugin.lastest_version) || ""
  );
}
