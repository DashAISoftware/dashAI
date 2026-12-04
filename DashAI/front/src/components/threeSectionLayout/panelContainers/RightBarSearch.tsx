import { Box, IconButton, InputBase } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import SearchIcon from "@mui/icons-material/Search";
import CloseIcon from "@mui/icons-material/Close";
import { useTranslation } from "react-i18next";

interface RightBarSearchProps {
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
}

export default function RightBarSearch({
  value,
  onChange,
  placeholder,
}: RightBarSearchProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  return (
    <Box sx={{ px: 3, pt: 3, flexShrink: 0 }}>
      <Box
        sx={{
          height: 32,
          display: "flex",
          alignItems: "center",
          gap: 1.5,
          pl: 2.5,
          pr: 0.5,
          borderRadius: `${theme.layout.radius.control}px`,
          border: `1px solid ${theme.palette.ui.borderMed}`,
          bgcolor: "background.box",
          "&:focus-within": {
            bgcolor: "background.paper",
            borderColor: theme.palette.primary.main,
          },
        }}
      >
        <SearchIcon sx={{ fontSize: 16, color: "text.secondary" }} />
        <InputBase
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Escape" && value) {
              event.stopPropagation();
              onChange("");
            }
          }}
          placeholder={placeholder}
          inputProps={{ "aria-label": placeholder }}
          sx={{ flex: 1, minWidth: 0, fontSize: 12.5 }}
        />
        {value && (
          <IconButton
            size="small"
            aria-label={t("common:clearSearch")}
            onClick={() => onChange("")}
          >
            <CloseIcon sx={{ fontSize: 15 }} />
          </IconButton>
        )}
      </Box>
    </Box>
  );
}
