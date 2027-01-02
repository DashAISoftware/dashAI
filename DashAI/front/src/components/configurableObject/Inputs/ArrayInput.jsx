import React, { useEffect, useRef, useState } from "react";
import PropTypes from "prop-types";
import {
  Box,
  FormControl,
  FormHelperText,
  IconButton,
  InputAdornment,
  Stack,
  Tooltip,
  Typography,
} from "@mui/material";
import AddRoundedIcon from "@mui/icons-material/AddRounded";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";
import { useTranslation } from "react-i18next";
import DashButton from "../../shared/DashButton";
import InputWithDebounce from "../../shared/InputWithDebounce";
import useDebounce from "../../../hooks/useDebounce";
import DecimalInput from "../../shared/DecimalInput";
import { numberInputAttributes } from "../../../utils/numberStep";
import {
  escapeText,
  unescapeText,
  visibleWhitespace,
} from "../../../utils/textEscapes";
import FormInputWrapper from "./FormInputWrapper";
import SelectInput from "./SelectInput";
import { Input } from "./InputStyles";

/**
 * How a list's items are entered, from the item's schema: a number, a text, a
 * choice among options, or anything else, which keeps the comma separated box.
 */
const itemKind = (itemSchema) => {
  if (Array.isArray(itemSchema?.enum)) return "enum";
  switch (itemSchema?.type) {
    case "integer":
    case "number":
      return "number";
    case "string":
      return "text";
    default:
      return "other";
  }
};

/** The value of a row just added, before anything is typed in it. */
const emptyItem = (kind) => (kind === "text" ? "" : null);

const sameValue = (a, b) => Object.is(a, b) || (a == null && b == null);

const toText = (kind, value) => {
  if (kind === "text") return escapeText(value ?? "");
  return value === null || value === undefined ? "" : String(value);
};

// A number item keeps what was typed, decimals included, so an integer item
// holding 1.5 is flagged by the form's validation instead of being cut to 1.
const fromText = (kind, text) => {
  if (kind === "text") return unescapeText(text);
  return text === "" ? null : Number(text);
};

function ItemLine({ children, onRemove, disabled }) {
  const { t } = useTranslation("configurableObject");
  return (
    <Box sx={{ display: "flex", alignItems: "flex-start", gap: 1 }}>
      <Box sx={{ flex: 1, minWidth: 0 }}>{children}</Box>
      <Tooltip title={t("removeItem")}>
        <span>
          <IconButton
            aria-label={t("removeItem")}
            onClick={onRemove}
            disabled={disabled}
            size="small"
            sx={{ mt: 0.75, color: "text.secondary" }}
          >
            <CloseRoundedIcon sx={{ fontSize: 18 }} />
          </IconButton>
        </span>
      </Tooltip>
    </Box>
  );
}

ItemLine.propTypes = {
  children: PropTypes.node.isRequired,
  onRemove: PropTypes.func.isRequired,
  disabled: PropTypes.bool,
};

/**
 * One item of the list: its input and the button that removes it.
 *
 * The row keeps the text as typed and hands the value up after a pause or
 * when it loses focus. It reads the value again only when it changes from
 * outside the row, so a half typed escape such as a lone `\` is not rewritten
 * while it is being typed.
 */
