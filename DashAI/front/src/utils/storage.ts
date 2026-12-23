type StorageName = "localStorage" | "sessionStorage";

export interface SafeStorage {
  getItem: (key: string) => string | null;
  setItem: (key: string, value: string) => void;
  removeItem: (key: string) => void;
}

const attempt = <T>(action: () => T, fallback: T): T => {
  try {
    return action();
  } catch {
    return fallback;
  }
};

const createSafeStorage = (name: StorageName): SafeStorage => ({
  getItem: (key) => attempt(() => window[name].getItem(key), null),
  setItem: (key, value) =>
    attempt(() => window[name].setItem(key, value), undefined),
  removeItem: (key) => attempt(() => window[name].removeItem(key), undefined),
});

export const safeLocalStorage = createSafeStorage("localStorage");
export const safeSessionStorage = createSafeStorage("sessionStorage");
