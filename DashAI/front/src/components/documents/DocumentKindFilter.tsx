import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import KindPill from "./KindPill";
import {
  kindColor as kindColorJs,
  kindLabel as kindLabelJs,
  orderedKinds as orderedKindsJs,
} from "./documentKinds";
import type { Theme } from "@mui/material/styles";
import type { TFunction } from "i18next";

const kindColor = kindColorJs as unknown as (
  theme: Theme,
  kind: string,
) => string;
const kindLabel = kindLabelJs as unknown as (
  t: TFunction,
  kind: string,
) => string;
const orderedKinds = orderedKindsJs as unknown as (
  counts: Record<string, number>,
) => string[];

interface DocumentKindFilterProps {
  counts: Record<string, number>;
  selected: string[];
  onChange: (kinds: string[]) => void;
  shown: number;
}

export default function DocumentKindFilter({
  counts,
  selected,
  onChange,
  shown,
}: DocumentKindFilterProps) {
  const { t } = useTranslation(["datasets"]);
  const theme = useTheme();
  const kinds = orderedKinds(counts);
  const matching = kinds
    .filter((kind) => selected.includes(kind))
    .reduce((sum, kind) => sum + counts[kind], 0);

  const toggle = (kind: string) =>
    onChange(
      selected.includes(kind)
        ? selected.filter((value) => value !== kind)
        : [...selected, kind],
    );

  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        flexWrap: "wrap",
        gap: 1,
        mb: 2,
      }}
    >
      <Box
        role="group"
        aria-label={t("datasets:document.filterByKind")}
        sx={{ display: "flex", flexWrap: "wrap", gap: 1, minWidth: 0 }}
      >
        {kinds.map((kind) => (
          <KindPill
            key={kind}
            label={kindLabel(t, kind)}
            count={counts[kind]}
            color={kindColor(theme, kind)}
            selected={selected.includes(kind)}
            onClick={() => toggle(kind)}
          />
        ))}
      </Box>
      {selected.length > 0 && (
        <Typography
          sx={{
            fontSize: 12,
            color: "text.secondary",
            fontVariantNumeric: "tabular-nums",
            flexShrink: 0,
            ml: "auto",
          }}
        >
          {t("datasets:document.filterShown", { shown, total: matching })}
        </Typography>
      )}
    </Box>
  );
}
