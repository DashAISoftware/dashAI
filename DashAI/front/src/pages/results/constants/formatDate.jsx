import i18n from "i18next";
import { getDateLocale } from "../../../utils/localize";

export const formatDate = (dateStr) => {
  const date = new Date(dateStr);
  const options = {
    year: "numeric",
    month: "long",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
  };

  return date.toLocaleString(getDateLocale(i18n.language), options);
};
