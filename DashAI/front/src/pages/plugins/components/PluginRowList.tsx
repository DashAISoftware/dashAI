import { Tooltip } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import VerifiedIcon from "@mui/icons-material/Verified";
import { useTranslation } from "react-i18next";
import { SpecStatus } from "../../../components/shared/SpecSheet";
import RowActionButton from "../../../components/shared/RowActionButton";
import SelectableRowList, {
  RowListAction,
  RowListMono,
  RowListName,
  RowListText,
} from "../../../components/shared/SelectableRowList";
import type { IPlugin } from "../../../types/plugin";
import {
  isPluginInstalled,
  pluginDisplayName,
  pluginHasUpdate,
  pluginVersion,
  type PluginAction,
} from "../pluginUtils";

const COLUMNS = "minmax(0, 1.3fr) minmax(0, 2fr) 76px 120px";

interface RowActionProps {
  plugin: IPlugin;
  pending?: PluginAction;
  onAction: (plugin: IPlugin, action: PluginAction) => void;
}

function RowAction({ plugin, pending, onAction }: RowActionProps) {
  const theme = useTheme();
  const { t } = useTranslation(["plugins"]);

  if (pending) {
    const labels: Record<PluginAction, string> = {
      install: t("plugins:label.installing"),
      uninstall: t("plugins:label.uninstalling"),
      update: t("plugins:label.updating"),
    };
    return (
      <RowActionButton busy onClick={() => onAction(plugin, pending)}>
        {labels[pending]}
      </RowActionButton>
    );
  }

  if (pluginHasUpdate(plugin)) {
    return (
      <RowActionButton onClick={() => onAction(plugin, "update")}>
        {t("plugins:button.update")}
      </RowActionButton>
    );
  }

  if (isPluginInstalled(plugin)) {
    return (
      <SpecStatus
        label={t("plugins:label.installedState")}
        tone={theme.palette.success.main}
      />
    );
  }

  return (
    <RowActionButton onClick={() => onAction(plugin, "install")}>
      {t("plugins:button.install")}
    </RowActionButton>
  );
}

interface PluginRowListProps {
  plugins: IPlugin[];
  selectedId: number | null;
  onSelect: (plugin: IPlugin) => void;
  onOpen: (plugin: IPlugin) => void;
  pending: Record<number, PluginAction>;
  onAction: (plugin: IPlugin, action: PluginAction) => void;
}

export default function PluginRowList({
  plugins,
  selectedId,
  onSelect,
  onOpen,
  pending,
  onAction,
}: PluginRowListProps) {
  const { t } = useTranslation(["plugins", "common"]);

  const headers = [
    t("common:name"),
    t("plugins:label.summary"),
    t("plugins:label.versionColumn"),
    "",
  ];

  return (
    <SelectableRowList
      rows={plugins}
      rowKey={(plugin) => plugin.id}
      columns={COLUMNS}
      headers={headers}
      ariaLabel={t("common:plugins")}
      selectedKey={selectedId}
      onSelect={onSelect}
      onOpen={onOpen}
      renderCells={(plugin, selected) => {
        const version = pluginVersion(plugin);
        return (
          <>
            <RowListName
              name={pluginDisplayName(plugin)}
              selected={selected}
              adornment={
                plugin.verified && (
                  <Tooltip title={t("plugins:label.verified")} placement="top">
                    <VerifiedIcon
                      aria-label={t("plugins:label.verifiedShort")}
                      sx={{
                        fontSize: 15,
                        flexShrink: 0,
                        color: "primary.main",
                      }}
                    />
                  </Tooltip>
                )
              }
            />
            <RowListText text={plugin.summary} />
            <RowListMono text={version ? `v${version}` : ""} />
            <RowListAction>
              <RowAction
                plugin={plugin}
                pending={pending[plugin.id]}
                onAction={onAction}
              />
            </RowListAction>
          </>
        );
      }}
    />
  );
}
