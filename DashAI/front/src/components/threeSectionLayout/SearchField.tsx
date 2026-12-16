import {
  useState,
  type ChangeEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { Box, IconButton, InputBase } from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import SearchIcon from "@mui/icons-material/Search";
import CloseIcon from "@mui/icons-material/Close";
import { useTranslation } from "react-i18next";

interface SearchFieldProps {
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
  icon?: ReactNode;
  onKeyDown?: (event: KeyboardEvent<HTMLInputElement>) => void;
  clearable?: boolean;
  sx?: SxProps<Theme>;
}

export default function SearchField({
  value,
  onChange,
  placeholder,
  icon,
  onKeyDown,
  clearable = true,
  sx,
}: SearchFieldProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const [focused, setFocused] = useState(false);
  return (
    <Box
      sx={[
        {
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
          transition: `border-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    >
      {icon ?? <SearchIcon sx={{ fontSize: 18, color: "text.secondary" }} />}
      <InputBase
        value={value}
        onChange={(event: ChangeEvent<HTMLInputElement>) =>
          onChange(event.target.value)
        }
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
          if (event.key === "Escape" && value && clearable) {
            event.stopPropagation();
            onChange("");
            return;
          }
          onKeyDown?.(event);
        }}
        placeholder={placeholder}
        inputProps={{ "aria-label": placeholder }}
        sx={{
          flex: 1,
          minWidth: 0,
          fontSize: "subtitle2.fontSize",
          "& input::placeholder": { color: "text.secondary", opacity: 1 },
        }}
      />
      {value && clearable && (
        <IconButton
          size="small"
          aria-label={t("common:clearSearch")}
          onClick={() => onChange("")}
          sx={{ width: 24, height: 24 }}
        >
          <CloseIcon sx={{ fontSize: 15 }} />
        </IconButton>
      )}
    </Box>
  );
}
