import {
  generateSequentialName as generateSequentialNameJs,
  getNextAvailableName as getNextAvailableNameJs,
  toSentenceCase as toSentenceCaseJs,
} from "./nameGenerator";

interface Named {
  name: string;
}

export const generateSequentialName =
  generateSequentialNameJs as unknown as (options: {
    base: string;
    items: Named[];
    spaced?: boolean;
  }) => { defaultName: string };

export const getNextAvailableName = getNextAvailableNameJs as unknown as (
  name: string,
  items: Named[],
) => string;

export const toSentenceCase = toSentenceCaseJs as unknown as (
  text: string,
  language?: string,
) => string;
