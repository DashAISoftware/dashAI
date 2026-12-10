import { useTranslation } from "react-i18next";

export default function NoOptionsText() {
  const { t } = useTranslation(["common"]);
  return <>{t("common:noOptions")}</>;
}
