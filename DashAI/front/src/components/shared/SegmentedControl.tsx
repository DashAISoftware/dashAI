import { useRef, type ComponentType, type KeyboardEvent } from "react";
import { Box, ButtonBase } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";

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
  const buttonsRef = useRef<(HTMLButtonElement | null)[]>([]);
  const enabled = options
    .map((option, index) => ({ option, index }))
    .filter(({ option }) => !option.disabled);
  const activeIndex = options.findIndex((option) => option.value === value);
  const tabStop =
    activeIndex >= 0 && !options[activeIndex].disabled
      ? activeIndex
      : (enabled[0]?.index ?? -1);

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (enabled.length === 0) return;
    const current = enabled.findIndex(
      ({ index }) => index === (activeIndex >= 0 ? activeIndex : tabStop),
    );
    let next: number;
    if (event.key === "ArrowRight" || event.key === "ArrowDown")
      next = (current + 1) % enabled.length;
    else if (event.key === "ArrowLeft" || event.key === "ArrowUp")
      next = (current - 1 + enabled.length) % enabled.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = enabled.length - 1;
    else return;
    event.preventDefault();
    const target = enabled[next];
    buttonsRef.current[target.index]?.focus();
    if (target.option.value !== value) onChange(target.option.value);
  };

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
            ref={(node: HTMLButtonElement | null) => {
              buttonsRef.current[index] = node;
            }}
            role="radio"
            aria-checked={active}
            tabIndex={index === tabStop ? 0 : -1}
            disabled={disabled}
            onClick={() => onChange(optionValue)}
            onKeyDown={handleKeyDown}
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
