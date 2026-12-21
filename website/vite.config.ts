import { readFileSync } from "node:fs";
import { defineConfig, type Plugin } from "vite";

// SITE_BASE is the path the host serves the site under; SITE_URL is the full public address once Harsh publishes
// it. Without SITE_URL the share image stays relative and the sitemap lists no page, so no local address leaks.
const siteUrl = (process.env.SITE_URL ?? "").replace(/\/?$/, process.env.SITE_URL ? "/" : "");

// Claim sentences go into the static page at build time, so nothing shifts when data.json arrives; main.ts
// writes the same text again from data.json, and build/check_projection.py compares both to claims.json.
function staticClaims(): Plugin {
  const claims: { id: string; text: string }[] = JSON.parse(readFileSync(new URL("../claims.json", import.meta.url), "utf8")).claims;
  const esc = (t: string) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  return {
    name: "static-claims",
    transformIndexHtml(html) {
      return html.replace(/(data-claim="(C\d+)"[^>]*>)[^<]*(<\/)/g, (_m, open: string, id: string, close: string) => {
        const c = claims.find((x) => x.id === id);
        if (!c) throw new Error(`unknown claim ${id}`);
        return open + esc(c.text) + close;
      });
    },
  };
}

function publishUrls(): Plugin {
  return {
    name: "publish-urls",
    transformIndexHtml(html) {
      if (!siteUrl) return html;
      return html
        .replace('content="share.png"', `content="${siteUrl}share.png"`)
        .replace("</title>", `</title>\n  <link rel="canonical" href="${siteUrl}">`);
    },
    generateBundle() {
      this.emitFile({type: "asset", fileName: "robots.txt", source: "User-agent: *\nDisallow: /\n"});
    },
  };
}

export default defineConfig({
  base: process.env.SITE_BASE ?? "/",
  plugins: [staticClaims(), publishUrls()],
  build: { outDir: "dist", emptyOutDir: true, assetsInlineLimit: 0, rollupOptions: { input: { main: "index.html", notfound: "404.html" } } },
});
