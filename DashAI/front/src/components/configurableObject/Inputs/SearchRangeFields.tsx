import type { ComponentType } from "react";
import { Box, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import DecimalInput from "../../shared/DecimalInput";
import InputWithDebounceView from "../../shared/InputWithDebounce";

const InputWithDebounce = InputWithDebounceView as unknown as ComponentType<
  Record<string, unknown>
>;

type Bound = number | null;

interface SearchRangeFieldsProps {
  name: string;
  lower: Bound;
  upper: Bound;
  onLowerChange: (value: string) => void;
  onUpperChange: (value: string) => void;
  lowerError: string | null;
  upperError: string | null;
  htmlInput?: Record<string, unknown>;
  decimal?: boolean;
}

export default function SearchRangeFields({
  name,
  lower,
  upper,
  onLowerChange,
  onUpperChange,
  lowerError,
  upperError,
  htmlInput,
  decimal = false,
}: SearchRangeFieldsProps) {
  const { t } = useTranslation("configurableObject");

  const field = (
    suffix: string,
    value: Bound,
    onChange: (value: string) => void,
    error: string | null,
    ariaLabel: string,
  ) => (
    <InputWithDebounce
      variant="outlined"
      size="small"
      name={`${name}-${suffix}`}
      value={value !== null ? value : ""}
      onChange={onChange}
      error={error !== null}
      helperText={error}
      type={decimal ? undefined : "number"}
      fullWidth
      slotProps={{
        input: decimal ? { inputComponent: DecimalInput } : undefined,
        htmlInput: { ...(htmlInput ?? {}), "aria-label": ariaLabel },
      }}
    />
  );

  return (
    <Box>
      <Typography
        variant="body2"
        component="span"
        sx={{
          display: "block",
          mb: 1,
          color: "text.secondary",
        }}
      >
        {t("searchRange")}
      </Typography>
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: "minmax(0, 1fr) auto minmax(0, 1fr)",
          alignItems: "start",
          columnGap: 2,
        }}
      >
        {field("lower", lower, onLowerChange, lowerError, t("lowerBound"))}
        <Typography
          variant="subtitle2"
          component="span"
          aria-hidden
          sx={{
            height: 36,
            display: "flex",
            alignItems: "center",
            color: "text.secondary",
          }}
        >
          {t("rangeTo")}
        </Typography>
        {field("upper", upper, onUpperChange, upperError, t("upperBound"))}
      </Box>
    </Box>
  );
}
