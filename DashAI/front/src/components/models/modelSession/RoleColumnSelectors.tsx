import type { HTMLAttributes, Key } from "react";
import {
  Autocomplete,
  Box,
  Chip,
  TextField,
  Typography,
  type AutocompleteRenderValueGetItemProps,
} from "@mui/material";
import { useTheme, type Theme } from "@mui/material/styles";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { getColumnTypeLabel as getColumnTypeLabelJs } from "../../../utils/typesLists";
import { getColorByColumnType as getColorByColumnTypeJs } from "../../../utils";
import FormSchemaFieldCard from "../../shared/FormSchemaFieldCard";
import { TagChip } from "../../shared/TagChip";

export interface ColumnRole {
  name: string;
  label?: string;
  min?: number;
  max?: number | string;
  required?: boolean;
  transformable?: boolean;
  description?: string;
}

interface RoleColumnSelectorsProps {
  roles: ColumnRole[];
  selection: Record<string, string[]>;
  onChange: (role: string, columns: string[]) => void;
  optionsFor: (role: ColumnRole) => string[];
  labelFor?: (role: ColumnRole) => string;
  columnTypes?: Record<string, { type?: string | null } | undefined>;
  optionLabels?: Record<string, string>;
  errorFor?: (role: ColumnRole) => boolean;
  helperTextFor?: (role: ColumnRole) => string;
  disabledFor?: (role: ColumnRole) => boolean;
  disabled?: boolean;
}

const getColumnTypeLabel = getColumnTypeLabelJs as unknown as (
  type: string,
  t: TFunction,
) => string;

const getColorByColumnType = getColorByColumnTypeJs as unknown as (
  type: string,
  theme: Theme,
) => string;

export default function RoleColumnSelectors({
  roles,
  selection,
  onChange,
  optionsFor,
  labelFor = (role) => role.label ?? role.name,
  columnTypes = {},
  optionLabels = {},
  errorFor = () => false,
  helperTextFor = () => "",
  disabledFor = () => false,
  disabled = false,
}: RoleColumnSelectorsProps) {
  const { t } = useTranslation(["experiments", "common"]);
  const theme = useTheme();

  const getOptionLabel = (option: string) => optionLabels[option] || option;

  const typeLabel = (option: string) => {
    const type = columnTypes[option]?.type;
    return type ? getColumnTypeLabel(type, t) : null;
  };

  const typeTone = (option: string) => {
    const type = columnTypes[option]?.type;
    return type ? getColorByColumnType(type, theme) : undefined;
  };

  const renderColumnOption = (
    props: HTMLAttributes<HTMLLIElement> & { key?: Key },
    option: string,
  ) => {
    const { key, ...otherProps } = props;
    const type = typeLabel(option);
    return (
      <Box
        component="li"
        key={key}
        {...otherProps}
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 2,
          fontSize: "subtitle2.fontSize",
        }}
      >
        <Box
          component="span"
          sx={{
            flex: 1,
            minWidth: 0,
            overflow: "hidden",
            textOverflow: "ellipsis",
          }}
        >
          {getOptionLabel(option)}
        </Box>
        {type && <TagChip label={type} marker={typeTone(option)} />}
      </Box>
    );
  };

  const valueChip = (
    option: string,
    itemProps: ReturnType<AutocompleteRenderValueGetItemProps<boolean>>,
  ) => {
    const { key, ...chipProps } = itemProps as typeof itemProps & {
      key?: Key;
    };
    const type = typeLabel(option);
    return (
      <Chip
        key={key}
        size="small"
        {...chipProps}
        label={
          <Box
            component="span"
            sx={{ display: "inline-flex", alignItems: "baseline", gap: 1.25 }}
          >
            <span>{getOptionLabel(option)}</span>
            {type && (
              <Box
                component="span"
                sx={{
                  display: "inline-flex",
                  alignItems: "center",
                  alignSelf: "center",
                  gap: 1,
                  fontFamily: "fontFamilyMono",
                  fontSize: "code.fontSize",
                  color: "text.secondary",
                }}
              >
                <Box
                  component="span"
                  aria-hidden
                  sx={{
                    width: 6,
                    height: 6,
                    borderRadius: "50%",
                    flexShrink: 0,
                    bgcolor: typeTone(option),
                  }}
                />
                {type}
              </Box>
            )}
          </Box>
        }
        sx={{ borderRadius: "6px", fontSize: "subtitle2.fontSize", height: 24 }}
      />
    );
  };

  const shown = roles.filter((role) => role.max !== 0);
  const firstTransformable = shown.find((role) => role.transformable)?.name;
  const firstProtected = shown.find((role) => !role.transformable)?.name;
  const tourAnchor = (role: ColumnRole) => {
    if (role.name === firstTransformable) {
      return "dataset-input-columns-autocomplete";
    }
    if (role.name === firstProtected) {
      return "dataset-output-columns-autocomplete";
    }
    return undefined;
  };

  return (
    <Box sx={{ display: "grid", gap: 3, width: "100%" }}>
      {shown.map((role) => {
        const options = optionsFor(role);
        const picked = selection[role.name] || [];
        const single = role.max === 1;
        const full = typeof role.max === "number" && picked.length >= role.max;
        const error = errorFor(role);
        const helper = helperTextFor(role);
        const label = labelFor(role);
        const commonProps = {
          options,
          size: "small" as const,
          id: `dataset-role-${role.name}-autocomplete`,
          getOptionLabel,
          renderOption: renderColumnOption,
          filterSelectedOptions: true,
          fullWidth: true,
          disabled: disabled || disabledFor(role) || options.length === 0,
          renderInput: (params: object) => (
            <TextField
              {...params}
              required={role.required}
              error={error}
              placeholder={
                options.length > 0
                  ? t("common:selectColumns")
                  : t("common:loadingColumns")
              }
              slotProps={{
                htmlInput: {
                  ...(params as { inputProps?: object }).inputProps,
                  "aria-label": label,
                },
              }}
            />
          ),
        };
        return (
          <FormSchemaFieldCard
            key={role.name}
            label={label}
            description={error ? undefined : helper || undefined}
            errorMessage={error ? helper : undefined}
            headerRight={
              <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
                {!single && (
                  <Typography
                    component="p"
                    variant="code"
                    sx={{
                      color: "text.secondary",
                    }}
                  >
                    {picked.length}
                  </Typography>
                )}
                {role.required && <TagChip label={t("common:required")} />}
              </Box>
            }
          >
            <Box data-tour={tourAnchor(role)}>
              {single ? (
                <Autocomplete
                  {...commonProps}
                  value={picked[0] ?? null}
                  onChange={(_, value) =>
                    onChange(role.name, value == null ? [] : [value])
                  }
                  renderValue={(value, getItemProps) =>
                    valueChip(value, getItemProps())
                  }
                />
              ) : (
                <Autocomplete
                  {...commonProps}
                  multiple
                  value={picked}
                  onChange={(_, value) => onChange(role.name, value)}
                  getOptionDisabled={(option) =>
                    full && !picked.includes(option)
                  }
                  disableCloseOnSelect
                  renderValue={(value, getItemProps) =>
                    value.map((option, index) =>
                      valueChip(option, getItemProps({ index })),
                    )
                  }
                />
              )}
            </Box>
          </FormSchemaFieldCard>
        );
      })}
    </Box>
  );
}
