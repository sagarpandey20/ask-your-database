import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // During development, pass /api requests on to the FastAPI server.
    // The browser then sees a single address, so no CORS setup is needed.
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  // Vitest reads this. jsdom is a pretend browser that runs inside Node.
  test: { environment: "jsdom" },
});
