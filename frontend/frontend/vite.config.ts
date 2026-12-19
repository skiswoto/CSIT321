import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Send API calls to the backend (uvicorn on port 8000), so the page and
    // the API share one origin and the browser needs no CORS setup.
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        // Keep the browser-facing host so the API can validate the Origin
        // header on login and other CSRF-protected requests.
        changeOrigin: false,
      },
    },
  },
});
