/* 验证阅读设置：字号 A-/A+、行距多档、字体切换、自动下一章开关，
   以及各项 CSS 变量是否被正确写入 body、是否持久化到 localStorage */
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");

const ROOT = path.join(__dirname, "..");
const novelsJs = fs.readFileSync(path.join(ROOT, "js/novels.js"), "utf8");
const booksJs = fs.readFileSync(path.join(ROOT, "js/books.js"), "utf8");
const mainJs = fs.readFileSync(path.join(ROOT, "js/main.js"), "utf8");
const readerHtml = fs.readFileSync(path.join(ROOT, "reader.html"), "utf8")
  .replace(/<script src="[^"]*"><\/script>/g, "");

const dom = new JSDOM(readerHtml, {
  url: "http://localhost/reader.html?slug=jinshi&ch=0",
  runScripts: "outside-only",
  pretendToBeVisual: true,
  beforeParse(window) {
    window.scrollTo = () => {};
    window.matchMedia = window.matchMedia || (() => ({ matches: false, addListener() {}, removeListener() {} }));
  }
});
const { window } = dom;
window.eval(novelsJs);
window.eval(booksJs);
window.eval(mainJs);

const results = [];
function check(name, ok, extra) {
  results.push({ name, ok });
  console.log((ok ? "✅" : "❌") + " " + name + (extra ? " — " + extra : ""));
}
const click = async (el) => {
  el.dispatchEvent(new window.Event("click", { bubbles: true }));
  await new Promise(r => setTimeout(r, 30));
};

(async () => {
  await new Promise(r => setTimeout(r, 300));
  const doc = window.document;
  const body = doc.body;

  check("初始字号/行距/字体已写入",
    body.style.getPropertyValue("--reader-size") === "17px" &&
    body.style.getPropertyValue("--reader-line") === "2" &&
    body.style.getPropertyValue("--reader-font").includes("Serif"),
    `size=${body.style.getPropertyValue("--reader-size")}, line=${body.style.getPropertyValue("--reader-line")}`);

  await click(doc.querySelector("#fontSizePlus"));
  await click(doc.querySelector("#fontSizePlus"));
  check("A+ 增大字号（17→20）", body.style.getPropertyValue("--reader-size") === "20px",
    body.style.getPropertyValue("--reader-size"));
  check("字号数值显示同步", doc.querySelector("#fontSizeValue").textContent === "20",
    doc.querySelector("#fontSizeValue").textContent);

  await click(doc.querySelector("#fontSizeMinus"));
  check("A- 减小字号（20→18）", body.style.getPropertyValue("--reader-size") === "18px",
    body.style.getPropertyValue("--reader-size"));

  await click(doc.querySelector(".rs-opt[data-line='2.8']"));
  check("行距「疏朗」生效", body.style.getPropertyValue("--reader-line") === "2.8",
    body.style.getPropertyValue("--reader-line"));
  check("行距按钮高亮", doc.querySelector(".rs-opt[data-line='2.8']").classList.contains("active"));

  const lineOpts = doc.querySelectorAll(".rs-opt[data-line]").length;
  check("行距档位数 ≥5", lineOpts >= 5, `${lineOpts} 档`);

  await click(doc.querySelector(".rs-opt[data-fontfam='kai']"));
  check("字体「楷体」生效", body.style.getPropertyValue("--reader-font").includes("Kai"),
    body.style.getPropertyValue("--reader-font"));
  check("字体按钮高亮", doc.querySelector(".rs-opt[data-fontfam='kai']").classList.contains("active"));
  const fontOpts = doc.querySelectorAll(".rs-opt[data-fontfam]").length;
  check("字体选项数 ≥4", fontOpts >= 4, `${fontOpts} 种`);

  // 自动下一章：单枚开关
  const sw = doc.querySelector("#autoNextSwitch");
  check("自动下一章开关存在且默认开启", !!sw && sw.getAttribute("aria-checked") === "true",
    sw ? `aria-checked=${sw.getAttribute("aria-checked")}` : "元素缺失");
  const buf = () => body.style.getPropertyValue("--reader-buffer").trim();
  check("开启时章末缓冲 40vh", buf() === "40vh", buf());
  await click(sw);
  check("点击开关 → 关闭（状态同步）", !sw.classList.contains("on") && sw.getAttribute("aria-checked") === "false",
    `class=${sw.className}, aria=${sw.getAttribute("aria-checked")}`);
  check("关闭后章末缓冲压到 24px", buf() === "24px", buf());
  await click(sw);
  check("再点 → 开启并恢复 40vh 缓冲", sw.classList.contains("on") && buf() === "40vh", `class=${sw.className}, buf=${buf()}`);

  const saved = JSON.parse(window.localStorage.getItem("shijuan_reader_settings_v1") || "{}");
  check("设置已持久化", saved.fontSize === 18 && saved.lineHeight === 2.8 && saved.fontFamily === "kai",
    JSON.stringify(saved));

  const failed = results.filter(r => !r.ok);
  console.log("\n========== 汇总 ==========");
  console.log(`通过 ${results.length - failed.length}/${results.length}`);
  window.close();
  process.exit(failed.length ? 1 : 0);
})().catch(err => { console.error("异常：", err); process.exit(1); });
