import TuneRoundedIcon from "@mui/icons-material/TuneRounded";
import ChecklistRoundedIcon from "@mui/icons-material/ChecklistRounded";
import { useTranslation } from "react-i18next";
import SegmentedControl from "../shared/SegmentedControl";

type RowMode = "percentage" | "manual";

interface RowSelectionModeToggleProps {
  mode: RowMode;
  onChange: (mode: RowMode) => void;
}

export default function RowSelectionModeToggle({
  mode,
  onChange,
}: RowSelectionModeToggleProps) {
  const { t } = useTranslation(["explainers"]);
  return (
    <SegmentedControl
      ariaLabel={t("explainers:label.rowSelectionMode")}
      value={mode}
      onChange={(value) => onChange(value as RowMode)}
      options={[
        {
          value: "percentage",
          label: t("explainers:label.rowModePercentage"),
          Icon: TuneRoundedIcon,
        },
        {
          value: "manual",
          label: t("explainers:label.rowModeManual"),
          Icon: ChecklistRoundedIcon,
        },
      ]}
    />
  );
}
