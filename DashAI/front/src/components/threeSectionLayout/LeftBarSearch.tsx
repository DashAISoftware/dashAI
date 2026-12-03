import { useState, type ChangeEvent, type KeyboardEvent } from "react";
import {
  Badge,
  Box,
  Checkbox,
  IconButton,
  InputBase,
  ListSubheader,
  Menu,
  MenuItem,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import SearchIcon from "@mui/icons-material/Search";
import CloseIcon from "@mui/icons-material/Close";
import TuneIcon from "@mui/icons-material/Tune";
import { useTranslation } from "react-i18next";

export interface FilterOption {
  value: string;
  label: string;
  count?: number;
}

export interface FilterGroup {
  key: string;
  label: string;
  options: FilterOption[];
}

export type ActiveFilters = Record<string, string[]>;

interface LeftBarSearchProps {
  placeholder?: string;
  value: string;
  onChange: (event: ChangeEvent<HTMLInputElement>) => void;
  groups?: FilterGroup[];
  active?: ActiveFilters;
  onActiveChange?: (next: ActiveFilters) => void;
}

export function countActive(active: ActiveFilters | undefined): number {
  return Object.values(active ?? {}).reduce(
    (total, values) => total + values.length,
    0,
  );
}

export function isShown(
  active: ActiveFilters,
  group: string,
  value: string,
): boolean {
  const values = active[group] ?? [];
  return values.length === 0 || values.includes(value);
}

export default function LeftBarSearch({
  placeholder,
  value,
  onChange,
  groups,
  active = {},
  onActiveChange,
}: LeftBarSearchProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const [focused, setFocused] = useState(false);
  const visibleGroups = (groups ?? []).filter(
    (group) => group.options.length > 0,
  );
  const activeCount = countActive(active);

  const clearQuery = () =>
    onChange({ target: { value: "" } } as ChangeEvent<HTMLInputElement>);

  const toggle = (group: string, option: string) => {
    const current = active[group] ?? [];
    const next = current.includes(option)
      ? current.filter((item) => item !== option)
      : [...current, option];
    onActiveChange?.({ ...active, [group]: next });
  };

  const chips = visibleGroups.flatMap((group) =>
    (active[group.key] ?? [])
      .map((selected) => {
        const option = group.options.find((item) => item.value === selected);
        return option
          ? { group: group.key, value: selected, label: option.label }
          : null;
      })
      .filter((chip): chip is { group: string; value: string; label: string } =>
        Boolean(chip),
      ),
  );

  return (
    <Box sx={{ flexShrink: 0 }}>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 1.5,
          px: 3,
          pt: 3,
          pb: chips.length ? 2 : 2.5,
        }}
      >
        <Box
          sx={{
            flex: 1,
            minWidth: 0,
            height: 36,
            display: "flex",
            alignItems: "center",
            gap: 2,
            pl: 2.5,
            pr: 1,
            borderRadius: `${theme.layout.radius.surface}px`,
            border: `1px solid ${
              focused ? theme.palette.primary.main : theme.palette.ui.border
            }`,
            bgcolor: focused ? "background.paper" : "background.box",
            boxShadow: focused
              ? `0 0 0 3px ${alpha(theme.palette.primary.main, 0.14)}`
              : "none",
            transition: `border-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}, box-shadow ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
          }}
        >
          <SearchIcon sx={{ fontSize: 18, color: "text.secondary" }} />
          <InputBase
            value={value}
            onChange={onChange}
            onFocus={() => setFocused(true)}
            onBlur={() => setFocused(false)}
            onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
              if (event.key === "Escape" && value) {
                event.stopPropagation();
                clearQuery();
              }
            }}
            placeholder={placeholder}
            inputProps={{ "aria-label": placeholder }}
            sx={{
              flex: 1,
              minWidth: 0,
              fontSize: 13,
              "& input::placeholder": { color: "text.secondary", opacity: 1 },
            }}
          />
          {value && (
            <IconButton
              size="small"
              aria-label={t("common:clearSearch")}
              onClick={clearQuery}
              sx={{ width: 24, height: 24 }}
            >
              <CloseIcon sx={{ fontSize: 15 }} />
            </IconButton>
          )}
        </Box>
        {visibleGroups.length > 0 && (
          <>
            <Tooltip title={t("common:filterList")}>
              <IconButton
                aria-label={t("common:filterList")}
                aria-haspopup="true"
                aria-expanded={Boolean(anchor)}
                onClick={(event) => setAnchor(event.currentTarget)}
                sx={{
                  width: 36,
                  height: 36,
                  flexShrink: 0,
                  borderRadius: `${theme.layout.radius.surface}px`,
                  border: `1px solid ${
                    activeCount || anchor
                      ? theme.palette.primary.main
                      : theme.palette.ui.border
                  }`,
                  color:
                    activeCount || anchor ? "primary.main" : "text.secondary",
                  bgcolor:
                    activeCount || anchor
                      ? alpha(theme.palette.primary.main, 0.1)
                      : "background.paper",
                }}
              >
                <Badge
                  badgeContent={activeCount}
                  color="primary"
                  invisible={activeCount === 0}
                  sx={{
                    "& .MuiBadge-badge": {
                      top: -6,
                      right: -6,
                      fontSize: 10,
                      height: 16,
                      minWidth: 16,
                    },
                  }}
                >
                  <TuneIcon sx={{ fontSize: 19 }} />
                </Badge>
              </IconButton>
            </Tooltip>
            <Menu
              anchorEl={anchor}
              open={Boolean(anchor)}
              onClose={() => setAnchor(null)}
              anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
              transformOrigin={{ vertical: "top", horizontal: "right" }}
              slotProps={{
                paper: {
                  sx: {
                    width: 272,
                    maxHeight: 520,
                    borderRadius: `${theme.layout.radius.sheet - 2}px`,
                  },
                },
                list: { dense: true },
              }}
            >
              {visibleGroups.flatMap((group) => [
                <ListSubheader
                  key={`${group.key}-header`}
                  sx={{
                    lineHeight: "32px",
                    bgcolor: "background.paper",
                    ...theme.typography.sectionLabel,
                    color: "text.secondary",
                  }}
                >
                  {group.label}
                </ListSubheader>,
                ...group.options.map((option) => {
                  const checked = (active[group.key] ?? []).includes(
                    option.value,
                  );
                  return (
                    <MenuItem
                      key={`${group.key}-${option.value}`}
                      onClick={() => toggle(group.key, option.value)}
                      role="menuitemcheckbox"
                      aria-checked={checked}
                      dense
                      sx={{ gap: 1, minHeight: 34 }}
                    >
                      <Checkbox
                        edge="start"
                        size="small"
                        checked={checked}
                        tabIndex={-1}
                        disableRipple
                        sx={{ p: 0.5 }}
                      />
                      <Typography
                        variant="body2"
                        sx={{ flex: 1, minWidth: 0 }}
                        noWrap
                      >
                        {option.label}
                      </Typography>
                      {option.count !== undefined && (
                        <Typography
                          variant="caption"
                          sx={{
                            fontFamily: '"Geist Mono", monospace',
                            color: "text.secondary",
                          }}
                        >
                          {option.count}
                        </Typography>
                      )}
                    </MenuItem>
                  );
                }),
              ])}
              {activeCount > 0 && (
                <Box
                  sx={{
                    px: 2,
                    pt: 1,
                    mt: 1,
                    borderTop: `1px solid ${theme.palette.divider}`,
                  }}
                >
                  <MenuItem
                    onClick={() => onActiveChange?.({})}
                    sx={{ color: "primary.main", fontWeight: 500 }}
                  >
                    {t("common:clearFilters")}
                  </MenuItem>
                </Box>
              )}
            </Menu>
          </>
        )}
      </Box>
      {chips.length > 0 && (
        <Box
          sx={{
            display: "flex",
            flexWrap: "wrap",
            gap: 1.5,
            px: 3,
            pb: 2.5,
          }}
        >
          {chips.map((chip) => (
            <Box
              key={`${chip.group}-${chip.value}`}
              component="span"
              sx={{
                height: 24,
                display: "inline-flex",
                alignItems: "center",
                gap: 0.5,
                pl: 2.5,
                pr: 0.5,
                borderRadius: 999,
                bgcolor: alpha(theme.palette.primary.main, 0.1),
                color: "primary.main",
                fontSize: 12,
                fontWeight: 500,
                maxWidth: "100%",
              }}
            >
              <Box
                component="span"
                sx={{
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                }}
              >
                {chip.label}
              </Box>
              <IconButton
                size="small"
                aria-label={`${t("common:removeFilter")} ${chip.label}`}
                onClick={() => toggle(chip.group, chip.value)}
                sx={{ width: 20, height: 20, color: "inherit" }}
              >
                <CloseIcon sx={{ fontSize: 14 }} />
              </IconButton>
            </Box>
          ))}
          <Box
            component="button"
            type="button"
            onClick={() => onActiveChange?.({})}
            sx={{
              height: 24,
              px: 1.5,
              border: "none",
              background: "none",
              cursor: "pointer",
              color: "text.secondary",
              fontSize: 12,
              fontFamily: "inherit",
              borderRadius: 999,
              "&:hover": { color: "text.primary" },
              "&:focus-visible": {
                outline: `2px solid ${theme.palette.primary.main}`,
              },
            }}
          >
            {t("common:clearFilters")}
          </Box>
        </Box>
      )}
    </Box>
  );
}