function ItemRow({
  kind,
  itemSchema,
  value,
  onCommit,
  onRemove,
  canRemove,
  error,
  disabled,
  label,
}) {
  const { t } = useTranslation("configurableObject");
  const [text, setText] = useState(() => toText(kind, value));
  const lastCommitted = useRef(value);
  const debouncedText = useDebounce(text, 300);

  const commit = (typed) => {
    const parsed = fromText(kind, typed);
    if (!sameValue(parsed, value)) {
      lastCommitted.current = parsed;
      onCommit(parsed);
    }
  };

  useEffect(() => {
    // The value this row handed up comes back: the text is already right.
    if (sameValue(value, lastCommitted.current)) return;
    lastCommitted.current = value;
    setText(toText(kind, value));
  }, [value, kind]);

  const commitRef = useRef(commit);
  commitRef.current = commit;
  useEffect(() => {
    commitRef.current(debouncedText);
  }, [debouncedText]);

  const marker = kind === "text" ? visibleWhitespace(value) : null;
  const endAdornment = marker ? (
    <InputAdornment position="end">
      <Typography
        variant="body2"
        sx={{
          color: "text.secondary",
          ...(marker.empty ? {} : { fontFamily: "fontFamilyMono" }),
        }}
      >
        {marker.empty ? t("emptyText") : marker.shown}
      </Typography>
    </InputAdornment>
  ) : undefined;

  return (
    <ItemLine onRemove={onRemove} disabled={disabled || !canRemove}>
      <Input
        size="small"
        value={text}
        onChange={(event) => setText(event.target.value)}
        onBlur={() => commit(text)}
        type="text"
        autoComplete="off"
        disabled={disabled}
        error={Boolean(error)}
        helperText={error}
        sx={(theme) =>
          kind === "text"
            ? {
                "& .MuiOutlinedInput-input": {
                  fontFamily: theme.typography.fontFamilyMono,
                },
              }
            : {}
        }
        slotProps={{
          input:
            kind === "number"
              ? { inputComponent: DecimalInput }
              : { endAdornment },
          htmlInput: {
            "aria-label": label,
            ...(kind === "number" ? numberInputAttributes(itemSchema) : {}),
          },
        }}
      />
    </ItemLine>
  );
}

ItemRow.propTypes = {
  kind: PropTypes.oneOf(["number", "text"]).isRequired,
  itemSchema: PropTypes.object,
  value: PropTypes.any,
  onCommit: PropTypes.func.isRequired,
  onRemove: PropTypes.func.isRequired,
  canRemove: PropTypes.bool.isRequired,
  error: PropTypes.string,
  disabled: PropTypes.bool,
  label: PropTypes.string,
};

/**
 * The comma separated box lists of other item types keep. No list drawn by
 * the generic form has such items today.
 */
function CommaArrayInput({ name, label, value, onChange, error, disabled }) {
  const joined = (Array.isArray(value) ? value : []).join(",");
  return (
    <InputWithDebounce
      name={name}
      label={label}
      value={joined}
      onChange={(text) =>
        onChange(
          String(text)
            .split(",")
            .filter((item) => item !== ""),
        )
      }
      autoComplete="off"
      disabled={disabled}
      error={Boolean(error)}
      helperText={error}
    />
  );
}

CommaArrayInput.propTypes = {
  name: PropTypes.string,
  label: PropTypes.string,
  value: PropTypes.array,
  onChange: PropTypes.func.isRequired,
  error: PropTypes.string,
  disabled: PropTypes.bool,
};

/**
 * A list parameter, one row per item.
 *
 * Each row's input follows the item's schema: a number input with the item's
 * bounds, a select for an item with options, or a text input. A text item is
 * written with escapes (`\n`, `\t`, `\r`, `\\`) and an empty or whitespace
 * item is marked at the end of its row, so what is stored is exactly what was
 * written: nothing is trimmed and an empty text stays an empty text. Rows are
 * added and removed with buttons, within the list's `minItems` and `maxItems`.
 *
 * @param {string} name name of the input to use as an identifier
 * @param {string} label the parameter's name
 * @param {Array} value the list
 * @param {function} onChange receives the whole new list
 * @param {string|Array} error the list's error, or one per item
 * @param {string} description the parameter's description
 * @param {object} itemSchema JSON schema of one item
 * @param {number} minItems fewest items the list takes
 * @param {number} maxItems most items the list takes
 * @param {boolean} disabled renders every row and button inert
 */
