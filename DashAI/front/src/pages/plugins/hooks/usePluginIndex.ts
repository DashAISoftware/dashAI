import { useCallback, useEffect, useRef, useState } from "react";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import { getPlugins } from "../../../api/plugins";
import { PluginStatus, type IPlugin } from "../../../types/plugin";

export default function usePluginIndex() {
  const { t } = useTranslation(["plugins"]);
  const { enqueueSnackbar } = useSnackbar();
  const [plugins, setPlugins] = useState<IPlugin[]>([]);
  const [loading, setLoading] = useState(true);
  const mounted = useRef(true);

  const reload = useCallback(
    async ({ quiet = false }: { quiet?: boolean } = {}) => {
      try {
        const list = await getPlugins();
        if (mounted.current) setPlugins(list);
      } catch {
        if (!quiet)
          enqueueSnackbar(t("plugins:error.obtainPlugins"), {
            variant: "error",
          });
      } finally {
        if (mounted.current) setLoading(false);
      }
    },
    [enqueueSnackbar, t],
  );

  useEffect(() => {
    mounted.current = true;
    reload();
    return () => {
      mounted.current = false;
    };
  }, []);

  const installed = plugins.filter(
    (plugin) => plugin.status === PluginStatus.INSTALLED,
  );
  const available = plugins.filter(
    (plugin) => plugin.status === PluginStatus.REGISTERED,
  );

  return { plugins, installed, available, loading, reload };
}
