import lineSvg from "../../../assets/logo/line.svg?raw";

export interface LogoShape {
  path: string;
  width: number;
  height: number;
}

function readShape(svg: string): LogoShape {
  const viewBox = /viewBox="([^"]+)"/.exec(svg)?.[1].split(" ").map(Number);
  return {
    path: /\sd="([^"]+)"/.exec(svg)?.[1] ?? "",
    width: viewBox?.[2] ?? 0,
    height: viewBox?.[3] ?? 0,
  };
}

export const LOGO_LINE = readShape(lineSvg);
