import PropTypes from "prop-types";
import { Box, CircularProgress, Divider } from "@mui/material";
import DownloadDoneIcon from "@mui/icons-material/DownloadDone";
import { useTranslation } from "react-i18next";
import SideBar from "../../../components/threeSectionLayout/panelContainers/SideBar";
import LeftBarSearch from "../../../components/threeSectionLayout/LeftBarSearch";
import PluginListSection from "./PluginListSection";

export default function PluginsLeftBar({
  installed,
  loading,
  searchQuery,
  onSearchChange,
  selectedId,
  onSelect,
}) {
  const { t } = useTranslation(["plugins", "common"]);
  const emptyText = searchQuery
    ? t("plugins:label.noPluginsFound")
    : t("plugins:label.noInstalledPlugins");

  return (
    <SideBar>
      <Box
        display="flex"
        flexDirection="column"
        flex={1}
        minHeight={0}
        sx={{ overflowY: "auto" }}
      >
        <LeftBarSearch
          placeholder={t("plugins:label.searchPlugins")}
          value={searchQuery}
          onChange={(event) => onSearchChange(event.target.value)}
        />
        <Divider sx={{ width: "90%", bgcolor: "divider", mx: "auto" }} />
        {loading ? (
          <Box sx={{ display: "flex", justifyContent: "center", py: 8 }}>
            <CircularProgress size={24} />
          </Box>
        ) : (
          <PluginListSection
            title={t("plugins:label.installed")}
            Icon={DownloadDoneIcon}
            plugins={installed}
            selectedId={selectedId}
            onSelect={onSelect}
            emptyText={emptyText}
          />
        )}
      </Box>
    </SideBar>
  );
}

PluginsLeftBar.propTypes = {
  installed: PropTypes.array.isRequired,
  loading: PropTypes.bool,
  searchQuery: PropTypes.string.isRequired,
  onSearchChange: PropTypes.func.isRequired,
  selectedId: PropTypes.number,
  onSelect: PropTypes.func.isRequired,
};
