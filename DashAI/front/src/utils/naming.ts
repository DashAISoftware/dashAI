import {
  generateSequentialName as generateSequentialNameJs,
  getNextAvailableName as getNextAvailableNameJs,
} from "./nameGenerator";

interface Named {
  name: string;
}

export const generateSequentialName =
  generateSequentialNameJs as unknown as (options: {
    base: string;
    items: Named[];
  }) => { defaultName: string };

export const getNextAvailableName = getNextAvailableNameJs as unknown as (
  name: string,
  items: Named[],
) => string;
