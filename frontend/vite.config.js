import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const server = "http://127.0.0.1:5000";
const data = "^/(profile|liked-songs|playlists|albums|artists|podcasts|my-episodes|analyze_|artist_|similar_artists|genre_evolution|get_lyrics|lyrics_topics|track_sound|spotify/|api/)";

/** The font, and in the demo its data and the script that reads them, start to load before the main script is read. */
const early = (demo) => ({
  name: "early",
  transformIndexHtml: {
    order: "post",
    handler: (html, { bundle }) => {
      if (!bundle) return [];
      const file = (name) => (demo ? "./" : "/") + Object.keys(bundle).find((path) => name.test(path));
      return [
        { rel: "preload", as: "font", type: "font/woff2", href: file(/manrope-latin.*woff2$/) },
        ...(demo ? [{ rel: "preload", as: "fetch", href: "demo.json" }, { rel: "modulepreload", href: file(/demoServer.*js$/) }] : []),
      ].map((attrs) => ({ tag: "link", attrs: { crossorigin: "", ...attrs } }));
    },
  },
});

/** npm run build: the interface for the server. npm run build:demo: the one that answers from demo.json, for GitHub Pages. */
export default defineConfig(({ mode }) => ({
  base: mode === "demo" ? "./" : "/",
  build: { outDir: "build", assetsDir: "static" },
  plugins: [react(), early(mode === "demo")],
  server: {
    proxy: {
      "^/(login|callback|logout)": server,
      // /albums/<id> is both a page and its data: a browser that opens the address gets the page
      [data]: { target: server, bypass: (request) => (request.headers.accept?.includes("text/html") ? "/index.html" : undefined) },
    },
  },
}));
