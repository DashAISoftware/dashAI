import {
  useEffect,
  useId,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import {
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  Radio,
  RadioGroup,
  Typography,
} from "@mui/material";
import { alpha, useTheme, type Theme } from "@mui/material/styles";
import DriveFileMoveOutlinedIcon from "@mui/icons-material/DriveFileMoveOutlined";
import FolderOutlinedIcon from "@mui/icons-material/FolderOutlined";
import FolderOffOutlinedIcon from "@mui/icons-material/FolderOffOutlined";
import { useTranslation } from "react-i18next";
import DialogHeaderView from "../shared/DialogHeader";
import { dialogSurfaceSx, iconTileSx } from "../../styles/surfaces";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: string;
  subtitle?: string;
  icon?: ReactNode;
  onClose?: () => void;
}>;

const NO_FOLDER = "none";

interface MoveToFolderDialogProps {
  open: boolean;
  itemName: string;
  folders: { id: number; name: string }[];
  currentFolderId: number | null;
  onClose: () => void;
  onMove: (folderId: number | null) => void;
}

export default function MoveToFolderDialog({
  open,
  itemName,
  folders,
  currentFolderId,
  onClose,
  onMove,
}: MoveToFolderDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common", "datasets"]);
  const titleId = useId();
  const current = currentFolderId == null ? NO_FOLDER : String(currentFolderId);
  const [value, setValue] = useState(current);

  useEffect(() => {
    if (open) setValue(current);
  }, [open, current]);

  const options = [
    ...folders.map((folder) => ({
      value: String(folder.id),
      label: folder.name,
      Icon: FolderOutlinedIcon,
    })),
    {
      value: NO_FOLDER,
      label: t("datasets:label.noFolder"),
      Icon: FolderOffOutlinedIcon,
    },
  ];

  const confirm = () => {
    if (value !== current) onMove(value === NO_FOLDER ? null : Number(value));
    onClose();
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      onClick={(event) => event.stopPropagation()}
      maxWidth="xs"
      fullWidth
      aria-labelledby={titleId}
      slotProps={{
        paper: { sx: dialogSurfaceSx },
        backdrop: {
          sx: (backdropTheme: Theme) => ({
            backgroundColor:
              backdropTheme.palette.mode === "dark"
                ? "rgba(10,10,9,0.62)"
                : "rgba(0,28,52,0.32)",
            backdropFilter: "blur(3px)",
          }),
        },
      }}
    >
      <DialogHeader
        id={titleId}
        title={t("common:moveToFolder")}
        subtitle={t("common:moveToFolderHint", { name: itemName })}
        icon={
          <Box sx={iconTileSx(theme, theme.palette.primary.main, 36)}>
            <DriveFileMoveOutlinedIcon sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onClose}
      />
      <DialogContent sx={{ px: 6, pb: 5 }}>
        <RadioGroup
          aria-labelledby={titleId}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          sx={{ gap: 1 }}
        >
          {options.map(({ value: optionValue, label, Icon }) => {
            const checked = optionValue === value;
            return (
              <Box
                key={optionValue}
                component="label"
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 2,
                  minHeight: 44,
                  pl: 3,
                  pr: 1,
                  cursor: "pointer",
                  borderRadius: `${theme.layout.radius.control}px`,
                  border: `1px solid ${
                    checked
                      ? theme.palette.primary.main
                      : theme.palette.ui.borderMed
                  }`,
                  bgcolor: checked
                    ? alpha(theme.palette.primary.main, 0.06)
                    : "transparent",
                  transition: `border-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
                  "&:hover": { borderColor: theme.palette.primary.main },
                  "&:focus-within": {
                    outline: `2px solid ${alpha(
                      theme.palette.primary.main,
                      0.4,
                    )}`,
                    outlineOffset: 1,
                  },
                }}
              >
                <Icon
                  sx={{
                    fontSize: 18,
                    color: checked ? "primary.main" : "text.secondary",
                  }}
                />
                <Typography
                  noWrap
                  sx={{ flex: 1, minWidth: 0, fontSize: 13.5 }}
                >
                  {label}
                </Typography>
                {optionValue === current && (
                  <Typography
                    component="span"
                    sx={{ fontSize: 11.5, color: "text.secondary" }}
                  >
                    {t("common:currentLocation")}
                  </Typography>
                )}
                <Radio value={optionValue} size="small" />
              </Box>
            );
          })}
        </RadioGroup>
      </DialogContent>
      <DialogActions
        sx={{
          gap: 2,
          px: 6,
          py: 3.5,
          bgcolor: "background.box",
          borderTop: `1px solid ${theme.palette.ui.border}`,
          "& > :not(style) ~ :not(style)": { ml: 0 },
        }}
      >
        <Button onClick={onClose} sx={{ color: "text.secondary" }}>
          {t("common:cancel")}
        </Button>
        <Button
          variant="contained"
          disabled={value === current}
          onClick={confirm}
        >
          {t("common:move")}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
