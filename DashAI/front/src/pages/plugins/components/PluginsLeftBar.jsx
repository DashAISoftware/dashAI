import PropTypes from "prop-types";
import { Box, CircularProgress, Divider, Typography } from "@mui/material";
import ViewModuleIcon from "@mui/icons-material/ViewModule";
import DownloadDoneIcon from "@mui/icons-material/DownloadDone";
import ExtensionIcon from "@mui/icons-material/Extension";
import { useTranslation } from "react-i18next";
import SideBar from "../../../components/threeSectionLayout/panelContainers/SideBar";
import SearchBar from "../../../components/threeSectionLayout/SearchBar";
import NewItemButton from "../../../components/threeSectionLayout/NewItemButton";
import PluginListSection from "./PluginListSection";

export const SEARCH_THRESHOLD = 10;

export default function PluginsLeftBar({
  installed,
  available,
  totalCount,
  loading,
  searchQuery,
  onSearchChange,
  selectedId,
  onSelect,
  onBack,
}) {
  const { t } = useTranslation(["plugins", "common"]);
  const emptyText = searchQuery
    ? t("plugins:label.noPluginsFound")
    : t("plugins:label.noPluginsToShow");

  return (
    <SideBar>
      <Box
        display="flex"
        flexDirection="column"
        flex={1}
        minHeight={0}
        sx={{ overflowY: "auto" }}
      >
        <Box
          p={4}
          sx={{
            height: "64px",
            display: "flex",
            alignItems: "center",
            flexShrink: 0,
          }}
        >
          <Typography variant="body1" color="textSecondary">
            {t("plugins:label.pluginsModule")}
          </Typography>
        </Box>
        {selectedId != null && (
          <Box px={4} pb={4} sx={{ height: "48px", flexShrink: 0 }}>
            <NewItemButton
              title={t("plugins:button.pluginsHub")}
              EndIcon={ViewModuleIcon}
              onClick={onBack}
            />
          </Box>
        )}
        {totalCount > SEARCH_THRESHOLD && (
          <Box px={4} pb={4}>
            <SearchBar
              placeholder={t("common:searchPlaceholder", "Search ...")}
              value={searchQuery}
              onChange={(event) => onSearchChange(event.target.value)}
            />
          </Box>
        )}
        <Divider sx={{ width: "90%", bgcolor: "divider", mx: "auto" }} />
        {loading ? (
          <Box sx={{ display: "flex", justifyContent: "center", py: 8 }}>
            <CircularProgress size={24} />
          </Box>
        ) : (
          <>
            <PluginListSection
              title={t("plugins:label.installed")}
              Icon={DownloadDoneIcon}
              plugins={installed}
              selectedId={selectedId}
              onSelect={onSelect}
              emptyText={emptyText}
            />
            <Divider sx={{ width: "90%", bgcolor: "divider", mx: "auto" }} />
            <PluginListSection
              title={t("plugins:label.available")}
              Icon={ExtensionIcon}
              plugins={available}
              selectedId={selectedId}
              onSelect={onSelect}
              emptyText={emptyText}
            />
          </>
        )}
      </Box>
    </SideBar>
  );
}

PluginsLeftBar.propTypes = {
  installed: PropTypes.array.isRequired,
  available: PropTypes.array.isRequired,
  totalCount: PropTypes.number.isRequired,
  loading: PropTypes.bool,
  searchQuery: PropTypes.string.isRequired,
  onSearchChange: PropTypes.func.isRequired,
  selectedId: PropTypes.number,
  onSelect: PropTypes.func.isRequired,
  onBack: PropTypes.func.isRequired,
};
