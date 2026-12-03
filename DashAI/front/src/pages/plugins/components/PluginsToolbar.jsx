import React from "react";
import { Grid, Select, FormControl, InputLabel, MenuItem } from "@mui/material";
import PropTypes from "prop-types";
import { useTranslation } from "react-i18next";

function PluginsToolbar({
  type,
  handleTypeChange,
  sortBy,
  handleSortByChange,
  pluginTags,
}) {
  const { t } = useTranslation(["plugins", "common"]);

  const sortByValues = [
    { value: "latest", label: t("plugins:label.latest") },
    { value: "oldest", label: t("plugins:label.oldest") },
  ];

  return (
    <Grid container justifyContent={"space-between"} paddingBottom={4}>
      <Grid container size={{ xs: 8 }} spacing={4}>
        <Grid>
          <FormControl variant="outlined" sx={{ minWidth: 120 }}>
            <InputLabel id="select-type-label">
              {t("plugins:label.tags")}
            </InputLabel>
            <Select
              id="select-type"
              value={type}
              onChange={handleTypeChange}
              label={t("common:type")}
              autoWidth
            >
              <MenuItem key={""} value={""}>
                {t("common:none")}
              </MenuItem>
              {pluginTags.map((pluginTag) => (
                <MenuItem key={pluginTag} value={pluginTag}>
                  {pluginTag}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
        </Grid>
      </Grid>
      <Grid
        container
        size={{ xs: 4 }}
        spacing={4}
        display={"flex"}
        alignItems={"center"}
        justifyContent={"flex-end"}
      >
        <Grid>
          <FormControl variant="outlined" sx={{ minWidth: 120 }}>
            <InputLabel id="select-sort-by-label">
              {t("common:sortBy")}
            </InputLabel>
            <Select
              id="select-sort-by"
              value={sortBy}
              onChange={handleSortByChange}
              label={t("common:sortBy")}
            >
              {sortByValues.map((sortByValue) => (
                <MenuItem key={sortByValue.value} value={sortByValue.value}>
                  {sortByValue.label}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
        </Grid>
      </Grid>
    </Grid>
  );
}

PluginsToolbar.propTypes = {
  type: PropTypes.string.isRequired,
  handleTypeChange: PropTypes.func.isRequired,
  sortBy: PropTypes.string.isRequired,
  handleSortByChange: PropTypes.func.isRequired,
  pluginTags: PropTypes.array.isRequired,
};

export default PluginsToolbar;
