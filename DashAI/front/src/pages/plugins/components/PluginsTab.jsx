import { Box, Button, Tab, Tabs, Typography } from "@mui/material";
import PropTypes from "prop-types";
import { Link } from "react-router-dom";
import { Update as UpdateIcon } from "@mui/icons-material";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import PluginsContent from "./PluginsContent";
import { updatePluginsDBFromPypi as updatePluginsFromPypi } from "../../../api/plugins";

function PluginsTab({
  tabs,
  pluginTags,
  loading,
  tabValue,
  searchQuery,
  refreshPluginsFlag,
  setRefreshPluginsFlag,
  selectedId,
  onSelect,
  onOpen,
  pending,
  onAction,
}) {
  const { t } = useTranslation(["plugins"]);
  const { enqueueSnackbar } = useSnackbar();
  const activeTab = tabs[Number(tabValue)] ?? tabs[0];

  const handleRefresh = async () => {
    setRefreshPluginsFlag(true);
    try {
      await updatePluginsFromPypi();
    } catch (error) {
      enqueueSnackbar(t("plugins:error.updatePlugins"), { variant: "error" });
    }
  };

  return (
    <Box sx={{ width: "100%" }}>
      <Box
        sx={{
          display: "flex",
          alignItems: "flex-start",
          justifyContent: "space-between",
          gap: 4,
          mb: 4,
        }}
      >
        <Box>
          <Typography variant="h4" component="h1">
            {t("plugins:label.pluginsModule")}
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
            {t("plugins:label.pluginsModuleSubtitle")}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            {t("plugins:label.rowHint")}
          </Typography>
        </Box>
        <Button
          variant="contained"
          size="small"
          onClick={handleRefresh}
          startIcon={<UpdateIcon />}
        >
          {t("plugins:button.refresh")}
        </Button>
      </Box>
      <Box sx={{ borderBottom: 1, borderColor: "divider", mb: 4 }}>
        <Tabs value={tabValue} aria-label="tabs">
          {tabs.map(({ label, to }, i) => (
            <Tab
              component={Link}
              key={to}
              label={label}
              value={i.toString()}
              to={to}
            />
          ))}
        </Tabs>
      </Box>
      <PluginsContent
        refreshPluginsFlag={refreshPluginsFlag}
        setRefreshPluginsFlag={setRefreshPluginsFlag}
        plugins={activeTab.plugins}
        pluginTags={pluginTags}
        loading={loading}
        searchQuery={searchQuery}
        selectedId={selectedId}
        onSelect={onSelect}
        onOpen={onOpen}
        pending={pending}
        onAction={onAction}
      />
    </Box>
  );
}

PluginsTab.propTypes = {
  tabs: PropTypes.arrayOf(
    PropTypes.shape({
      label: PropTypes.string.isRequired,
      plugins: PropTypes.array.isRequired,
      to: PropTypes.string.isRequired,
    }),
  ).isRequired,
  pluginTags: PropTypes.arrayOf(PropTypes.string).isRequired,
  loading: PropTypes.bool,
  tabValue: PropTypes.string.isRequired,
  searchQuery: PropTypes.string,
  refreshPluginsFlag: PropTypes.bool.isRequired,
  setRefreshPluginsFlag: PropTypes.func.isRequired,
  selectedId: PropTypes.number,
  onSelect: PropTypes.func.isRequired,
  onOpen: PropTypes.func.isRequired,
  pending: PropTypes.object.isRequired,
  onAction: PropTypes.func.isRequired,
};

export default PluginsTab;
