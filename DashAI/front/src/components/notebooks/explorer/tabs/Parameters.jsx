import React from "react";
import PropTypes from "prop-types";
import {
  Box,
  Divider,
  Table,
  TableBody,
  TableCell,
  TableRow,
  Typography,
} from "@mui/material";
import { useTranslation } from "react-i18next";
import {
  formatParamValue,
  isNestedObject,
  nestedProperties,
  paramLabel,
} from "../../../../utils/paramDisplay";

const cellSx = { borderColor: "ui.borderLight", py: 3 };

/**
 * One row per parameter, named and valued as the explorer's form names them:
 * the field's title, an option's declared name, Yes/No for a switch, and what
 * null means for the field. A nested object of parameters lists its own fields
 * under it, indented.
 */
function ParameterRows({ values, properties, depth = 0 }) {
  const { t } = useTranslation(["common", "configurableObject"]);

  return Object.entries(values).flatMap(([key, value]) => {
    const propertySchema = properties?.[key];
    const label = (
      <TableCell sx={{ ...cellSx, pl: 4 + depth * 6 }}>
        <Typography variant="body2" sx={{ color: "text.secondary" }}>
          {paramLabel(key, propertySchema)}
        </Typography>
      </TableCell>
    );

    if (isNestedObject(value)) {
      return [
        <TableRow key={`${depth}.${key}`}>
          {label}
          <TableCell sx={cellSx} />
        </TableRow>,
        <ParameterRows
          key={`${depth}.${key}.fields`}
          values={value}
          properties={nestedProperties(propertySchema, values)}
          depth={depth + 1}
        />,
      ];
    }

    return [
      <TableRow
        key={`${depth}.${key}`}
        sx={{ "&:last-child td": { borderBottom: 0 } }}
      >
        {label}
        <TableCell sx={cellSx}>
          <Typography variant="body2" color="text.primary">
            {formatParamValue(value, propertySchema, t)}
          </Typography>
        </TableCell>
      </TableRow>,
    ];
  });
}

ParameterRows.propTypes = {
  values: PropTypes.object.isRequired,
  properties: PropTypes.object,
  depth: PropTypes.number,
};

function Parameters({ data, schema = null }) {
  const { t } = useTranslation(["common"]);
  const hasEntries = data && Object.keys(data).length > 0;

  // The explorer component's schema is already loaded, so labels and option
  // names need no extra backend fetch; a parameter it does not describe shows
  // its key and its value as saved.
  const properties = schema?.properties ?? {};

  return (
    <Box>
      <Typography variant="sectionLabel" sx={{ color: "text.secondary" }}>
        {t("common:parameters")}
      </Typography>
      <Divider sx={{ mt: 2, mb: 2, borderColor: "ui.borderLight" }} />
      <Table size="small">
        <TableBody>
          {hasEntries && (
            <ParameterRows values={data} properties={properties} />
          )}
          {!hasEntries && (
            <TableRow>
              <TableCell colSpan={2} sx={{ borderBottom: 0 }}>
                <Typography variant="body2" color="text.disabled">
                  {t("common:noItemsAvailable")}
                </Typography>
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </Box>
  );
}

Parameters.propTypes = {
  data: PropTypes.object.isRequired,
  schema: PropTypes.object,
};

export default Parameters;
