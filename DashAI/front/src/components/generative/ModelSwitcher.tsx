import { useEffect, useState } from "react";
import { Box, MenuItem, Select, Tooltip, Typography } from "@mui/material";
import type { SelectChangeEvent } from "@mui/material/Select";
import { alpha, useTheme } from "@mui/material/styles";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import { getRelatedComponents } from "../../api/generativeTask";
import { updateGenerativeSession } from "../../api/session";
import {
  getComponentDownloadState as getComponentDownloadStateJs,
  subscribeAnyDownloadState as subscribeAnyDownloadStateJs,
} from "../models/model/ComponentDownloadControl";
import { componentLabel } from "./utils";
import type { GenerativeComponent, SessionId } from "./generativeTypes";

const getComponentDownloadState = getComponentDownloadStateJs as unknown as (
  name: string,
) => { downloaded?: boolean; downloading?: boolean } | undefined;
const subscribeAnyDownloadState = subscribeAnyDownloadStateJs as unknown as (
  listener: () => void,
) => () => void;

interface ModelSwitcherProps {
  sessionId: SessionId;
  taskName?: string | null;
  currentModelName?: string | null;
  onChanged?: (name: string) => void;
}

type SwitcherModel = GenerativeComponent & { color?: string };

export default function ModelSwitcher({
  sessionId,
  taskName,
  currentModelName,
  onChanged,
}: ModelSwitcherProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const [models, setModels] = useState<SwitcherModel[]>([]);
  const [saving, setSaving] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [, setDownloadVersion] = useState(0);

  useEffect(() => {
    if (!taskName) return undefined;
    let cancelled = false;
    getRelatedComponents(taskName)
      .then((components) => {
        if (!cancelled)
          setModels((components ?? []) as unknown as SwitcherModel[]);
      })
      .catch(() => {
        if (!cancelled) setModels([]);
      });
    return () => {
      cancelled = true;
    };
  }, [taskName]);

  useEffect(
    () =>
      subscribeAnyDownloadState(() =>
        setDownloadVersion((version) => version + 1),
      ),
    [],
  );

  if (!currentModelName) return null;

  const options: SwitcherModel[] = models.some(
    (model) => model.name === currentModelName,
  )
    ? models
    : [{ name: currentModelName, display_name: currentModelName }, ...models];

  const current = options.find((model) => model.name === currentModelName);
  const tone = current?.color || theme.palette.primary.main;

  const handleChange = async (event: SelectChangeEvent<string>) => {
    const next = event.target.value;
    if (!next || next === currentModelName) return;
    setSaving(true);
    try {
      await updateGenerativeSession({
        id: String(sessionId),
        formData: { model_name: next },
      });
      onChanged?.(next);
    } catch (error) {
      const status = (error as { response?: { status?: number } })?.response
        ?.status;
      enqueueSnackbar(
        status === 409
          ? t("common:componentDownload.mustDownload")
          : t("generative:error.modelSwitchFailed"),
        { variant: "error" },
      );
    } finally {
      setSaving(false);
    }
  };

  const needsDownload = (model: SwitcherModel) => {
    const cached = getComponentDownloadState(model.name);
    const downloaded = cached?.downloaded ?? model.downloaded;
    return (
      Boolean(model.metadata?.requires_download) &&
      !(downloaded && !cached?.downloading) &&
      model.name !== currentModelName
    );
  };

  return (
    <Tooltip
      title={menuOpen ? "" : t("generative:label.sessionModel")}
      placement="bottom"
    >
      <Select
        size="small"
        value={currentModelName}
        onOpen={() => setMenuOpen(true)}
        onClose={() => setMenuOpen(false)}
        onChange={handleChange}
        disabled={saving}
        inputProps={{ "aria-label": t("generative:label.sessionModel") }}
        renderValue={() => (
          <Box
            sx={{ display: "flex", alignItems: "center", gap: 2, minWidth: 0 }}
          >
            <Box
              aria-hidden
              sx={{
                width: 24,
                height: 24,
                flexShrink: 0,
                borderRadius: "50%",
                display: "grid",
                placeItems: "center",
                fontSize: "body2.fontSize",
                fontWeight: 700,
                color: theme.palette.getContrastText(tone),
                bgcolor: tone,
              }}
            >
              {componentLabel(current, currentModelName).charAt(0)}
            </Box>
            <Typography
              variant="subtitle2"
              noWrap
              sx={{ fontWeight: 600, minWidth: 0 }}
            >
              {componentLabel(current, currentModelName)}
            </Typography>
          </Box>
        )}
        MenuProps={{
          slotProps: {
            paper: {
              sx: {
                maxHeight: 420,
                borderRadius: `${theme.layout.radius.surface}px`,
              },
            },
          },
        }}
        sx={{
          maxWidth: { xs: 210, xl: 280 },
          minWidth: 0,
          flexShrink: 1,
          height: 38,
          borderRadius: `${theme.layout.radius.pill}px`,
          bgcolor: "background.paper",
          "& .MuiSelect-select": {
            display: "flex",
            alignItems: "center",
            py: 0,
            pl: 1.5,
          },
          "& .MuiOutlinedInput-notchedOutline": {
            borderColor: theme.palette.ui.borderMed,
          },
          "&:hover .MuiOutlinedInput-notchedOutline": {
            borderColor: alpha(theme.palette.primary.main, 0.55),
          },
        }}
      >
        {options.map((model) => (
          <MenuItem
            key={model.name}
            value={model.name}
            sx={{ gap: 3, fontSize: "subtitle1.fontSize" }}
          >
            <Box component="span" sx={{ flex: 1, minWidth: 0 }}>
              {componentLabel(model)}
            </Box>
            {needsDownload(model) && (
              <Typography
                variant="body2"
                component="span"
                sx={{ color: "text.secondary" }}
              >
                {t("generative:label.downloadRequired")}
              </Typography>
            )}
          </MenuItem>
        ))}
      </Select>
    </Tooltip>
  );
}
