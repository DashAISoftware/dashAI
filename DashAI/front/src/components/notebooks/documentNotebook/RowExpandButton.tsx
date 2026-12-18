import { IconButton, Tooltip } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import { useTranslation } from "react-i18next";

interface RowExpandButtonProps {
  position: number;
  expanded: boolean;
  onToggle: () => void;
}

export default function RowExpandButton({
  position,
  expanded,
  onToggle,
}: RowExpandButtonProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const label = expanded
    ? t("datasets:documentNotebook.collapseItem", { position })
    : t("datasets:documentNotebook.expandItem", { position });
  return (
    <Tooltip title={label}>
      <IconButton
        size="small"
        aria-expanded={expanded}
        aria-label={label}
        onClick={onToggle}
        sx={{
          justifySelf: "end",
          p: "2px",
          m: "-2px",
          "&.Mui-focusVisible": {
            outline: `2px solid ${theme.palette.primary.main}`,
          },
        }}
      >
        <ExpandMoreIcon
          fontSize="small"
          sx={{
            transform: expanded ? "rotate(180deg)" : "none",
            transition: `transform ${theme.layout.motion.base} ${theme.layout.motion.easing}`,
          }}
        />
      </IconButton>
    </Tooltip>
  );
}
