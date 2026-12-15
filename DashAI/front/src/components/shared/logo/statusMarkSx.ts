import lineUrl from "../../../assets/logo/line.svg";
import { LOGO_LINE } from "./logoShapes";

const WIDTH = 14;
const HEIGHT = (WIDTH * LOGO_LINE.height) / LOGO_LINE.width;
const BORDER = 1;
const MASK = `url("${lineUrl}")`;

export function statusMarkSx(color: string, corner: number) {
  return {
    content: '""',
    position: "absolute",
    top: -(BORDER + HEIGHT) / 2,
    left: corner - BORDER,
    width: WIDTH,
    height: HEIGHT,
    backgroundColor: color,
    maskImage: MASK,
    maskSize: "100% 100%",
    maskRepeat: "no-repeat",
    WebkitMaskImage: MASK,
    WebkitMaskSize: "100% 100%",
    WebkitMaskRepeat: "no-repeat",
    pointerEvents: "none",
  } as const;
}
