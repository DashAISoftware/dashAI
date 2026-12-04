export interface NamedComponent {
  name: string;
  display_name?: string | null;
}

export const componentLabel = (
  name: string,
  components?: NamedComponent[] | null,
): string =>
  components?.find((component) => component.name === name)?.display_name ||
  name;

export const componentLabels = (
  components?: NamedComponent[] | null,
): Record<string, string> =>
  Object.fromEntries(
    (components ?? []).map((component) => [
      component.name,
      component.display_name || component.name,
    ]),
  );
