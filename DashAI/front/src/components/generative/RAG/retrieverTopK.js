/** Smallest Top K the slider offers. */
export const TOP_K_MIN = 1;

/** Largest Top K the slider offers. Higher values come from the advanced dialog. */
export const TOP_K_MAX = 20;

/**
 * Top K a session gets when it does not choose one. Mirrors `DEFAULT_TOP_K` in
 * the backend's `models/RAG/RAG_defaults.py`.
 */
export const DEFAULT_TOP_K = 10;

/**
 * Whether a value is a non-null, non-array object.
 *
 * @param {unknown} value - The value to inspect.
 * @returns {boolean} True for a plain object-like value.
 */
function isObjectLike(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

/**
 * How many chunks a retriever reference returns.
 *
 * Mirrors the backend's `effective_top_k` in
 * `services/RAG/retriever_presets.py`: a reference's own `top_k` (or
 * `max_chunks`) bounds the result, and otherwise the children's values add up.
 * A reference that exposes none of them has no Top K to show, which is a null
 * and not a zero: callers must not draw a control for it.
 *
 * @param {object|null|undefined} ref - A `{component, params}` retriever
 *   reference.
 * @returns {number|null} The chunk count, or null when it cannot be determined.
 */
export function effectiveTopK(ref) {
  const params = ref?.params;
  if (!isObjectLike(params)) return null;
  if (Number.isInteger(params.top_k)) return params.top_k;
  if (Number.isInteger(params.max_chunks)) return params.max_chunks;
  if (Array.isArray(params.children) && params.children.length > 0) {
    let total = 0;
    for (const child of params.children) {
      const childTopK = effectiveTopK(child);
      if (childTopK === null) return null;
      total += childTopK;
    }
    return total;
  }
  return null;
}

/**
 * Whether the reference carries its own `top_k`, so it can be set in place.
 * A composite that only sums its children does not.
 *
 * @param {object|null|undefined} ref - A `{component, params}` reference.
 * @returns {boolean} True when `params.top_k` is an integer.
 */
export function hasOwnTopK(ref) {
  return isObjectLike(ref?.params) && Number.isInteger(ref.params.top_k);
}

/**
 * Whether a Top K can be shown on the slider.
 *
 * @param {number|null} topK - The Top K to check.
 * @returns {boolean} True for an integer within the slider's range.
 */
export function isSliderTopK(topK) {
  return Number.isInteger(topK) && topK >= TOP_K_MIN && topK <= TOP_K_MAX;
}

/**
 * Bring a Top K into the slider's range.
 *
 * @param {number|null} topK - The Top K to clamp. Null means "unknown".
 * @returns {number} The default for an unknown value, else the value limited to
 *   the slider's range.
 */
export function clampTopK(topK) {
  if (!Number.isInteger(topK)) return DEFAULT_TOP_K;
  return Math.min(TOP_K_MAX, Math.max(TOP_K_MIN, topK));
}
