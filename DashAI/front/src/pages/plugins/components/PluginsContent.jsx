import PluginsToolbar from "./PluginsToolbar";
import PropTypes from "prop-types";
import { Grid, Typography, Card } from "@mui/material";
import PluginRowList from "./PluginRowList";
import usePluginsContent from "../hooks/usePluginsContent";
import CircularProgress from "@mui/material/CircularProgress";
import { useTranslation } from "react-i18next";

/**
 * component to render tab content: toolbar and plugins grid
 * @param {object} plugins plugins to show
 * @param {string[]} pluginTags
 * @param {boolean} refreshPluginsFlag
 * @param {function} setRefreshPluginsFlag
 * @param {boolean} loading
 * @returns
 */
function PluginsContent({
  plugins,
  pluginTags,
  refreshPluginsFlag,
  setRefreshPluginsFlag,
  loading,
  searchQuery,
  selectedId,
  onSelect,
  onOpen,
  pending,
  onAction,
}) {
  const { pluginsToShow, type, handleTypeChange, sortBy, handleSortByChange } =
    usePluginsContent({ plugins, searchQuery });

  const { t } = useTranslation(["plugins"]);

  return (
    <>
      <PluginsToolbar
        type={type}
        handleTypeChange={handleTypeChange}
        sortBy={sortBy}
        handleSortByChange={handleSortByChange}
        pluginTags={pluginTags}
      />

      {/* Loading */}
      {loading && (
        <Grid size={{ xs: 12 }} height={"218px"}>
          <Card
            sx={{
              height: "100%",
              display: "flex",
              justifyContent: "center",
              alignItems: "center",
            }}
          >
            <CircularProgress />
          </Card>
        </Grid>
      )}

      {/* No plugins */}
      {!loading && !pluginsToShow.length && (
        <Grid size={{ xs: 12 }} height={"218px"}>
          <Card
            sx={{
              height: "100%",
              display: "flex",
              justifyContent: "center",
              alignItems: "center",
            }}
          >
            <Typography variant="body1">
              {t("plugins:label.noPluginsToShow")}
            </Typography>
          </Card>
        </Grid>
      )}

      {!loading && !!pluginsToShow.length && (
        <PluginRowList
          plugins={pluginsToShow}
          selectedId={selectedId}
          onSelect={onSelect}
          onOpen={onOpen}
          pending={pending}
          onAction={onAction}
        />
      )}
    </>
  );
}

PluginsContent.propTypes = {
  plugins: PropTypes.arrayOf(
    PropTypes.shape({
      id: PropTypes.number.isRequired,
      name: PropTypes.string.isRequired,
      author: PropTypes.string.isRequired,
      tags: PropTypes.arrayOf(
        PropTypes.shape({
          id: PropTypes.number.isRequired,
          name: PropTypes.string.isRequired,
          plugin_id: PropTypes.number.isRequired,
        }),
      ),
      status: PropTypes.oneOf([0, 1, 2, 3]).isRequired,
      summary: PropTypes.string.isRequired,
      description: PropTypes.string.isRequired,
      description_content_type: PropTypes.string.isRequired,
      created: PropTypes.string.isRequired,
      last_modified: PropTypes.string.isRequired,
    }),
  ).isRequired,
  refreshPluginsFlag: PropTypes.bool.isRequired,
  setRefreshPluginsFlag: PropTypes.func.isRequired,
  pluginTags: PropTypes.arrayOf(PropTypes.string).isRequired,
  searchQuery: PropTypes.string,
  selectedId: PropTypes.number,
  onSelect: PropTypes.func.isRequired,
  onOpen: PropTypes.func.isRequired,
  pending: PropTypes.object.isRequired,
  onAction: PropTypes.func.isRequired,
};

export default PluginsContent;
