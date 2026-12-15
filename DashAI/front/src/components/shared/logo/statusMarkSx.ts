import lineUrl from "../../../assets/logo/line.svg";
import { LOGO_LINE } from "./logoShapes";

const WIDTH = 14;
const HEIGHT = (WIDTH * LOGO_LINE.height) / LOGO_LINE.width;
const MASK = `url("${lineUrl}")`;

export function statusMarkSx(color: string) {
  return {
    content: '""',
    position: "absolute",
    top: 0,
    left: 16,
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
