export function getPaginationLocale(t) {
  return {
    components: {
      MuiPagination: {
        defaultProps: {
          "aria-label": t("common:pagination.navigation"),
          getItemAriaLabel: (type, page, selected) => {
            if (type === "page") {
              return selected
                ? t("common:pagination.page", { page })
                : t("common:pagination.goToPage", { page });
            }
            if (type === "first") return t("common:pagination.first");
            if (type === "last") return t("common:pagination.last");
            if (type === "next") return t("common:pagination.next");
            return t("common:pagination.previous");
          },
        },
      },
    },
  };
}
