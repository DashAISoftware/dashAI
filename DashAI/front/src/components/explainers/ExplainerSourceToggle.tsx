import { Box } from "@mui/material";
import StorageRoundedIcon from "@mui/icons-material/StorageRounded";
import EditRoundedIcon from "@mui/icons-material/EditRounded";
import { useTranslation } from "react-i18next";
import SegmentedControl from "../shared/SegmentedControl";

type Source = "dataset" | "manual";

interface ExplainerSourceToggleProps {
  source: Source;
  onChange: (source: Source) => void;
}

export default function ExplainerSourceToggle({
  source,
  onChange,
}: ExplainerSourceToggleProps) {
  const { t } = useTranslation(["explainers"]);
  return (
    <Box sx={{ mb: 4 }}>
      <SegmentedControl
        ariaLabel={t("explainers:label.selectDataset")}
        value={source}
        onChange={(value) => onChange(value as Source)}
        options={[
          {
            value: "dataset",
            label: t("explainers:label.sourceFromDataset"),
            Icon: StorageRoundedIcon,
          },
          {
            value: "manual",
            label: t("explainers:label.sourceManualInput"),
            Icon: EditRoundedIcon,
          },
        ]}
      />
    </Box>
  );
}
