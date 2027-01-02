import React, { useState, useEffect } from "react";
import PropTypes from "prop-types";
import {
  Box,
  ButtonBase,
  FormControl,
  FormControlLabel,
  FormHelperText,
  ListItemText,
  MenuItem,
  Switch,
  Typography,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import CheckRoundedIcon from "@mui/icons-material/CheckRounded";
import { useTranslation } from "react-i18next";
import SegmentedControl from "../../shared/SegmentedControl";
import FormInputWrapper from "./FormInputWrapper";
import { Input } from "./InputStyles";

/**
 * Renders an HPO form field for parameters chosen out of a set: an enum, or a
 * boolean.
 *
 * The numeric inputs ask for a lower and an upper bound, which is the only
 * shape the optimizer form has ever had. That shape cannot describe this kind
 * of parameter at all: `hinge` is not between `squared_hinge` and anything
 * else, so a search over it is a subset of the options rather than an
 * interval. When the toggle is on this shows which options are in play; when
 * it is off it is an ordinary dropdown for the fixed value.
 *
 * Option labels come from `optionNames`, which the backend emits as
 * `enumNames` alongside `enum`, so the list reads "Log loss" rather than
 * `log_loss`.
 */
function OptimizeSelectInput({
  name,
  label,
  value = {},
  onChange,
  description = "",
  error = undefined,
  placeholder = {},
  options,
  optionNames = undefined,
  externalSwitchState,
}) {
  const theme = useTheme();
  const { t } = useTranslation("configurableObject");
  const { t: tCommon } = useTranslation("common");

  const mergedOptimize = value?.optimize ?? placeholder?.optimize ?? false;
  const mergedFixed = value?.fixed_value ?? placeholder?.fixed_value ?? null;
  const mergedChoices = value?.choices ?? placeholder?.choices ?? options ?? [];

  const [internalSwitchState, setInternalSwitchState] =
    useState(mergedOptimize);

  const isExternallyControlled = externalSwitchState !== undefined;
  const switchState = isExternallyControlled
    ? externalSwitchState
    : internalSwitchState;

  useEffect(() => {
    if (!isExternallyControlled) {
      setInternalSwitchState(mergedOptimize);
    }
  }, [mergedOptimize, isExternallyControlled]);

  const fieldError = (field) =>
    error === undefined
      ? null
      : typeof error === "string"
        ? error
        : error[field] || null;

  const fixedError = !switchState ? fieldError("fixed_value") : null;
  const choicesError = switchState ? fieldError("choices") : null;

  // A boolean has no `enum` to name its two values, so they are named here.
  const nameOf = (option, index) => {
    if (optionNames !== undefined && optionNames[index] !== undefined) {
      return optionNames[index];
    }
    if (typeof option === "boolean") {
      return t(option ? "optionTrue" : "optionFalse");
    }
    // The generic name of "nothing", as in the other forms' dropdowns; a field
    // that declares what null means passes it in optionNames.
    if (option === null) {
      return t("noValue");
    }
    return String(option);
  };

  const handleSwitchChange = () => {
    if (isExternallyControlled) return;
    const toggled = !internalSwitchState;
    setInternalSwitchState(toggled);
    onChange({
      fixed_value: mergedFixed,
      choices: mergedChoices,
      optimize: toggled,
    });
  };

  const toggleChoice = (option) => {
    const selected = mergedChoices.includes(option);
    onChange({
      ...value,
      choices: options.filter((candidate) =>
        candidate === option ? !selected : mergedChoices.includes(candidate),
      ),
    });
  };

  const isBoolean =
    options.length > 0 &&
    options.every((option) => typeof option === "boolean");
  const fixedIndex = options.indexOf(mergedFixed);
  const useSegments =
    options.length === 2 &&
    options.every((option, index) => nameOf(option, index).length <= 12);

  const choiceChipSx = (selected) => ({
    display: "inline-flex",
    alignItems: "center",
    gap: 0.75,
    minHeight: 28,
    px: 1.75,
    borderRadius: `${theme.layout.radius.pill}px`,
    border: `1px solid ${
      selected
        ? alpha(theme.palette.primary.main, 0.55)
        : theme.palette.ui.borderMed
    }`,
    bgcolor: selected
      ? alpha(
          theme.palette.primary.main,
          theme.palette.mode === "dark" ? 0.16 : 0.07,
        )
      : "transparent",
    color: selected ? "primary.main" : "text.secondary",
    fontSize: "subtitle2.fontSize",
    fontWeight: selected ? 600 : 500,
    lineHeight: 1.2,
    transition: "background-color 120ms, border-color 120ms, color 120ms",
    "&:hover": {
      borderColor: theme.palette.primary.main,
      color: "primary.main",
    },
    "&.Mui-focusVisible": {
      outline: `2px solid ${theme.palette.primary.main}`,
      outlineOffset: 1,
    },
  });

  const canOptimize = placeholder?.optimize !== undefined;

  return (
    <FormInputWrapper name={name} description={description}>
      {canOptimize && !isExternallyControlled && (
        <FormControl>
          <FormControlLabel
            label={t("optimize", { name: label || name })}
            control={
              <Switch
                name={name}
                checked={switchState}
                onChange={handleSwitchChange}
              />
            }
          />
        </FormControl>
      )}
      {canOptimize && switchState ? (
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
            {t("searchedOptions")}
          </Typography>
          <Box
            role="group"
            aria-label={t("searchedOptions")}
            sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}
          >
            {options.map((option, index) => {
              const selected = mergedChoices.includes(option);
              return (
                <ButtonBase
                  key={String(option)}
                  role="checkbox"
                  aria-checked={selected}
                  onClick={() => toggleChoice(option)}
                  sx={choiceChipSx(selected)}
                >
                  {selected && <CheckRoundedIcon sx={{ fontSize: 14 }} />}
                  {nameOf(option, index)}
                </ButtonBase>
              );
            })}
          </Box>
          <FormHelperText error={choicesError !== null} sx={{ mx: 0 }}>
            {choicesError ?? t("atLeastTwoOptions")}
          </FormHelperText>
        </Box>
      ) : isBoolean ? (
        <Box
          sx={{ display: "flex", alignItems: "center", gap: 1.5, height: 36 }}
        >
          <Switch
            size="small"
            name={`${name}-fixed`}
            checked={mergedFixed === true}
            onChange={(event) =>
              onChange({ ...value, fixed_value: event.target.checked })
            }
            slotProps={{ input: { "aria-label": label || name } }}
          />
          <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
            {mergedFixed === true
              ? tCommon("common:on")
              : tCommon("common:off")}
          </Typography>
          {fixedError !== null && (
            <FormHelperText error sx={{ m: 0 }}>
              {fixedError}
            </FormHelperText>
          )}
        </Box>
      ) : useSegments ? (
        <Box sx={{ maxWidth: 280 }}>
          <SegmentedControl
            ariaLabel={label || name}
            value={fixedIndex >= 0 ? String(fixedIndex) : null}
            onChange={(index) =>
              onChange({ ...value, fixed_value: options[Number(index)] })
            }
            options={options.map((option, index) => ({
              value: String(index),
              label: nameOf(option, index),
            }))}
          />
          {fixedError !== null && (
            <FormHelperText error sx={{ mx: 0 }}>
              {fixedError}
            </FormHelperText>
          )}
        </Box>
      ) : (
        <Input
          select
          size="small"
          label={label || t("enterValue")}
          name={`${name}-fixed`}
          value={fixedIndex >= 0 ? fixedIndex : ""}
          onChange={(event) =>
            onChange({
              ...value,
              fixed_value: options[Number(event.target.value)],
            })
          }
          error={fixedError !== null}
          helperText={fixedError}
          sx={{ width: "100%" }}
        >
          {options.map((option, index) => (
            <MenuItem key={String(option)} value={index}>
              <ListItemText primary={nameOf(option, index)} />
            </MenuItem>
          ))}
        </Input>
      )}
    </FormInputWrapper>
  );
}

OptimizeSelectInput.propTypes = {
  name: PropTypes.string,
  label: PropTypes.string,
  description: PropTypes.string,
  value: PropTypes.shape({
    optimize: PropTypes.bool,
    fixed_value: PropTypes.oneOfType([PropTypes.string, PropTypes.bool]),
    choices: PropTypes.array,
  }),
  onChange: PropTypes.func.isRequired,
  placeholder: PropTypes.shape({
    optimize: PropTypes.bool,
    fixed_value: PropTypes.oneOfType([PropTypes.string, PropTypes.bool]),
    choices: PropTypes.array,
  }),
  options: PropTypes.array.isRequired,
  optionNames: PropTypes.arrayOf(PropTypes.string),
  error: PropTypes.oneOfType([PropTypes.string, PropTypes.object]),
  externalSwitchState: PropTypes.bool,
};

export default OptimizeSelectInput;
