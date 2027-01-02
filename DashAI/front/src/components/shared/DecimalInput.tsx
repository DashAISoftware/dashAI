import {
  forwardRef,
  useImperativeHandle,
  useRef,
  useState,
  type ChangeEvent,
  type FocusEvent,
  type InputHTMLAttributes,
  type KeyboardEvent,
  type MouseEvent,
} from "react";
import {
  cleanDecimalText,
  decimalValue,
  isSameDecimal,
  stepDecimal,
  toDecimalText,
  type NumberValue,
} from "../../utils/decimalText";
import "./decimalInput.css";

interface DecimalInputProps extends Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "value" | "onChange" | "step" | "min" | "max"
> {
  value?: NumberValue;
  onChange?: (event: { target: { name: string; value: string } }) => void;
  step?: number;
  min?: number;
  max?: number;
}

const STEPS = [
  { direction: 1, path: "M1 5l4-4 4 4" },
  { direction: -1, path: "M1 1l4 4 4-4" },
] as const;

const DecimalInput = forwardRef<HTMLInputElement, DecimalInputProps>(
  function DecimalInput(
    {
      value,
      onChange,
      onBlur,
      onKeyDown,
      step,
      min,
      max,
      type: _type,
      ...rest
    },
    ref,
  ) {
    const inputRef = useRef<HTMLInputElement>(null);
    useImperativeHandle(ref, () => inputRef.current as HTMLInputElement);
    const [draft, setDraft] = useState<string | null>(null);
    const text =
      draft !== null && isSameDecimal(draft, value)
        ? draft
        : toDecimalText(value);

    const commit = (next: string) => {
      setDraft(next);
      onChange?.({
        target: { name: rest.name ?? "", value: decimalValue(next) },
      });
    };

    const handleChange = (event: ChangeEvent<HTMLInputElement>) => {
      const input = event.target;
      const typed = input.value;
      const caret = input.selectionStart ?? typed.length;
      const clean = cleanDecimalText(typed);
      const next = clean ?? text;
      if (next !== typed) {
        const position = Math.max(0, caret - (typed.length - next.length));
        input.value = next;
        input.setSelectionRange(position, position);
      }
      if (clean !== null) commit(clean);
    };

    const move = (direction: 1 | -1) => {
      if (rest.disabled || rest.readOnly) return;
      commit(stepDecimal(text, direction, { step, min, max }));
    };

    const handleKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
      if (event.key === "ArrowUp" || event.key === "ArrowDown") {
        event.preventDefault();
        move(event.key === "ArrowUp" ? 1 : -1);
      }
      onKeyDown?.(event);
    };

    const handleBlur = (event: FocusEvent<HTMLInputElement>) => {
      setDraft(null);
      onBlur?.(event);
    };

    const handleStep = (event: MouseEvent, direction: 1 | -1) => {
      event.preventDefault();
      inputRef.current?.focus();
      move(direction);
    };

    return (
      <>
        <input
          {...rest}
          ref={inputRef}
          type="text"
          inputMode="decimal"
          autoComplete="off"
          value={text}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          onBlur={handleBlur}
        />
        <span className="decimal-steps" aria-hidden>
          {STEPS.map(({ direction, path }) => (
            <span
              key={direction}
              onMouseDown={(event) => handleStep(event, direction)}
            >
              <svg width="10" height="6" viewBox="0 0 10 6" fill="none">
                <path d={path} stroke="currentColor" strokeWidth="1.5" />
              </svg>
            </span>
          ))}
        </span>
      </>
    );
  },
);

export default DecimalInput;
