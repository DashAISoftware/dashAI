import react from "@vitejs/plugin-react";
import { defineConfig, transformWithEsbuild } from "vite";

const jsxInJs = {
  name: "treat-js-as-jsx",
  async transform(code, id) {
    const file = id.replace(/\\/g, "/").split("?")[0];
    if (file.includes("/node_modules/") || !/\/src\/.*\.js$/.test(file)) {
      return null;
    }
    return transformWithEsbuild(code, id, {
      loader: "jsx",
      jsx: "automatic",
    });
  },
};

export default defineConfig({
  plugins: [jsxInJs, react()],
  server: {
    port: 3000,
  },
  build: {
    outDir: "build",
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks(id) {
          const locale = id.match(/\/locales\/([a-z]+)\/[^/]+\.json$/);
          if (locale && locale[1] !== "en") {
            return `locale-${locale[1]}`;
          }
          return undefined;
        },
      },
    },
  },
  optimizeDeps: {
    esbuildOptions: {
      loader: {
        ".js": "jsx",
      },
    },
  },
});
