import { useState } from "react";
import PropTypes from "prop-types";
import {
  Badge,
  Box,
  Checkbox,
  IconButton,
  ListItemIcon,
  ListItemText,
  Menu,
  MenuItem,
  Tooltip,
} from "@mui/material";
import FilterListIcon from "@mui/icons-material/FilterList";
import { useTranslation } from "react-i18next";
import SearchBar from "./SearchBar";

export default function LeftBarSearch({
  placeholder,
  value,
  onChange,
  filters,
  activeFilters,
  onFiltersChange,
}) {
  const { t } = useTranslation(["common"]);
  const [anchor, setAnchor] = useState(null);
  const hasFilters = Array.isArray(filters) && filters.length > 0;
  const active = activeFilters ?? [];

  const toggleFilter = (filterValue) => {
    const next = active.includes(filterValue)
      ? active.filter((item) => item !== filterValue)
      : [...active, filterValue];
    onFiltersChange?.(next);
  };

  return (
    <Box
      px={4}
      sx={{
        height: "64px",
        flexShrink: 0,
        display: "flex",
        alignItems: "center",
        gap: 1,
      }}
    >
      <SearchBar placeholder={placeholder} value={value} onChange={onChange} />
      {hasFilters && (
        <>
          <Tooltip title={t("common:filterList")}>
            <IconButton
              size="small"
              aria-label={t("common:filterList")}
              onClick={(event) => setAnchor(event.currentTarget)}
            >
              <Badge
                color="primary"
                variant="dot"
                invisible={active.length === 0}
              >
                <FilterListIcon fontSize="small" />
              </Badge>
            </IconButton>
          </Tooltip>
          <Menu
            anchorEl={anchor}
            open={Boolean(anchor)}
            onClose={() => setAnchor(null)}
            anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
            transformOrigin={{ vertical: "top", horizontal: "right" }}
          >
            {filters.map((filter) => (
              <MenuItem
                key={filter.value}
                dense
                onClick={() => toggleFilter(filter.value)}
              >
                <ListItemIcon>
                  <Checkbox
                    edge="start"
                    size="small"
                    disableRipple
                    checked={active.includes(filter.value)}
                    tabIndex={-1}
                  />
                </ListItemIcon>
                <ListItemText primary={filter.label} />
              </MenuItem>
            ))}
          </Menu>
        </>
      )}
    </Box>
  );
}

LeftBarSearch.propTypes = {
  placeholder: PropTypes.string,
  value: PropTypes.string.isRequired,
  onChange: PropTypes.func.isRequired,
  filters: PropTypes.arrayOf(
    PropTypes.shape({
      value: PropTypes.string.isRequired,
      label: PropTypes.string.isRequired,
    }),
  ),
  activeFilters: PropTypes.arrayOf(PropTypes.string),
  onFiltersChange: PropTypes.func,
};
