import axios from "axios";
import type { AxiosInstance } from "axios";
import { enqueueSnackbar } from "notistack";
import i18n from "../utils/i18n";

const api: AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
  // Send the launch secret cookie on every request, including the dev setup
  // where the frontend (port 3000) and the API (port 8000) are different
  // origins.
  withCredentials: true,
  paramsSerializer: (params) => {
    const sp = new URLSearchParams();
    for (const [key, val] of Object.entries(params)) {
      if (Array.isArray(val)) {
        val.forEach((v) => sp.append(key, String(v)));
      } else if (val !== null && val !== undefined) {
        sp.append(key, String(val));
      }
    }
    return sp.toString();
  },
});

api.interceptors.request.use((config) => {
  config.headers = config.headers ?? {};
  const lang = (i18n as any).language.split("-")[0];
  config.headers["Accept-Language"] = lang;
  return config;
});

// The backend refuses API requests that lack this launch's secret cookie
// (HttpOnly, SameSite=Strict). It sets the cookie when it serves /app/; the
// dev frontend is served by Vite, so it asks for it explicitly.
const LAUNCH_SECRET_ERROR = "launch_secret_required";
let pendingLaunchSession: Promise<void> | null = null;

export function startLaunchSession(): Promise<void> {
  if (!pendingLaunchSession) {
    pendingLaunchSession = api
      .get("/v1/auth/launch")
      .then(() => undefined)
      .finally(() => {
        pendingLaunchSession = null;
      });
  }
  return pendingLaunchSession;
}

// After a backend restart the cookie holds the previous launch's secret: get
// the new one and retry the request once.
api.interceptors.response.use(undefined, async (error) => {
  const config = error.config;
  if (
    config &&
    !config._launchRetried &&
    error.response?.status === 401 &&
    error.response.data?.code === LAUNCH_SECRET_ERROR
  ) {
    config._launchRetried = true;
    await startLaunchSession();
    return api(config);
  }
  return Promise.reject(error);
});

const OTHER_ORIGIN_ERROR = "other_origin";

async function readErrorBody(data: unknown): Promise<any> {
  if (!(data instanceof Blob)) return data;
  try {
    return JSON.parse(await data.text());
  } catch {
    return null;
  }
}

api.interceptors.response.use(undefined, async (error) => {
  if (error.response?.status === 403) {
    const body = await readErrorBody(error.response.data);
    if (body?.code === OTHER_ORIGIN_ERROR) {
      enqueueSnackbar(body.detail, {
        key: OTHER_ORIGIN_ERROR,
        preventDuplicate: true,
        variant: "error",
        autoHideDuration: 20000,
        style: { maxWidth: 480 },
      });
    }
  }
  return Promise.reject(error);
});

export default api;
