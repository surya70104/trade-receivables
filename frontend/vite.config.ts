import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Frontend on 3020 (decision DEC-10). Calls under /api are passed on to the backend on 8020,
// so the browser talks to one address and development needs no CORS settings.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: "127.0.0.1",
    port: 3020,
    strictPort: true,
    // No other web page, not even one on another local port, may read through this server.
    cors: false,
    // Lets people open the app through an ngrok link. There is no sign-in: anyone with the
    // link can read and change every engagement.
    allowedHosts: [".ngrok-free.app", ".ngrok-free.dev", ".ngrok.app", ".ngrok.dev", ".ngrok.io"],
    proxy: {
      "/api": "http://127.0.0.1:8020",
    },
  },
});
