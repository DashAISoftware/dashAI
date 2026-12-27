import type { StatusMarkState } from "../components/shared/logo/StatusMark";

export function jobMarkState(status: string): StatusMarkState {
  switch (status) {
    case "started":
      return "active";
    case "not_started":
      return "waiting";
    case "cancelled":
      return "partial";
    default:
      return "done";
  }
}

export function runMarkState(status: number): StatusMarkState {
  switch (status) {
    case 2:
      return "active";
    case 1:
      return "waiting";
    case 5:
      return "partial";
    default:
      return "done";
  }
}
