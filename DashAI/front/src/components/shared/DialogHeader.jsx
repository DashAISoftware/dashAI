import PropTypes from "prop-types";
import { Box, DialogTitle, IconButton, Typography } from "@mui/material";
import { Close } from "@mui/icons-material";
import { useTranslation } from "react-i18next";

export default function DialogHeader({
  id,
  title,
  subtitle,
  icon,
  onClose,
  closeDisabled = false,
  children,
}) {
  const { t } = useTranslation(["common"]);

  return (
    <DialogTitle
      id={id}
      component="div"
      sx={{
        display: "flex",
        alignItems: "flex-start",
        gap: 2,
        bgcolor: "background.paper",
      }}
    >
      {icon && (
        <Box sx={{ display: "flex", alignItems: "center", pt: "3px" }}>
          {icon}
        </Box>
      )}
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Typography
          variant="h6"
          component="h2"
          sx={{ overflowWrap: "anywhere" }}
        >
          {title}
        </Typography>
        {subtitle && (
          <Typography variant="body2" color="text.secondary">
            {subtitle}
          </Typography>
        )}
      </Box>
      {children}
      {onClose && (
        <IconButton
          size="small"
          onClick={onClose}
          disabled={closeDisabled}
          aria-label={t("common:close")}
          sx={{ color: "text.secondary", flexShrink: 0, mr: -1 }}
        >
          <Close fontSize="small" />
        </IconButton>
      )}
    </DialogTitle>
  );
}

DialogHeader.propTypes = {
  id: PropTypes.string,
  title: PropTypes.node.isRequired,
  subtitle: PropTypes.node,
  icon: PropTypes.node,
  onClose: PropTypes.func,
  closeDisabled: PropTypes.bool,
  children: PropTypes.node,
};
