import type { ComponentType } from "react";
import { Box, ButtonBase } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import useRovingTabIndex from "./useRovingTabIndex";

export interface SegmentOption {
  value: string;
  label: string;
  disabled?: boolean;
  Icon?: ComponentType<SvgIconProps>;
}

interface SegmentedControlProps {
  options: SegmentOption[];
  value: string | null | undefined;
  onChange: (value: string) => void;
  ariaLabel: string;
}

export default function SegmentedControl({
  options,
  value,
  onChange,
  ariaLabel,
}: SegmentedControlProps) {
  const theme = useTheme();
  const activeIndex = options.findIndex((option) => option.value === value);
  const itemProps = useRovingTabIndex({
    count: options.length,
    activeIndex,
    onSelect: (index) => onChange(options[index].value),
    isDisabled: (index) => Boolean(options[index].disabled),
    verticalArrows: true,
  });

  return (
    <Box
      role="radiogroup"
      aria-label={ariaLabel}
      sx={{
        display: "grid",
        gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))`,
        gap: 0.5,
        p: 0.5,
        borderRadius: `${theme.layout.radius.control}px`,
        bgcolor: "background.box",
        border: `1px solid ${theme.palette.ui.borderMed}`,
      }}
    >
      {options.map(({ value: optionValue, label, disabled, Icon }, index) => {
        const active = value === optionValue;
        return (
          <ButtonBase
            key={optionValue}
            {...itemProps(index)}
            role="radio"
            aria-checked={active}
            disabled={disabled}
            onClick={() => onChange(optionValue)}
            sx={{
              minHeight: 30,
              px: 1.5,
              py: 0.5,
              gap: 1.25,
              minWidth: 0,
              borderRadius: `${theme.layout.radius.control - 2}px`,
              fontSize: 12.5,
              fontWeight: 600,
              lineHeight: 1.25,
              textAlign: "center",
              color: active ? "primary.main" : "text.secondary",
              bgcolor: active ? "background.paper" : "transparent",
              boxShadow: active
                ? `0 1px 2px ${alpha(theme.palette.common.black, 0.12)}`
                : "none",
              "&.Mui-disabled": { color: "text.disabled", opacity: 0.6 },
              "&.Mui-focusVisible": {
                outline: `2px solid ${theme.palette.primary.main}`,
              },
            }}
          >
            {Icon && <Icon sx={{ fontSize: 16, flexShrink: 0 }} />}
            {label}
          </ButtonBase>
        );
      })}
    </Box>
  );
}
