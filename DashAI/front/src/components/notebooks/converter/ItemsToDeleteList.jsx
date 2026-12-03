import React from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import useComponentDisplayNames from "../../../hooks/useComponentDisplayNames";

const ItemsToDeleteList = React.memo(function ItemsToDeleteList({ items }) {
  const { t } = useTranslation(["common", "datasets"]);
  const theme = useTheme();
  const displayName = useComponentDisplayNames(
    (items || []).map((item) =>
      item.type === "converter" ? item.converter : item.exploration_type,
    ),
  );

  if (!items || items.length === 0) return null;

  return (
    <Box
      sx={{
        mt: 4,
        p: 4,
        bgcolor: theme.palette.ui.panelDark,
        borderRadius: 1,
        border: `1px solid ${theme.palette.ui.border}`,
      }}
    >
      <Typography variant="subtitle2" sx={{ color: "error.main", mb: 2 }}>
        {t("common:itemsToBeDeleted")}
      </Typography>
      <Box sx={{ maxHeight: 200, overflow: "auto" }}>
        {items.map((item, index) => {
          const itemName = displayName(
            item.type === "converter" ? item.converter : item.exploration_type,
          );
          const itemType =
            item.type === "converter"
              ? t("datasets:label.converter")
              : t("datasets:label.explorer");
          const isSelected = index === 0;

          return (
            <Box
              key={`${item.type}-${item.id}`}
              sx={{
                display: "flex",
                alignItems: "center",
                py: 1,
                fontWeight: isSelected ? "bold" : "normal",
              }}
            >
              <Typography variant="body2">
                {index + 1}. {itemType}: {itemName}
                {isSelected && <span> ({t("common:selected")})</span>}
              </Typography>
            </Box>
          );
        })}
      </Box>
    </Box>
  );
});

export default ItemsToDeleteList;
