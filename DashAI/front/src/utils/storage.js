const attempt = (action, fallback) => {
  try {
    return action();
  } catch {
    return fallback;
  }
};

const createSafeStorage = (name) => ({
  getItem: (key) => attempt(() => window[name].getItem(key), null),
  setItem: (key, value) => attempt(() => window[name].setItem(key, value)),
  removeItem: (key) => attempt(() => window[name].removeItem(key)),
});

export const safeLocalStorage = createSafeStorage("localStorage");
export const safeSessionStorage = createSafeStorage("sessionStorage");
