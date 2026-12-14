import React from "react";
import PropTypes from "prop-types";
import { Box, Tooltip, Typography, useTheme } from "@mui/material";
import {
  BalanceOutlined as LicenseIcon,
  PersonOutline as AuthorIcon,
} from "@mui/icons-material";
import { useTranslation } from "react-i18next";

const UNKNOWN_AUTHOR = "Unknown author";
const UNKNOWN_LICENSE = "Unknown";

const knownText = (value, unknown) => {
  const text = typeof value === "string" ? value.trim() : "";
  return text && text !== unknown ? text : null;
};

function PluginMetaItem({ icon: Icon, text, known, tooltip, sx }) {
  const theme = useTheme();

  return (
    <Tooltip
      title={tooltip}
      arrow
      describeChild
      enterDelay={300}
      placement="bottom"
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 1,
          minWidth: 0,
          ...sx,
        }}
      >
        <Icon
          aria-hidden="true"
          sx={{
            fontSize: 14,
            flexShrink: 0,
            color: theme.palette.text.disabled,
          }}
        />
        <Typography
          variant="body2"
          noWrap
          sx={{
            minWidth: 0,
            color: known
              ? theme.palette.text.secondary
              : theme.palette.text.disabled,
          }}
        >
          {text}
        </Typography>
      </Box>
    </Tooltip>
  );
}

PluginMetaItem.propTypes = {
  icon: PropTypes.elementType.isRequired,
  text: PropTypes.string.isRequired,
  known: PropTypes.bool.isRequired,
  tooltip: PropTypes.string.isRequired,
  sx: PropTypes.object,
};

function PluginsCardMeta({ author, license, compact = false, sx }) {
  const { t } = useTranslation(["plugins"]);
  const authorText = knownText(author, UNKNOWN_AUTHOR);
  const licenseText = knownText(license, UNKNOWN_LICENSE);
  const unknownAuthor = t("plugins:label.unknownAuthor");
  const unknownLicense = t("plugins:label.unknownLicense");

  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 4,
        minWidth: 0,
        ...sx,
      }}
    >
      <PluginMetaItem
        icon={AuthorIcon}
        text={authorText ?? unknownAuthor}
        known={authorText !== null}
        tooltip={
          authorText
            ? t("plugins:label.authorValue", { value: authorText })
            : unknownAuthor
        }
        sx={{
          flex: compact ? "0 0 auto" : "0 1 auto",
          maxWidth: compact ? "180px" : "none",
        }}
      />
      <PluginMetaItem
        icon={LicenseIcon}
        text={licenseText ?? unknownLicense}
        known={licenseText !== null}
        tooltip={
          licenseText
            ? t("plugins:label.licenseValue", { value: licenseText })
            : unknownLicense
        }
        sx={{
          flex: "0 0 auto",
          maxWidth: compact ? "140px" : "45%",
        }}
      />
    </Box>
  );
}

PluginsCardMeta.propTypes = {
  author: PropTypes.string,
  license: PropTypes.string,
  compact: PropTypes.bool,
  sx: PropTypes.object,
};

export default PluginsCardMeta;
