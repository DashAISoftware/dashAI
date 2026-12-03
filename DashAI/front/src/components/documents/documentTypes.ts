import type { ComponentType } from "react";
import type { Theme } from "@mui/material/styles";
import type { TFunction } from "i18next";
import type {
  IDocumentContentItem,
  IDocumentContentPage,
  IDocumentOutlineItem,
} from "../../api/documents";
import DocumentRendererView from "./DocumentRenderer";
import DocumentKindFilterView from "./DocumentKindFilter";
import {
  countKinds as countKindsJs,
  kindColor as kindColorJs,
  kindLabel as kindLabelJs,
  orderedKinds as orderedKindsJs,
  scrollToPage as scrollToPageJs,
  scrollToPosition as scrollToPositionJs,
} from "./documentKinds";

export type OutlineItem = IDocumentOutlineItem;
export type ContentItem = IDocumentContentItem;
export type ContentPage = IDocumentContentPage;
export type KindCounts = Record<string, number>;

export type FetchPage = (
  contentType: string,
  offset: number,
  limit: number,
) => Promise<ContentPage>;

export type FetchOutline = () => Promise<{ items: OutlineItem[] }>;

export interface PagedContent {
  items: ContentItem[];
  total: number;
  loading: boolean;
  failed: boolean;
  loadMore: () => Promise<void>;
  loadThrough: (position: number) => Promise<void>;
}

export const countKinds = countKindsJs as unknown as (
  outline: OutlineItem[],
) => KindCounts;

export const orderedKinds = orderedKindsJs as unknown as (
  counts: KindCounts,
) => string[];

export const kindColor = kindColorJs as unknown as (
  theme: Theme,
  kind: string,
) => string;

export const kindLabel = kindLabelJs as unknown as (
  t: TFunction,
  kind: string,
) => string;

export const scrollToPage = scrollToPageJs as unknown as (
  page: number,
) => boolean;

export const scrollToPosition = scrollToPositionJs as unknown as (
  position: number,
  highlightColor: string,
) => boolean;

export const DocumentRenderer =
  DocumentRendererView as unknown as ComponentType<{
    items: ContentItem[];
    mode: "read" | "structure";
    showKinds?: boolean;
    totalPages?: number | null;
  }>;

export const DocumentKindFilter =
  DocumentKindFilterView as unknown as ComponentType<{
    counts: KindCounts;
    selected: string[];
    onChange: (kinds: string[]) => void;
    shown: number;
  }>;
