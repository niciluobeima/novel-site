#!/usr/bin/env node
/* 拾卷 · 数据拆分脚本
   输入：js/books.source.js —— 含全部正文的「唯一数据源」（如 3.3MB）
   输出：
     js/books.js              → 纯目录索引（只有章节标题，无正文）→ 首屏秒开
     chapters/{slug}/{i}.js   → 每章正文（只有段落数组）→ 阅读页按需加载

   说明：
     books.source.js 是唯一需要维护/导入的数据文件；
     js/books.js 与 chapters/ 都是本脚本自动生成的产物，请勿手改。

   用法：node scripts/split_books.js
        node scripts/split_books.js --from js/books.source.js   # 自定义源
*/
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.join(__dirname, "..");

// ---------- 解析参数 ----------
let fromArg = null;
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i++) {
  if (argv[i] === "--from" && argv[i + 1]) fromArg = argv[i + 1];
}

const SOURCE_PATH = fromArg
  ? path.resolve(ROOT, fromArg)
  : path.join(ROOT, "js", "books.source.js");
const BOOKS_PATH = path.join(ROOT, "js", "books.js");
const CH_DIR = path.join(ROOT, "chapters");

if (!fs.existsSync(SOURCE_PATH)) {
  console.error("❌ 找不到数据源：" + path.relative(ROOT, SOURCE_PATH));
  console.error("   （预期为 js/books.source.js；可用 --from 指定其他文件）");
  process.exit(1);
}

const src = fs.readFileSync(SOURCE_PATH, "utf8");

const sandbox = { window: {} };
vm.createContext(sandbox);
try {
  vm.runInContext(src, sandbox);
} catch (e) {
  console.error("❌ 解析数据源失败：", e.message);
  process.exit(1);
}
const BOOKS = sandbox.window.BOOKS || {};
const slugs = Object.keys(BOOKS);
if (!slugs.length) {
  console.error("❌ 数据源中没有解析到任何 window.BOOKS[slug] 数据");
  process.exit(1);
}

fs.rmSync(CH_DIR, { recursive: true, force: true });
fs.mkdirSync(CH_DIR, { recursive: true });

const esc = (s) => JSON.stringify(s).replace(/\u2028/g, "\\u2028").replace(/\u2029/g, "\\u2029");

let totalCh = 0;
let totalBytes = 0;
const out = [];
const summary = [];

out.push("/* =====================================================");
out.push("   拾卷 · 书籍目录索引（仅章节标题，正文按需加载）");
out.push("   结构：window.BOOKS[slug] = { title, volumes: [{ name, chapters: [{ title }] }] }");
out.push("   正文位于 chapters/{slug}/{index}.js，由阅读页按需加载。");
out.push("   本文件由 scripts/split_books.js 从 js/books.source.js 自动生成，请勿手改。");
out.push("   ===================================================== */");
out.push("window.BOOKS = window.BOOKS || {};");
out.push("");

for (const slug of slugs) {
  const book = BOOKS[slug];
  const volumes = (book.volumes && book.volumes.length)
    ? book.volumes
    : [{ name: book.title || "", chapters: book.chapters || [] }];
  const dir = path.join(CH_DIR, slug);
  fs.mkdirSync(dir, { recursive: true });

  let idx = 0;
  const volArr = volumes.map((vol) => {
    const chArr = (vol.chapters || []).map((ch) => {
      const content = ch.content || [];
      const key = slug + "/" + idx;
      const payload =
        "window.__CH__=window.__CH__||{};window.__CH__[" +
        esc(key) + "]=" + esc(content) + ";\n";
      fs.writeFileSync(path.join(dir, String(idx).padStart(3, "0") + ".js"), payload, "utf8");
      totalBytes += Buffer.byteLength(payload, "utf8");
      totalCh++;
      idx++;
      return { title: ch.title };
    });
    return { name: vol.name, chapters: chArr };
  });

  summary.push((book.title || slug) + "：" + idx + " 章");

  out.push("window.BOOKS[" + esc(slug) + "] = {");
  out.push("  title: " + esc(book.title || "") + ",");
  out.push("  volumes: [");
  volArr.forEach((vol, vi) => {
    out.push("    {");
    out.push("      name: " + esc(vol.name) + ",");
    out.push("      chapters: [");
    vol.chapters.forEach((ch, ci) => {
      out.push("        { title: " + esc(ch.title) + " }" + (ci < vol.chapters.length - 1 ? "," : ""));
    });
    out.push("      ]");
    out.push("    }" + (vi < volArr.length - 1 ? "," : ""));
  });
  out.push("  ]");
  out.push("};");
  out.push("");
}

out.push("/* 工具函数：展平章节（带卷信息，不含正文） */");
out.push("window.getFlatChapters = function(slug) {");
out.push("  const book = window.BOOKS && window.BOOKS[slug];");
out.push("  if (!book) return [];");
out.push("  if (book.volumes && book.volumes.length) {");
out.push("    const flat = [];");
out.push("    book.volumes.forEach((vol, vi) => {");
out.push("      (vol.chapters || []).forEach((ch, ci) => {");
out.push("        flat.push({ volumeIndex: vi, volumeName: vol.name, chapterIndexInVolume: ci, title: ch.title });");
out.push("      });");
out.push("    });");
out.push("    return flat;");
out.push("  }");
out.push("  return (book.chapters || []).map((ch, ci) => ({ volumeIndex: 0, volumeName: book.title || '', chapterIndexInVolume: ci, title: ch.title }));");
out.push("};");
out.push("window.getBookTotalChapters = function(slug) {");
out.push("  return window.getFlatChapters(slug).length;");
out.push("};");
out.push("");

const newSrc = out.join("\n");
fs.writeFileSync(BOOKS_PATH, newSrc, "utf8");

const kb = (n) => (n / 1024).toFixed(1) + "KB";
console.log("✅ 拆分完成（源：" + path.relative(ROOT, SOURCE_PATH) + "）");
summary.forEach((s) => console.log("   · " + s));
console.log("   目录索引 js/books.js：" + kb(Buffer.byteLength(newSrc, "utf8")));
console.log("   正文分片 chapters/：" + totalCh + " 个文件，" + (totalBytes / 1024 / 1024).toFixed(2) + "MB");
