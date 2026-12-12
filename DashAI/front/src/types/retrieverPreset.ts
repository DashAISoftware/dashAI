export interface RetrieverPresetRecipe {
  key: string;
  /** Friendly, localized name supplied by the backend. */
  display_name: string;
  description: string;
  /** What the preset does, shown in its info dialog. */
  what_it_does: string;
  /** The cases the preset is recommended for, shown in its info dialog. */
  recommended_for: string;
  component: string;
  params: Record<string, unknown>;
}
