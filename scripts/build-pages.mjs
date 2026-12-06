import { cp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { resolve } from "node:path";

const root = resolve(import.meta.dirname, "..");
const output = resolve(root, "public");
const template = await readFile(resolve(root, "templates/index.html"), "utf8");
const html = template.replaceAll(
  /\{\{\s*url_for\('static',\s*filename='([^']+)'\)\s*\}\}/g,
  (_, file) => `/static/${file}`,
);

if (html.includes("{{") || html.includes("}}")) {
  throw new Error("O template ainda contém marcação Jinja não convertida.");
}

await rm(output, { recursive: true, force: true });
await mkdir(resolve(output, "static"), { recursive: true });
await writeFile(resolve(output, "index.html"), html);
await cp(resolve(root, "static"), resolve(output, "static"), { recursive: true });
