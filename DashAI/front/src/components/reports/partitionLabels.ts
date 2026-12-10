import type { TFunction } from "i18next";

const PARTITION_KEYS: Record<string, string> = {
  Train: "train",
  Test: "test",
  Validation: "validation",
  "Whole dataset": "wholeDataset",
};

type Artifact = Record<string, unknown>;

interface ArtifactGroup {
  title?: string | null;
  artifacts: Artifact[];
}

export function partitionLabel(title: string, t: TFunction): string {
  const key = PARTITION_KEYS[title];
  return key ? t(`reports:partition.${key}`) : title;
}

export function localizePartitionLines(text: string, t: TFunction): string {
  return text
    .split("\n")
    .map((line) => {
      const cut = line.indexOf(": ");
      if (cut < 0) return line;
      const head = line.slice(0, cut);
      if (!PARTITION_KEYS[head]) return line;
      return `${partitionLabel(head, t)}: ${line.slice(cut + 2)}`;
    })
    .join("\n");
}

export function localizePartitions(
  items: Artifact[],
  t: TFunction,
): Artifact[] {
  return items.map((item) => {
    if (item.type !== "grouped" || !Array.isArray(item.groups)) return item;
    const groups = (item.groups as ArtifactGroup[]).map((group) =>
      group.title ? { ...group, title: partitionLabel(group.title, t) } : group,
    );
    return { ...item, groups };
  });
}
