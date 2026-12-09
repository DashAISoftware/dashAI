const WINDOWS_FOLDERS =
  /(?:\b[A-Za-z]:[\\/]|\\\\)(?:[^\\/:*?"<>|\r\n]*[\\/])+/g;
const POSIX_FOLDERS = /(?<![\w.:/~-])\/(?:[^/\s:'"]+\/)+/g;

export default function redactPaths(text: string): string {
  return text.replace(WINDOWS_FOLDERS, "").replace(POSIX_FOLDERS, "");
}
