import { Box, MenuItem, TextField } from "@mui/material";
import FolderOutlinedIcon from "@mui/icons-material/FolderOutlined";
import FolderOffOutlinedIcon from "@mui/icons-material/FolderOffOutlined";
import { useTranslation } from "react-i18next";

interface FolderSelectProps {
  value: number | null;
  onChange: (folderId: number | null) => void;
  folders: { id: number; name: string }[];
  label: string;
  disabled?: boolean;
}

const NO_FOLDER = "";

function Option({ name, empty }: { name: string; empty?: boolean }) {
  const Icon = empty ? FolderOffOutlinedIcon : FolderOutlinedIcon;
  return (
    <Box
      component="span"
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 1.5,
        minWidth: 0,
      }}
    >
      <Icon sx={{ fontSize: 17, color: "text.secondary", flexShrink: 0 }} />
      <Box
        component="span"
        sx={{
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
        }}
      >
        {name}
      </Box>
    </Box>
  );
}

export default function FolderSelect({
  value,
  onChange,
  folders,
  label,
  disabled = false,
}: FolderSelectProps) {
  const { t } = useTranslation(["datasets"]);
  const noFolder = t("datasets:label.noFolder");
  const selected =
    value == null ? null : folders.find((folder) => folder.id === value);
  return (
    <TextField
      select
      fullWidth
      size="small"
      disabled={disabled}
      value={selected ? String(selected.id) : NO_FOLDER}
      onChange={(event) =>
        onChange(
          event.target.value === NO_FOLDER ? null : Number(event.target.value),
        )
      }
      slotProps={{
        htmlInput: { "aria-label": label },
        select: {
          displayEmpty: true,
          renderValue: (raw) => {
            const folder = folders.find((item) => String(item.id) === raw);
            return folder ? (
              <Option name={folder.name} />
            ) : (
              <Option name={noFolder} empty />
            );
          },
        },
      }}
    >
      <MenuItem value={NO_FOLDER}>
        <Option name={noFolder} empty />
      </MenuItem>
      {folders.map((folder) => (
        <MenuItem key={folder.id} value={String(folder.id)}>
          <Option name={folder.name} />
        </MenuItem>
      ))}
    </TextField>
  );
}
