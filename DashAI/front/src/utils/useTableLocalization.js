import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { MRT_Localization_DE } from "material-react-table/locales/de";
import { MRT_Localization_EN } from "material-react-table/locales/en";
import { MRT_Localization_ES } from "material-react-table/locales/es";
import { MRT_Localization_PT_BR } from "material-react-table/locales/pt-BR";
import { MRT_Localization_ZH_HANS } from "material-react-table/locales/zh-Hans";

const LOCALIZATIONS = {
  en: MRT_Localization_EN,
  es: MRT_Localization_ES,
  pt: MRT_Localization_PT_BR,
  de: MRT_Localization_DE,
  zh: MRT_Localization_ZH_HANS,
};

export function useTableLocalization() {
  const { i18n, t } = useTranslation(["common"]);
  const lang = (i18n.language || "en").split("-")[0].toLowerCase();
  return useMemo(
    () => ({
      ...(LOCALIZATIONS[lang] || MRT_Localization_EN),
      filteringByColumn: t("common:tableFilteringByColumn", {
        column: "{column}",
        filterType: "{filterType}",
        filterValue: "{filterValue}",
      }),
    }),
    [lang, t],
  );
}