function ArrayInput({
  name,
  label,
  value = [],
  onChange,
  error = undefined,
  description,
  itemSchema = { type: "string" },
  minItems = 0,
  maxItems = undefined,
  disabled = false,
}) {
  const { t } = useTranslation("configurableObject");
  const kind = itemKind(itemSchema);
  const items = Array.isArray(value) ? value : [];
  // A list shorter than it may be still shows the rows it needs, empty.
  const rows =
    items.length >= minItems
      ? items
      : [...items, ...Array(minItems - items.length).fill(emptyItem(kind))];

  // Each row keeps its identity while rows around it are removed, so text
  // being typed in one row never moves to another.
  const nextId = useRef(0);
  const ids = useRef([]);
  if (ids.current.length !== rows.length) {
    ids.current = rows.map(() => (nextId.current += 1));
  }

  const listError = typeof error === "string" ? error : undefined;
  const itemErrors = Array.isArray(error) ? error : [];
  const canAdd = maxItems === undefined || rows.length < maxItems;
  const canRemove = rows.length > minItems;

  const setItem = (index, itemValue) => {
    const next = [...rows];
    next[index] = itemValue;
    onChange(next);
  };
  const removeItem = (index) => {
    ids.current = ids.current.filter((_, position) => position !== index);
    onChange(rows.filter((_, position) => position !== index));
  };
  const addItem = () => {
    ids.current = [...ids.current, (nextId.current += 1)];
    onChange([...rows, emptyItem(kind)]);
  };

  if (kind === "other") {
    return (
      <FormInputWrapper name={name} description={description}>
        <FormControl error={Boolean(error)} fullWidth>
          <CommaArrayInput
            name={name}
            label={label}
            value={items}
            onChange={onChange}
            error={listError}
            disabled={disabled}
          />
        </FormControl>
      </FormInputWrapper>
    );
  }

  return (
    <FormInputWrapper name={name} description={description}>
      <FormControl error={Boolean(listError)} fullWidth>
        <Stack spacing={2}>
          {rows.map((item, index) => {
            const rowLabel = `${label} ${index + 1}`;
            const rowError =
              typeof itemErrors[index] === "string"
                ? itemErrors[index]
                : undefined;
            if (kind === "enum") {
              return (
                <ItemLine
                  key={ids.current[index]}
                  onRemove={() => removeItem(index)}
                  disabled={disabled || !canRemove}
                >
                  <SelectInput
                    name={`${name}.${index}`}
                    label={rowLabel}
                    value={item}
                    onChange={(itemValue) => setItem(index, itemValue)}
                    error={rowError}
                    description=""
                    options={itemSchema.enum}
                    optionNames={itemSchema.enumNames}
                    disabled={disabled}
                  />
                </ItemLine>
              );
            }
            return (
              <ItemRow
                key={ids.current[index]}
                kind={kind}
                itemSchema={itemSchema}
                value={item}
                onCommit={(itemValue) => setItem(index, itemValue)}
                onRemove={() => removeItem(index)}
                canRemove={canRemove}
                error={rowError}
                disabled={disabled}
                label={rowLabel}
              />
            );
          })}
          <Box>
            <DashButton
              tone="text"
              startIcon={<AddRoundedIcon />}
              onClick={addItem}
              disabled={disabled || !canAdd}
              sx={{ ml: "-6px" }}
            >
              {t("addItem")}
            </DashButton>
          </Box>
        </Stack>
        {kind === "text" && (
          <FormHelperText error={false}>{t("textItemEscapes")}</FormHelperText>
        )}
        {listError && <FormHelperText error>{listError}</FormHelperText>}
      </FormControl>
    </FormInputWrapper>
  );
}

ArrayInput.propTypes = {
  name: PropTypes.string.isRequired,
  value: PropTypes.arrayOf(PropTypes.any),
  label: PropTypes.string.isRequired,
  onChange: PropTypes.func.isRequired,
  description: PropTypes.string,
  error: PropTypes.oneOfType([PropTypes.string, PropTypes.array]),
  itemSchema: PropTypes.object,
  minItems: PropTypes.number,
  maxItems: PropTypes.number,
  disabled: PropTypes.bool,
};

export default ArrayInput;
