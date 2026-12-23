import { useCallback, useEffect, useRef, useState } from "react";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import { getComponents } from "../../../api/component";
import { updatePlugin, upgradePlugin } from "../../../api/plugins";
import { getApiDetail as getApiDetailJs } from "../../../utils/apiError";
import type { IComponent } from "../../../types/component";
import { PluginStatus, type IPlugin } from "../../../types/plugin";
import { pluginDisplayName, type PluginAction } from "../pluginUtils";

const getApiDetail = getApiDetailJs as unknown as (
  error: unknown,
  fallback?: string,
) => string;

export type PluginActionPhase = "confirm" | "working" | "done" | "error";

export interface PluginActionState {
  plugin: IPlugin;
  action: PluginAction;
  phase: PluginActionPhase;
  error?: string;
  added?: IComponent[];
  removed?: IComponent[];
}

interface UsePluginActionsOptions {
  onChanged: (plugin: IPlugin, action: PluginAction) => void;
}

const SUCCESS_KEYS: Record<PluginAction, string> = {
  install: "plugins:message.installed",
  uninstall: "plugins:message.uninstalled",
  update: "plugins:message.updated",
};

const FAILURE_KEYS: Record<PluginAction, string> = {
  install: "plugins:error.install",
  uninstall: "plugins:error.uninstall",
  update: "plugins:error.update",
};

async function componentList(): Promise<IComponent[]> {
  try {
    return await getComponents();
  } catch {
    return [];
  }
}

function request(plugin: IPlugin, action: PluginAction) {
  const id = String(plugin.id);
  if (action === "install") return updatePlugin(id, PluginStatus.INSTALLED);
  if (action === "uninstall") return updatePlugin(id, PluginStatus.REGISTERED);
  return upgradePlugin(id);
}

export default function usePluginActions({
  onChanged,
}: UsePluginActionsOptions) {
  const { t } = useTranslation(["plugins"]);
  const { enqueueSnackbar } = useSnackbar();
  const [dialog, setDialog] = useState<PluginActionState | null>(null);
  const [pending, setPending] = useState<Record<number, PluginAction>>({});
  const dialogRef = useRef<PluginActionState | null>(null);
  const onChangedRef = useRef(onChanged);

  useEffect(() => {
    dialogRef.current = dialog;
  }, [dialog]);

  useEffect(() => {
    onChangedRef.current = onChanged;
  }, [onChanged]);

  const showing = (plugin: IPlugin, action: PluginAction) =>
    dialogRef.current?.plugin.id === plugin.id &&
    dialogRef.current.action === action;

  const run = useCallback(
    async (plugin: IPlugin, action: PluginAction) => {
      const name = pluginDisplayName(plugin);
      setPending((previous) => ({ ...previous, [plugin.id]: action }));
      setDialog((current) =>
        current && current.plugin.id === plugin.id
          ? { ...current, phase: "working", error: undefined }
          : current,
      );
      const before = await componentList();
      try {
        const updated = await request(plugin, action);
        const after = await componentList();
        const beforeNames = new Set(before.map((item) => item.name));
        const afterNames = new Set(after.map((item) => item.name));
        const added = after.filter((item) => !beforeNames.has(item.name));
        const removed = before.filter((item) => !afterNames.has(item.name));
        onChangedRef.current(plugin, action);
        if (showing(plugin, action)) {
          setDialog((current) =>
            current && current.plugin.id === plugin.id
              ? {
                  ...current,
                  plugin: { ...current.plugin, ...updated },
                  phase: "done",
                  added,
                  removed,
                }
              : current,
          );
        } else {
          enqueueSnackbar(
            t(SUCCESS_KEYS[action], {
              name,
              version: updated?.installed_version ?? "",
            }),
            { variant: "success" },
          );
        }
      } catch (error) {
        const reason = getApiDetail(error, t("plugins:error.noAnswer"));
        if (showing(plugin, action)) {
          setDialog((current) =>
            current && current.plugin.id === plugin.id
              ? { ...current, phase: "error", error: reason }
              : current,
          );
        } else {
          enqueueSnackbar(`${t(FAILURE_KEYS[action], { name })}: ${reason}`, {
            variant: "error",
          });
        }
      } finally {
        setPending((previous) => {
          const next = { ...previous };
          delete next[plugin.id];
          return next;
        });
      }
    },
    [enqueueSnackbar, t],
  );

  const ask = useCallback(
    (plugin: IPlugin, action: PluginAction) =>
      setDialog({
        plugin,
        action,
        phase: pending[plugin.id] === action ? "working" : "confirm",
      }),
    [pending],
  );

  const confirm = useCallback(() => {
    const current = dialogRef.current;
    if (current) run(current.plugin, current.action);
  }, [run]);

  const close = useCallback(() => setDialog(null), []);

  return { dialog, pending, ask, confirm, close };
}
