import {
  useEffect,
  useMemo,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import {
  Box,
  Collapse,
  IconButton,
  InputBase,
  Stack,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import SearchIcon from "@mui/icons-material/Search";
import CloseIcon from "@mui/icons-material/Close";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import KeyIcon from "@mui/icons-material/VpnKeyOutlined";
import { useTranslation } from "react-i18next";
import {
  ComponentDownloadControl,
  CredentialsDialog,
  TagBadges,
  getComponentCredentialState,
  useCredentialStatuses,
  type PickableComponent,
} from "./componentTypes";

const ALL_CATEGORY = "All";
const SEARCH_THRESHOLD = 10;

const getLabel = (component: PickableComponent) =>
  component.display_name || component.name;
const getDescription = (component: PickableComponent, fallback = "") =>
  component.description ?? fallback;

interface ComponentSelectorProps {
  components: PickableComponent[];
  selected?: PickableComponent | null;
  onSelect: (component: PickableComponent) => void;
  categoryKey?: string;
  searchPlaceholder?: string;
  emptyText?: string;
  getIcon?: (component: PickableComponent) => ReactNode;
  flat?: boolean;
  showFooter?: boolean;
  tourDataFor?: string | null;
  tourDataMatchFn?: ((component: PickableComponent) => boolean) | null;
  onDownloadChange?:
    ((component: PickableComponent, isDownloaded: boolean) => void) | null;
}

export default function ComponentSelector({
  components,
  selected = null,
  onSelect,
  categoryKey = "type",
  searchPlaceholder,
  emptyText,
  getIcon,
  flat = false,
  showFooter = true,
  tourDataFor = null,
  tourDataMatchFn = null,
  onDownloadChange = null,
}: ComponentSelectorProps) {
  const theme = useTheme();
  const { radius, motion, dash } = theme.layout;
  const { t } = useTranslation(["custom", "credentials", "common"]);
  const { statuses, loaded } = useCredentialStatuses();
  const [search, setSearch] = useState("");
  const [activeCategory, setActiveCategory] = useState(ALL_CATEGORY);
  const [credentialsOpen, setCredentialsOpen] = useState(false);

  const categoryOf = (component: PickableComponent) => {
    const value = component[categoryKey];
    return typeof value === "string" && value ? value : null;
  };

  const categories = useMemo(() => {
    const set = new Set<string>();
    components.forEach((component) => {
      const category = categoryOf(component);
      if (category) set.add(category);
    });
    return [ALL_CATEGORY, ...Array.from(set).sort()];
  }, [components, categoryKey]);

  const [expanded, setExpanded] = useState<Set<string>>(
    () => new Set(categories),
  );
  useEffect(() => setExpanded(new Set(categories)), [categories]);

  const toggleCategory = (category: string) =>
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(category)) next.delete(category);
      else next.add(category);
      return next;
    });

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return components.filter((component) => {
      if (
        activeCategory !== ALL_CATEGORY &&
        categoryOf(component) !== activeCategory
      )
        return false;
      if (!query) return true;
      return (
        getLabel(component).toLowerCase().includes(query) ||
        getDescription(component, t("custom:noDescriptionAvailable"))
          .toLowerCase()
          .includes(query)
      );
    });
  }, [components, search, activeCategory, categoryKey, t]);

  const grouped = useMemo(() => {
    const groups: Record<string, PickableComponent[]> = {};
    filtered.forEach((component) => {
      const category = categoryOf(component) ?? "Other";
      (groups[category] ??= []).push(component);
    });
    return groups;
  }, [filtered, categoryKey]);

  const counts = useMemo(() => {
    const map: Record<string, number> = {};
    components.forEach((component) => {
      const category = categoryOf(component);
      if (category) map[category] = (map[category] || 0) + 1;
    });
    return map;
  }, [components, categoryKey]);

  const categoryLabel = (category: string) =>
    category === ALL_CATEGORY ? t("common:all") : category;

  const renderCard = (component: PickableComponent) => {
    const isSelected = selected?.name === component.name;
    const icon = getIcon?.(component);
    const {
      optionalCredentials,
      locked,
      requiredPlatforms,
      optionalPlatforms,
    } = getComponentCredentialState(component, statuses, loaded);
    const requiresDownload = Boolean(component.metadata?.requires_download);
    const tags = component.metadata?.tags ?? [];
    const notReady = locked || (requiresDownload && !component.downloaded);
    const tourTarget =
      tourDataFor &&
      (tourDataMatchFn
        ? tourDataMatchFn(component)
        : component.name.toLowerCase().includes("csv"));

    return (
      <Box
        key={component.name}
        role="button"
        tabIndex={0}
        aria-pressed={isSelected}
        data-tour={tourTarget ? tourDataFor : undefined}
        onClick={() => onSelect(component)}
        onKeyDown={(event: KeyboardEvent<HTMLDivElement>) => {
          if (event.target !== event.currentTarget) return;
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            onSelect(component);
          }
        }}
        sx={{
          position: "relative",
          display: "flex",
          flexDirection: "column",
          gap: 2.5,
          p: 3.5,
          cursor: "pointer",
          borderRadius: `${radius.surface}px`,
          border: `1px solid ${
            isSelected ? theme.palette.primary.main : theme.palette.ui.borderMed
          }`,
          bgcolor: isSelected
            ? alpha(theme.palette.primary.main, 0.06)
            : "background.paper",
          boxShadow: isSelected
            ? `0 0 0 3px ${alpha(theme.palette.primary.main, 0.12)}`
            : "none",
          transition: `border-color ${motion.base} ${motion.easing}, transform ${motion.base} ${motion.easing}, box-shadow ${motion.base} ${motion.easing}`,
          "&::before": {
            content: '""',
            position: "absolute",
            top: -1,
            left: 16,
            width: isSelected ? 28 : 0,
            height: 3,
            bgcolor: "primary.main",
            transform: `skewY(${dash.slope})`,
            transformOrigin: "left top",
            transition: `width ${motion.slow} ${motion.easing}`,
          },
          "&:hover": {
            borderColor: isSelected
              ? theme.palette.primary.main
              : alpha(theme.palette.primary.main, 0.5),
            transform: "translateY(-1px)",
          },
          "&:focus-visible": {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: 2,
          },
        }}
      >
        <Box
          sx={{
            display: "flex",
            gap: 3,
            alignItems: "flex-start",
            opacity: notReady ? 0.6 : 1,
          }}
        >
          {icon && (
            <Box
              sx={{
                width: 36,
                height: 36,
                flexShrink: 0,
                borderRadius: `${radius.surface}px`,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                color: isSelected ? "primary.contrastText" : "text.primary",
                bgcolor: isSelected ? "primary.main" : "action.hover",
              }}
            >
              {icon}
            </Box>
          )}
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography noWrap sx={{ fontSize: 14, fontWeight: 600 }}>
              {getLabel(component)}
            </Typography>
            <Typography
              sx={{
                mt: 0.5,
                fontSize: 12.5,
                lineHeight: 1.45,
                color: "text.secondary",
                display: "-webkit-box",
                WebkitLineClamp: 2,
                WebkitBoxOrient: "vertical",
                overflow: "hidden",
              }}
            >
              {getDescription(component, t("custom:noDescriptionAvailable"))}
            </Typography>
            <TagBadges tags={tags} sx={{ mt: 2 }} />
          </Box>
          <Stack
            direction="row"
            spacing={1}
            alignItems="center"
            sx={{ flexShrink: 0 }}
          >
            {(locked || optionalCredentials.length > 0) && (
              <Tooltip
                title={
                  locked
                    ? t("credentials:requiredTooltip", {
                        platform: requiredPlatforms,
                      })
                    : t("credentials:optionalTooltip", {
                        platform: optionalPlatforms,
                      })
                }
              >
                <IconButton
                  size="small"
                  color={locked ? "warning" : "default"}
                  aria-label={t("credentials:manage")}
                  onClick={(event) => {
                    event.stopPropagation();
                    setCredentialsOpen(true);
                  }}
                >
                  <KeyIcon fontSize="small" />
                </IconButton>
              </Tooltip>
            )}
            {isSelected && <CheckCircleIcon fontSize="small" color="primary" />}
          </Stack>
        </Box>
        {requiresDownload && (
          <Box
            onClick={(event) => event.stopPropagation()}
            sx={{ display: "inline-flex", alignSelf: "flex-start" }}
          >
            <ComponentDownloadControl
              component={component}
              onStatusChange={(isDownloaded) =>
                onDownloadChange?.(component, isDownloaded)
              }
            />
          </Box>
        )}
      </Box>
    );
  };

  const cardGrid = (items: PickableComponent[]) => (
    <Box
      sx={{
        display: "grid",
        gap: 3,
        gridTemplateColumns: {
          xs: "1fr",
          md: "repeat(2, minmax(0, 1fr))",
          xl: "repeat(3, minmax(0, 1fr))",
        },
      }}
    >
      {items.map(renderCard)}
    </Box>
  );

  const emptyState = (
    <Box sx={{ textAlign: "center", py: 12, color: "text.secondary" }}>
      <SearchIcon sx={{ fontSize: 40, opacity: 0.4, mb: 2 }} />
      <Typography variant="body2">
        {emptyText ?? t("custom:noItemsFound")}
      </Typography>
      <Typography variant="caption" sx={{ opacity: 0.8 }}>
        {t("custom:tryAdjustingSearch")}
      </Typography>
    </Box>
  );

  return (
    <Stack direction="column" sx={{ height: "100%", minHeight: 0 }} spacing={4}>
      {components.length > SEARCH_THRESHOLD && (
        <Box
          sx={{
            height: 38,
            display: "flex",
            alignItems: "center",
            gap: 2,
            pl: 3,
            pr: 1,
            borderRadius: `${radius.surface}px`,
            border: `1px solid ${theme.palette.ui.borderMed}`,
            bgcolor: "background.box",
            "&:focus-within": {
              bgcolor: "background.paper",
              borderColor: theme.palette.primary.main,
              boxShadow: `0 0 0 3px ${alpha(theme.palette.primary.main, 0.14)}`,
            },
          }}
        >
          <SearchIcon sx={{ fontSize: 18, color: "text.secondary" }} />
          <InputBase
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Escape" && search) {
                event.stopPropagation();
                setSearch("");
              }
            }}
            placeholder={searchPlaceholder ?? t("custom:search")}
            inputProps={{
              "aria-label": searchPlaceholder ?? t("custom:search"),
            }}
            sx={{ flex: 1, fontSize: 13.5 }}
          />
          {search && (
            <IconButton
              size="small"
              aria-label={t("common:clearSearch")}
              onClick={() => setSearch("")}
            >
              <CloseIcon sx={{ fontSize: 16 }} />
            </IconButton>
          )}
        </Box>
      )}

      {!flat && (
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1.5 }}>
          {categories.map((category) => {
            const active = activeCategory === category;
            const count =
              category === ALL_CATEGORY ? components.length : counts[category];
            return (
              <Box
                key={category}
                component="button"
                type="button"
                aria-pressed={active}
                onClick={() => setActiveCategory(category)}
                sx={{
                  height: 30,
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 1.5,
                  px: 3,
                  borderRadius: 999,
                  border: `1px solid ${
                    active
                      ? theme.palette.primary.main
                      : theme.palette.ui.borderMed
                  }`,
                  bgcolor: active
                    ? theme.palette.primary.main
                    : "background.paper",
                  color: active
                    ? theme.palette.primary.contrastText
                    : "text.primary",
                  font: "inherit",
                  fontSize: 12.5,
                  fontWeight: 500,
                  cursor: "pointer",
                  "&:hover": { borderColor: theme.palette.primary.main },
                  "&:focus-visible": {
                    outline: `2px solid ${theme.palette.primary.main}`,
                    outlineOffset: 2,
                  },
                }}
              >
                {categoryLabel(category)}
                <Box
                  component="span"
                  sx={{
                    fontFamily: '"Geist Mono", monospace',
                    fontSize: 11,
                    opacity: 0.8,
                  }}
                >
                  {count}
                </Box>
              </Box>
            );
          })}
        </Box>
      )}

      <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", pr: 1, pb: 1 }}>
        {flat ? (
          filtered.length === 0 ? (
            emptyState
          ) : (
            cardGrid(filtered)
          )
        ) : (
          <Stack spacing={4}>
            {Object.entries(grouped).map(([category, items]) => {
              const open = expanded.has(category);
              return (
                <Box key={category}>
                  <Box
                    component="button"
                    type="button"
                    aria-expanded={open}
                    onClick={() => toggleCategory(category)}
                    sx={{
                      width: "100%",
                      display: "flex",
                      alignItems: "center",
                      gap: 2,
                      py: 1.5,
                      px: 0,
                      border: "none",
                      background: "none",
                      color: "text.secondary",
                      cursor: "pointer",
                      font: "inherit",
                      "&:hover": { color: "text.primary" },
                      "&:focus-visible": {
                        outline: `2px solid ${theme.palette.primary.main}`,
                        borderRadius: `${radius.control}px`,
                      },
                    }}
                  >
                    <Box
                      component="span"
                      sx={{
                        width: 14,
                        height: 4,
                        borderRadius: "1px",
                        bgcolor: "primary.main",
                        transform: `skewY(${dash.slope})`,
                      }}
                    />
                    <Typography
                      variant="sectionLabel"
                      component="span"
                      color="inherit"
                    >
                      {category}
                    </Typography>
                    <Typography
                      component="span"
                      sx={{
                        fontFamily: '"Geist Mono", monospace',
                        fontSize: 11,
                        color: "inherit",
                      }}
                    >
                      {items.length}
                    </Typography>
                    <ExpandMoreIcon
                      fontSize="small"
                      sx={{
                        ml: "auto",
                        transform: open ? "rotate(180deg)" : "rotate(0deg)",
                        transition: "transform 0.2s",
                      }}
                    />
                  </Box>
                  <Collapse in={open} unmountOnExit>
                    <Box sx={{ pt: 2 }}>{cardGrid(items)}</Box>
                  </Collapse>
                </Box>
              );
            })}
            {filtered.length === 0 && emptyState}
          </Stack>
        )}
      </Box>

      {showFooter && (
        <Box
          sx={{
            pt: 3,
            borderTop: `1px solid ${theme.palette.divider}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 3,
          }}
        >
          <Typography variant="body2" color="text.secondary">
            {t("custom:componentsAvailable", { count: filtered.length })}
          </Typography>
          {selected && (
            <Box
              sx={{
                display: "inline-flex",
                alignItems: "center",
                gap: 1,
                height: 26,
                px: 2.5,
                borderRadius: 999,
                border: `1px solid ${theme.palette.primary.main}`,
                color: "primary.main",
                fontSize: 12.5,
                fontWeight: 500,
              }}
            >
              <CheckCircleIcon sx={{ fontSize: 15 }} />
              {getLabel(selected)}
            </Box>
          )}
        </Box>
      )}

      <CredentialsDialog
        open={credentialsOpen}
        onClose={() => setCredentialsOpen(false)}
      />
    </Stack>
  );
}
