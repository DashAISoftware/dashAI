import { useTheme } from "@mui/material/styles";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useTranslation } from "react-i18next";
import SpecSheet, { type SpecCellData } from "../shared/SpecSheet";
import TagChipList from "../shared/TagChip";

interface ExplanationInfoProps {
  inputColumns?: string[] | null;
  outputColumns?: string[] | null;
}

export default function ExplanationInfo({
  inputColumns,
  outputColumns,
}: ExplanationInfoProps) {
  const theme = useTheme();
  const { t } = useTranslation(["explainers"]);
  const inputs = inputColumns ?? [];
  const outputs = outputColumns ?? [];

  if (inputs.length === 0 && outputs.length === 0) return null;

  const cells: SpecCellData[] = [];
  if (inputs.length > 0) {
    cells.push({
      key: "inputs",
      label: t("explainers:label.inputColumnsHeading"),
      value: <TagChipList tags={inputs} sx={{ pt: 0.5 }} />,
      wide: true,
    });
  }
  if (outputs.length > 0) {
    cells.push({
      key: "outputs",
      label: t("explainers:label.targetColumnHeading"),
      value: <TagChipList tags={outputs} sx={{ pt: 0.5 }} />,
      wide: true,
    });
  }

  return (
    <SpecSheet
      title={t("explainers:label.explanationInfo")}
      Icon={InfoOutlinedIcon}
      iconColor={theme.palette.primary.main}
      cells={cells}
    />
  );
}
