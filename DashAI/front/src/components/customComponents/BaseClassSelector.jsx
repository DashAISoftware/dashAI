import React from "react";
import { Autocomplete, Box, Chip, TextField, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";

function BaseClassSelector({ value, onChange, options, disabled = false }) {
  const { t } = useTranslation("customComponents");

  const selected = React.useMemo(
    () => options.find((opt) => opt.name === value) ?? null,
    [options, value],
  );

  const sorted = React.useMemo(
    () =>
      [...options].sort(
        (a, b) => a.type.localeCompare(b.type) || a.name.localeCompare(b.name),
      ),
    [options],
  );

  return (
    <Autocomplete
      fullWidth
      size="small"
      disabled={disabled}
      options={sorted}
      value={selected}
      groupBy={(opt) => opt.type}
      getOptionLabel={(opt) => opt.name}
      isOptionEqualToValue={(opt, val) => opt.name === val.name}
      onChange={(_event, opt) => onChange(opt ? opt.name : "")}
      renderInput={(params) => (
        <TextField {...params} label={t("fields.baseClass")} />
      )}
      renderOption={(props, opt) => {
        const { key, ...liProps } = props;
        return (
          <Box component="li" key={key} {...liProps}>
            <Box
              display="flex"
              alignItems="center"
              justifyContent="space-between"
              width="100%"
              gap={1}
            >
              <Box minWidth={0}>
                <Typography variant="body2" noWrap>
                  {opt.name}
                </Typography>
                {opt.docstring ? (
                  <Typography variant="caption" color="text.secondary" noWrap>
                    {opt.docstring}
                  </Typography>
                ) : null}
              </Box>
              {opt.origin !== "core" ? (
                <Chip
                  size="small"
                  variant="outlined"
                  color="info"
                  label={t(`origin.${opt.origin}`)}
                />
              ) : null}
            </Box>
          </Box>
        );
      }}
    />
  );
}

export default BaseClassSelector;
