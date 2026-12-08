import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import BackCrumb, { type CrumbItem } from "../shared/BackCrumb";
import { HUB_ROOT, hubSourcePath } from "./hubUtils";

interface HubCrumbProps {
  sourceName?: string | null;
  sourceLabel?: string;
  items?: CrumbItem[];
  onBack?: () => void;
}

export default function HubCrumb({
  sourceName,
  sourceLabel,
  items = [],
  onBack,
}: HubCrumbProps) {
  const navigate = useNavigate();
  const { t } = useTranslation(["hub", "common"]);
  const deeper = Boolean(sourceName) || items.length > 0;

  const trail: CrumbItem[] = [
    { label: t("common:data"), onClick: () => navigate("/app/data") },
    {
      label: t("hub:title"),
      onClick: deeper ? () => navigate(HUB_ROOT) : undefined,
    },
    ...(sourceName
      ? [
          {
            label: sourceLabel || sourceName,
            onClick:
              items.length > 0
                ? () => navigate(hubSourcePath(sourceName))
                : undefined,
          },
        ]
      : []),
    ...items,
  ];

  return <BackCrumb items={trail} onBack={onBack} />;
}
