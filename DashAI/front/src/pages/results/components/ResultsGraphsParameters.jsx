import React, { useMemo, useState } from "react";
import PropTypes from "prop-types";
import {
  Box,
  Button,
  ButtonBase,
  Checkbox,
  FormControlLabel,
  InputAdornment,
  Popover,
  TextField,
  Typography,
} from "@mui/material";
import { BarChart, ExpandLess, ExpandMore, Search } from "@mui/icons-material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { floatingPanelSx } from "../../../styles/surfaces";
import SubtitleMark from "../../../components/shared/logo/SubtitleMark";

function ResultsGraphsParameters({
  currentMetrics,
  selectedMetrics,
  handleToggleMetric,
  handleSelectAll,
  handleClearAll,
  labels = {},
}) {
  const { t } = useTranslation(["models", "common"]);
  const theme = useTheme();
  const [anchorEl, setAnchorEl] = useState(null);
  const [search, setSearch] = useState("");
  const open = Boolean(anchorEl);

  const filteredMetrics = useMemo(
    () =>
      currentMetrics.filter((metric) =>
        (labels[metric] ?? metric).toLowerCase().includes(search.toLowerCase()),
      ),
    [currentMetrics, search, labels],
  );

  const footerButtonSx = {
    px: 2,
    py: 1,
    fontSize: "subtitle2.fontSize",
    borderRadius: `${theme.layout.radius.control}px`,
    "&.Mui-disabled": { opacity: 0.5 },
    "&.Mui-focusVisible": {
      outline: `2px solid ${theme.palette.primary.main}`,
      outlineOffset: 1,
    },
    "@media (hover: hover)": { "&:hover": { bgcolor: "action.hover" } },
  };

  const handleClose = () => {
    setAnchorEl(null);
    setSearch("");
  };

  return (
    <>
      <Button
        onClick={(e) => setAnchorEl(e.currentTarget)}
        variant="outlined"
        size="small"
        disabled={currentMetrics.length === 0}
        startIcon={<BarChart fontSize="small" />}
        endIcon={
          open ? (
            <ExpandLess fontSize="small" />
          ) : (
            <ExpandMore fontSize="small" />
          )
        }
        sx={{
          textTransform: "none",
          color: "text.primary",
          borderColor: "divider",
        }}
      >
        {t("common:metrics")}
        <Box
          component="span"
          sx={{ ml: 1, color: "primary.main", fontWeight: 700 }}
        >
          {selectedMetrics.length}/{currentMetrics.length}
        </Box>
      </Button>

      <Popover
        open={open}
        anchorEl={anchorEl}
        onClose={handleClose}
        anchorOrigin={{ vertical: "bottom", horizontal: "left" }}
        transformOrigin={{ vertical: "top", horizontal: "left" }}
        slotProps={{
          paper: {
            sx: {
              ...floatingPanelSx(theme),
              mt: 1,
              width: 300,
              maxWidth: "calc(100vw - 32px)",
              overflow: "hidden",
            },
          },
        }}
      >
        <Box sx={{ px: 3, pt: 3 }}>
          <Typography
            variant="sectionLabel"
            component="h2"
            sx={{ display: "block", px: 1, pb: 2, color: "text.secondary" }}
          >
            <SubtitleMark inline />
            {t("common:metrics")}
          </Typography>
          <TextField
            fullWidth
            size="small"
            autoFocus
            placeholder={t("models:label.searchMetric")}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            InputProps={{
              startAdornment: (
                <InputAdornment position="start">
                  <Search fontSize="small" sx={{ color: "text.secondary" }} />
                </InputAdornment>
              ),
            }}
          />

          <Box sx={{ maxHeight: 260, overflowY: "auto", mt: 1.5, pb: 2 }}>
            {filteredMetrics.length === 0 ? (
              <Typography
                variant="body2"
                color="text.secondary"
                sx={{ p: 1, textAlign: "center" }}
              >
                {t("models:label.noMetricsAvailable")}
              </Typography>
            ) : (
              filteredMetrics.map((metric) => (
                <FormControlLabel
                  key={metric}
                  control={
                    <Checkbox
                      size="small"
                      checked={selectedMetrics.includes(metric)}
                      onChange={() => handleToggleMetric(metric)}
                    />
                  }
                  label={
                    <Typography variant="body2">
                      {labels[metric] ?? metric}
                    </Typography>
                  }
                  sx={{
                    display: "flex",
                    m: 0,
                    pr: 1,
                    width: "100%",
                    borderRadius: `${theme.layout.radius.control}px`,
                    "@media (hover: hover)": {
                      "&:hover": { bgcolor: "action.hover" },
                    },
                  }}
                />
              ))
            )}
          </Box>
        </Box>

        <Box
          sx={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            px: 2,
            py: 1.5,
            bgcolor: "background.box",
            borderTop: `1px solid ${theme.palette.divider}`,
          }}
        >
          <ButtonBase
            onClick={handleSelectAll}
            disabled={currentMetrics.length === 0}
            sx={{ ...footerButtonSx, color: "primary.main", fontWeight: 600 }}
          >
            {t("common:selectAll")}
          </ButtonBase>
          <ButtonBase
            onClick={handleClearAll}
            disabled={selectedMetrics.length === 0}
            sx={{ ...footerButtonSx, color: "text.secondary" }}
          >
            {t("common:clear")}
          </ButtonBase>
        </Box>
      </Popover>
    </>
  );
}

ResultsGraphsParameters.propTypes = {
  currentMetrics: PropTypes.array.isRequired,
  selectedMetrics: PropTypes.array.isRequired,
  handleToggleMetric: PropTypes.func.isRequired,
  handleSelectAll: PropTypes.func.isRequired,
  handleClearAll: PropTypes.func.isRequired,
  labels: PropTypes.objectOf(PropTypes.string),
};

export default ResultsGraphsParameters;
