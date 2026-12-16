// Bundles the React app with esbuild and compiles Tailwind CSS (v4 compile API).
// Usage: node build.mjs [--watch]
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
// Prefer local node_modules (npm install); fall back to globally installed packages.
const nodePaths = [path.join(here, "node_modules"), "/opt/npm-tools/node_modules",
  "/home/claude/.npm-global/lib/node_modules", "/usr/lib/node_modules"].filter(fs.existsSync);
const req = createRequire(path.join(nodePaths[0], "x.js"));
function resolvePkg(name) {
  for (const p of nodePaths) if (fs.existsSync(path.join(p, name, "package.json"))) return path.join(p, name);
  throw new Error(`cannot find package ${name}; run npm install`);
}
// import() needs file:// URLs: a bare C:\ path is rejected on Windows
const load = (...p) => import(pathToFileURL(path.join(...p)).href);
const esbuild = await load(resolvePkg("esbuild"), "lib", "main.js").then(m => m.default ?? m);
const twDir = resolvePkg("tailwindcss");
const { compile } = await load(twDir, "dist", "lib.mjs");

const out = path.join(here, "dist");
fs.mkdirSync(path.join(out, "assets"), { recursive: true });

async function buildCss() {
  const srcCss = fs.readFileSync(path.join(here, "src", "styles.css"), "utf8");
  const compiler = await compile(srcCss, {
    base: here,
    loadStylesheet: async (id) => {
      const file = id === "tailwindcss" ? "index.css" : id.replace(/^tailwindcss\//, "");
      const p = path.join(twDir, file);
      return { path: p, base: twDir, content: fs.readFileSync(p, "utf8") };
    },
  });
  // Tailwind scans for class candidates: collect every word-like token in the sources.
  const candidates = new Set();
  const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).forEach((e) => {
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p);
    else if (/\.(tsx?|html)$/.test(e.name))
      for (const m of fs.readFileSync(p, "utf8").matchAll(/[A-Za-z0-9_\-:/.\[\]#%()!,]+/g)) candidates.add(m[0]);
  });
  walk(path.join(here, "src"));
  candidates.add("dark");
  fs.writeFileSync(path.join(out, "assets", "app.css"), compiler.build([...candidates]));
}

const options = {
  entryPoints: [path.join(here, "src", "main.tsx")],
  bundle: true, minify: true, sourcemap: false, target: ["es2020"], format: "esm",
  outfile: path.join(out, "assets", "app.js"), nodePaths, jsx: "automatic",
  define: { "process.env.NODE_ENV": '"production"' }, logLevel: "warning",
};
await esbuild.build(options);
await buildCss();
fs.copyFileSync(path.join(here, "src", "index.html"), path.join(out, "index.html"));
const kb = (f) => (fs.statSync(path.join(out, "assets", f)).size / 1024).toFixed(0) + " KB";
console.log(`built dist/: app.js ${kb("app.js")}, app.css ${kb("app.css")}`);
if (process.argv.includes("--watch")) {
  const ctx = await esbuild.context(options);
  await ctx.watch();
  fs.watch(path.join(here, "src"), { recursive: true }, () => buildCss().catch(console.error));
  console.log("watching…");
}
