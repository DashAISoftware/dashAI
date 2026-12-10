const FOLDERS =
  /(\b[A-Za-z]:[\\/]+(?:[^\\/\r\n"'<>|:*?]*[\\/]+)*)|(^|[\s"'(=[])(~?\/+(?:[^\s\\/"'<>|:*?]+\/+)+)/g;

export const stripFolders = (text) =>
  typeof text === "string"
    ? text.replace(FOLDERS, (match, drive, lead) => (drive ? "" : lead))
    : text;
