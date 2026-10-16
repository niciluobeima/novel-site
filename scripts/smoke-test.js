/* 拾卷站点端到端冒烟测试（无需浏览器、无需起本地服务）

   说明：
   - 用 jsdom 直接加载【真实 HTML 模板】+【真实 js/novels.js、js/books.js】；
   - 关键：shim 掉 <script src="chapters/..."> 的加载动作，改为从磁盘读取同名
     分片文件并求值，从而走 main.js 【真实的按需加载路径】。
     这样一旦「文件名/路径约定」或「目录索引」与代码对不上，测试立刻失败
     —— 这正是"第二章打不开"这类问题的根因所在。
   - 覆盖：首页(搜索/分类) → 详情页(两本书) → 目录页(全部/按卷) → 阅读页
     (首章/第二章/跨卷/末章/目录抽屉/下一章/无进度条) → 书架 → 静态资源体检
     → 分片清单与索引瘦身
*/
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");

const ROOT = path.join(__dirname, "..");
const results = [];
function check(name, ok, extra) {
  results.push({ name, ok });
  console.log((ok ? "✅" : "❌") + " " + name + (extra ? " — " + extra : ""));
}

// ---------- 读取数据与脚本 ----------
const novelsJs = fs.readFileSync(path.join(ROOT, "js/novels.js"), "utf8");
const booksJs = fs.readFileSync(path.join(ROOT, "js/books.js"), "utf8");
const mainJs = fs.readFileSync(path.join(ROOT, "js/main.js"), "utf8");
const cssText = fs.readFileSync(path.join(ROOT, "css/style.css"), "utf8");
// 手机端媒体查询片段（jsdom 不做真实布局计算，故手机端规则用文本断言校验）
const mobileCss = cssText.slice(cssText.indexOf("@media (max-width:720px)"));

// 直接从 js/books.js 解析目录索引，用于交叉校验渲染结果
function loadBooks() {
  const w = {};
  new (require("vm").Script)("var window=this;" + booksJs).runInNewContext(w);
  return w.BOOKS;
}
const BOOKS = loadBooks();
const volsOf = slug => BOOKS[slug].volumes || [];
const nonEmptyVols = slug => volsOf(slug).filter(v => (v.chapters || []).length > 0);
const emptyVols = slug => volsOf(slug).filter(v => (v.chapters || []).length === 0).map(v => v.name);

const SLUG = "jinshi";
const BOOK_NAME = "烬世：灰域觉醒";
const TOTAL_CHAPTERS = 518;
const VOLUME_COUNT = 5;
const SLUG2 = "nily";
const BOOK2_NAME = "逆炼长生";
const TOTAL2_CHAPTERS = 300;
const VOLUME2_COUNT = 3;

// ---------- jsdom 骨架 ----------
function makeDom(html, url, opts) {
  opts = opts || {};
  const dom = new JSDOM(html.replace(/<script src="[^"]*"><\/script>/g, ""), {
    url: url || "http://localhost/index.html",
    runScripts: "outside-only",
    pretendToBeVisual: true,
    beforeParse(window) {
      window.scrollTo = () => {};
      window.matchMedia = window.matchMedia || (() => ({ matches: false, addListener() {}, removeListener() {} }));
      if (opts.seed) {
        Object.keys(opts.seed).forEach(k => window.localStorage.setItem(k, opts.seed[k]));
      }
    }
  });
  const hits = installChapterLoader(dom);
  dom.__chapterHits = hits;
  dom.window.eval(novelsJs);
  dom.window.eval(booksJs);
  dom.window.eval(mainJs);
  return dom;
}

// 把 chapters/xxx/yyy.js 的 <script> 加载改写到磁盘，模拟真实网络加载
function installChapterLoader(dom) {
  const { window } = dom;
  const hits = [];
  const attach = parent => {
    const orig = parent.appendChild.bind(parent);
    parent.appendChild = function (el) {
      if (el && el.tagName === "SCRIPT" && typeof el.src === "string" && el.src.indexOf("/chapters/") !== -1) {
        const rel = el.src.split("/chapters/")[1].split("?")[0];
        hits.push(rel);
        const file = path.join(ROOT, "chapters", ...rel.split("/"));
        setTimeout(() => {
          if (!fs.existsSync(file)) {
            if (typeof el.onerror === "function") el.onerror(new Error("404 " + rel));
            return;
          }
          try {
            window.eval(fs.readFileSync(file, "utf8"));
          } catch (e) {
            if (typeof el.onerror === "function") el.onerror(e);
            return;
          }
          if (typeof el.onload === "function") el.onload();
        }, 0);
      }
      return orig(el);
    };
  };
  attach(window.document.head);
  attach(window.document.body);
  return hits;
}

const q = (dom, sel) => dom.window.document.querySelector(sel);
const qa = (dom, sel) => dom.window.document.querySelectorAll(sel);
const txt = (dom, sel) => (q(dom, sel)?.textContent || "").trim();
const wait = ms => new Promise(r => setTimeout(r, ms || 250));
const click = (dom, el) => el.dispatchEvent(new dom.window.Event("click", { bubbles: true }));

(async () => {
  const homeHtml = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
  const detailHtml = fs.readFileSync(path.join(ROOT, "novel.html"), "utf8");
  const chapHtml = fs.readFileSync(path.join(ROOT, "chapters.html"), "utf8");
  const readerHtml = fs.readFileSync(path.join(ROOT, "reader.html"), "utf8");
  const shelfHtml = fs.readFileSync(path.join(ROOT, "library.html"), "utf8");

  /* ================= 1. 首页（书城） ================= */
  console.log("\n【1】首页 / 书城");
  const home = makeDom(homeHtml, "http://localhost/index.html");
  await wait(300);
  const expectBooks = home.window.NOVELS.length;
  check("首页渲染小说卡片", qa(home, ".novel-card").length === expectBooks, `共 ${qa(home, ".novel-card").length} 本（期望 ${expectBooks}）`);
  check("首页品牌标题含「拾卷」", txt(home, ".hero-center h1").indexOf("拾卷") !== -1, txt(home, ".hero-center h1"));

  const chips = qa(home, "#homeChips .chip");
  check("首页分类 chip 数量与分类一致", chips.length === Object.keys(home.window.CATEGORIES).length, `${chips.length} 个`);

  // 逐个分类筛选：都应至少留下书，且不超过总数
  let catOk = true, catDetail = [];
  for (const chip of qa(home, "#homeChips .chip")) {
    click(home, chip);
    await wait(120);
    const n = qa(home, ".novel-card").length;
    catDetail.push(`${chip.textContent.trim()}:${n}`);
    if (n < 1 || n > expectBooks) catOk = false;
  }
  check("分类筛选逐个可用", catOk, catDetail.join(" "));
  // 复位到「全部」，避免分类筛选影响后面的搜索断言
  const allChip = q(home, "#homeChips .chip[data-cat='all']");
  if (allChip) click(home, allChip);
  await wait(150);
  check("分类复位到「全部」", qa(home, ".novel-card").length === expectBooks, `${qa(home, ".novel-card").length} 本`);

  const searchInput = q(home, "#homeSearchInput");
  searchInput.value = "烬世";
  searchInput.dispatchEvent(new home.window.Event("input", { bubbles: true }));
  await wait(300);
  const s1 = qa(home, ".novel-card").length;
  const s1n = txt(home, ".novel-card .nc-name");
  check("搜索「烬世」", s1 === 1 && s1n.indexOf("烬世") !== -1, `${s1} 本 / ${s1n}`);

  searchInput.value = "逆炼";
  searchInput.dispatchEvent(new home.window.Event("input", { bubbles: true }));
  await wait(300);
  const s2n = txt(home, ".novel-card .nc-name");
  check("搜索「逆炼」命中第二本书", s2n.indexOf("逆炼") !== -1, s2n);

  searchInput.value = "";
  searchInput.dispatchEvent(new home.window.Event("input", { bubbles: true }));
  await wait(300);
  check("清空搜索恢复全部", qa(home, ".novel-card").length === expectBooks, `${qa(home, ".novel-card").length} 本`);
  check("书城等页面仍有页脚", !!q(home, "#siteFooter"));
  home.window.close();

  /* ================= 2. 详情页 ================= */
  console.log("\n【2】书籍详情页");
  const detail = makeDom(detailHtml, `http://localhost/novel.html?slug=${SLUG}`);
  await wait(300);
  check("详情页书名", txt(detail, ".detail-info h1").indexOf(BOOK_NAME) !== -1, txt(detail, ".detail-info h1"));
  check("详情页动作按钮存在", qa(detail, ".detail-actions .btn").length >= 1);
  check("详情页分卷卡片", qa(detail, ".detail-vol-card").length === nonEmptyVols(SLUG).length, `${qa(detail, ".detail-vol-card").length} 个`);
  detail.window.close();

  const detail2 = makeDom(detailHtml, `http://localhost/novel.html?slug=${SLUG2}`);
  await wait(300);
  check("第二本书详情页书名", txt(detail2, ".detail-info h1").indexOf(BOOK2_NAME) !== -1, txt(detail2, ".detail-info h1"));
  check("第二本书分卷卡片（空占位卷已跳过）", qa(detail2, ".detail-vol-card").length === nonEmptyVols(SLUG2).length, `${qa(detail2, ".detail-vol-card").length} 个`);
  detail2.window.close();

  /* ================= 3. 章节目录页 ================= */
  console.log("\n【3】章节目录页");
  const chapters = makeDom(chapHtml, `http://localhost/chapters.html?slug=${SLUG}`);
  await wait(300);
  check("目录页章节总数", qa(chapters, ".chapter-item").length === TOTAL_CHAPTERS, `${qa(chapters, ".chapter-item").length} 章`);
  check("目录页按卷分组", qa(chapters, ".chapter-vol-head").length === VOLUME_COUNT, `${qa(chapters, ".chapter-vol-head").length} 卷`);
  check("目录页卷 chip 数量", qa(chapters, "#volChips .chip").length === VOLUME_COUNT + 1, `${qa(chapters, "#volChips .chip").length} 个（含"全部"）`);
  chapters.window.close();

  const chapters2 = makeDom(chapHtml, `http://localhost/chapters.html?slug=${SLUG2}`);
  await wait(300);
  check("第二本书目录章节总数", qa(chapters2, ".chapter-item").length === TOTAL2_CHAPTERS, `${qa(chapters2, ".chapter-item").length} 章`);
  check("第二本书目录按卷分组（有章节的卷）", qa(chapters2, ".chapter-vol-head").length === nonEmptyVols(SLUG2).length, `${qa(chapters2, ".chapter-vol-head").length} 个 / 有章节的卷 ${nonEmptyVols(SLUG2).length} 个`);
  const emptyAll = emptyVols(SLUG).concat(emptyVols(SLUG2));
  if (emptyAll.length) console.log("ℹ️  数据中存在空占位卷（渲染层已自动跳过，不影响展示）：" + emptyAll.join(" / "));
  check("卷分组数与「有章节的卷」完全一致", qa(chapters, ".chapter-vol-head").length === nonEmptyVols(SLUG).length && qa(chapters2, ".chapter-vol-head").length === nonEmptyVols(SLUG2).length, `${qa(chapters, ".chapter-vol-head").length}/${nonEmptyVols(SLUG).length} + ${qa(chapters2, ".chapter-vol-head").length}/${nonEmptyVols(SLUG2).length}`);
  chapters2.window.close();

  /* ================= 4. 阅读页（走真实按需加载） ================= */
  console.log("\n【4】阅读页（真实分片按需加载）");
  const reader = makeDom(readerHtml, `http://localhost/reader.html?slug=${SLUG}&ch=0`);
  await wait(400);
  check("首章标题", txt(reader, ".reader-title").indexOf("第1章") !== -1, txt(reader, ".reader-title"));
  check("首章正文段落", qa(reader, ".reader-content p").length >= 3, `${qa(reader, ".reader-content p").length} 段`);
  check("首章分片真实加载", reader.__chapterHits.some(h => h === `${SLUG}/000.js`), reader.__chapterHits.join(","));
  check("阅读页无进度条元素", !q(reader, "#readerProgressFill") && !q(reader, ".reader-progress-bar"));
  check("阅读进度写入 localStorage", (reader.window.localStorage.getItem("shijuan_shelf_v1") || "").indexOf(SLUG) !== -1);
  check("全屏按钮存在", !!q(reader, "#readerFullBtn"));
  check("阅读页无页脚（不干扰自动下一章）", !q(reader, "#siteFooter"));
  check("阅读页底部有空白缓冲", !!q(reader, ".reader-bottom-buffer"));
  check("开启自动下一章时缓冲 = 40vh", (reader.window.document.body.style.getPropertyValue("--reader-buffer") || "").trim() === "40vh", reader.window.document.body.style.getPropertyValue("--reader-buffer"));

  // 目录抽屉
  const catBtn = q(reader, "#readerCatalogBtn");
  if (catBtn) {
    click(reader, catBtn);
    await wait(60);
    check("目录抽屉可打开", q(reader, "#readerCatalog")?.classList.contains("open") === true);
    check("目录抽屉章节数", qa(reader, ".rc-item").length === TOTAL_CHAPTERS, `${qa(reader, ".rc-item").length} 章`);
    const closeBtn = q(reader, "#readerCatalogClose");
    if (closeBtn) click(reader, closeBtn);
    await wait(60);
    check("目录抽屉可关闭", q(reader, "#readerCatalog")?.classList.contains("open") === false);
  }
  check("章节下拉按卷分组", qa(reader, "#chapterSelect optgroup").length === VOLUME_COUNT, `${qa(reader, "#chapterSelect optgroup").length} 个`);
  check("自动下一章开关默认开启", !!q(reader, "#autoNextSwitch.rs-switch.on") && q(reader, "#autoNextSwitch").getAttribute("aria-checked") === "true");
  // 点击开关：应关掉、写入 localStorage，并把章末缓冲压到最小
  click(reader, q(reader, "#autoNextSwitch"));
  await wait(80);
  const sw = q(reader, "#autoNextSwitch");
  const savedSettings = JSON.parse(reader.window.localStorage.getItem("shijuan_reader_settings_v1") || "{}");
  check("开关可关闭（视觉/无障碍状态同步）", !sw.classList.contains("on") && sw.getAttribute("aria-checked") === "false" && sw.dataset.autonext === "off", `class=${sw.className} aria=${sw.getAttribute("aria-checked")}`);
  check("开关状态已持久化", savedSettings.autoNext === false, JSON.stringify(savedSettings));
  check("关闭后章末缓冲随之压到 24px", (reader.window.document.body.style.getPropertyValue("--reader-buffer") || "").trim() === "24px", reader.window.document.body.style.getPropertyValue("--reader-buffer"));
  // 再点一次应恢复
  click(reader, sw);
  await wait(80);
  check("开关可再次开启", q(reader, "#autoNextSwitch").classList.contains("on") && JSON.parse(reader.window.localStorage.getItem("shijuan_reader_settings_v1")).autoNext === true);
  reader.window.close();

  // 第二章：必须能正常看到内容（用户曾反馈"只有第一章"）
  const reader2 = makeDom(readerHtml, `http://localhost/reader.html?slug=${SLUG}&ch=1`);
  await wait(400);
  const ch2Title = txt(reader2, ".reader-title");
  const ch2Paras = qa(reader2, ".reader-content p").length;
  check("第二章标题可读", ch2Title.indexOf("第2章") !== -1, ch2Title);
  check("第二章正文已渲染", ch2Paras >= 3, `${ch2Paras} 段`);
  check("第二章分片真实加载", reader2.__chapterHits.some(h => h === `${SLUG}/001.js`), reader2.__chapterHits.join(","));
  check("第二章无加载错误提示", !q(reader2, ".reader-error"), txt(reader2, ".reader-error"));
  // 下一章：002 → 003
  const n2 = q(reader2, "#nextCh");
  if (n2) {
    click(reader2, n2);
    await wait(120);
    check("第二章→下一章切换", txt(reader2, ".reader-title").indexOf("第3章") !== -1, txt(reader2, ".reader-title"));
  }
  reader2.window.close();

  // 跨卷边界：卷一末章(ch=94) → 卷二首章(第96章)
  const readerB = makeDom(readerHtml, `http://localhost/reader.html?slug=${SLUG}&ch=94`);
  await wait(400);
  check("跨卷边界·卷一末章", txt(readerB, ".reader-title").indexOf("第95章") !== -1, txt(readerB, ".reader-title"));
  const nB = q(readerB, "#nextCh");
  if (nB) {
    click(readerB, nB);
    await wait(150);
    check("跨卷边界·跳入卷二首章", txt(readerB, ".reader-title").indexOf("第96章") !== -1, txt(readerB, ".reader-title"));
  }
  readerB.window.close();

  // 第二本书首章
  const readerN = makeDom(readerHtml, `http://localhost/reader.html?slug=${SLUG2}&ch=0`);
  await wait(400);
  check("第二本书首章可读", qa(readerN, ".reader-content p").length >= 3, txt(readerN, ".reader-title"));
  check("第二本书分片真实加载", readerN.__chapterHits.some(h => h.indexOf(`${SLUG2}/`) === 0), readerN.__chapterHits.join(","));
  readerN.window.close();

  // 末章
  const readerEnd = makeDom(readerHtml, `http://localhost/reader.html?slug=${SLUG}&ch=${TOTAL_CHAPTERS - 1}`);
  await wait(400);
  check("末章正文可读", qa(readerEnd, ".reader-content p").length >= 3, txt(readerEnd, ".reader-title"));
  const endNext = q(readerEnd, "#nextCh");
  check("末章无下一章", !endNext || endNext.hasAttribute("disabled"));
  check("末章无进度条", !q(readerEnd, "#readerProgressFill"));
  check("末章收起空白缓冲", q(readerEnd, ".reader-bottom-buffer")?.style.display === "none", q(readerEnd, ".reader-bottom-buffer")?.style.display);
  readerEnd.window.close();

  // 「停在本章」时缓冲压到最小（不留大片空白）
  const readerOff = makeDom(readerHtml, `http://localhost/reader.html?slug=${SLUG}&ch=0`, {
    seed: { shijuan_reader_settings_v1: JSON.stringify({ theme: "sepia", fontSize: 17, lineHeight: 2, fontFamily: "serif", autoNext: false }) }
  });
  await wait(400);
  check("关闭自动下一章时缓冲压到 24px", (readerOff.window.document.body.style.getPropertyValue("--reader-buffer") || "").trim() === "24px", readerOff.window.document.body.style.getPropertyValue("--reader-buffer"));
  readerOff.window.close();

  /* ================= 5. 书架 ================= */
  console.log("\n【5】书架");
  const shelf = makeDom(shelfHtml, "http://localhost/library.html", {
    seed: {
      shijuan_shelf_v1: JSON.stringify([
        { slug: SLUG, name: BOOK_NAME, coverClass: "c3", chapterIndex: 1, chapterTitle: "第2章 零级废物", total: TOTAL_CHAPTERS, updatedAt: Date.now() },
        { slug: SLUG2, name: BOOK2_NAME, coverClass: "c1", chapterIndex: 0, chapterTitle: "第001章", total: TOTAL2_CHAPTERS, updatedAt: Date.now() - 1000 }
      ])
    }
  });
  await wait(300);
  check("书架渲染两本最近阅读", qa(shelf, ".shelf-card").length === 2, `${qa(shelf, ".shelf-card").length} 本`);
  check("书架显示阅读进度", txt(shelf, ".shelf-progress").indexOf("第2章") !== -1, txt(shelf, ".shelf-progress"));
  shelf.window.close();

  /* ================= 6. 静态资源体检 ================= */
  console.log("\n【6】静态资源与首屏体检");
  const htmls = { "index.html": homeHtml, "novel.html": detailHtml, "chapters.html": chapHtml, "reader.html": readerHtml, "library.html": shelfHtml };
  const gfont = Object.keys(htmls).filter(k => /fonts\.(googleapis|gstatic)\.com/.test(htmls[k]) || /fonts\.(googleapis|gstatic)\.com/.test(cssText));
  check("无 Google Fonts 外链（字体已本地化）", gfont.length === 0, gfont.join(","));
  check("CSS 无残留进度条样式", !/reader-progress(-bar|-fill)?\s*\{/.test(cssText));
  check("CSS 含系统字体栈", /system-ui|-apple-system|PingFang|Microsoft YaHei/i.test(cssText));
  check("手机端书城 3 列网格", /\.novel-grid\s*\{\s*grid-template-columns\s*:\s*repeat\(3\s*,\s*1fr\)/.test(cssText));
  check("手机端书架 3 列网格", /\.shelf-grid\s*\{\s*grid-template-columns\s*:\s*repeat\(3\s*,\s*1fr\)/.test(mobileCss));
  check("手机端书架标题区已收紧", /\.shelf-hero\s*\{\s*padding:\s*84px\s+0/.test(mobileCss) && /\.shelf-hero\s+\.section-sub\s*\{\s*display:\s*none/.test(mobileCss) && /\.shelf-hero\s+\.section-tag\s*\{\s*display:\s*none/.test(mobileCss));
  check("手机端书架卡片紧凑（方形封面/去重复书名）", /\.shelf-card\s+\.shelf-cover\s*\{\s*aspect-ratio:\s*1\/1/.test(mobileCss) && /\.shelf-card\s+\.shelf-name\s*\{\s*display:\s*none/.test(mobileCss));
  check("正文尺寸走 CSS 变量（手机端不再硬编码）", /\.reader-content[\s\S]{0,400}?var\(--reader-size[,)]/.test(cssText));
  check("章末缓冲样式存在且可调", /\.reader-bottom-buffer\{[^}]*height:\s*var\(--reader-buffer/.test(cssText));

  /* ---- PWA 体检 ---- */
  const manifestPath = path.join(ROOT, "manifest.webmanifest");
  const swPath = path.join(ROOT, "sw.js");
  const iconDir = path.join(ROOT, "icons");
  const hasManifest = fs.existsSync(manifestPath);
  const hasSw = fs.existsSync(swPath);
  const manifestText = hasManifest ? fs.readFileSync(manifestPath, "utf8") : "";
  const swText = hasSw ? fs.readFileSync(swPath, "utf8") : "";
  const icons = hasManifest && fs.existsSync(iconDir) ? fs.readdirSync(iconDir) : [];
  const manifestObj = hasManifest ? JSON.parse(manifestText) : {};

  check("PWA manifest 存在且为合法 JSON", hasManifest && manifestText.trim().startsWith("{"), manifestPath);
  check("PWA manifest 含 192/512 图标", hasManifest &&
    manifestObj.icons.some(i => i.sizes === "192x192" && i.purpose === "any") &&
    manifestObj.icons.some(i => i.sizes === "512x512" && i.purpose === "any") &&
    manifestObj.icons.some(i => i.sizes === "512x512" && i.purpose === "maskable"), JSON.stringify((manifestObj.icons || []).map(i => i.sizes)));
  check("PWA 图标文件齐全（192/512/maskable/favicon/apple-touch）", icons.includes("icon-192.png") && icons.includes("icon-512.png") && icons.includes("icon-maskable-512.png") && icons.includes("favicon-32.png") && icons.includes("apple-touch-icon-180.png"), icons.join(","));
  check("Service Worker 存在", hasSw, swPath);
  check("SW 预缓存核心壳", /PRECACHE/.test(swText) && /index\.html/.test(swText));
  check("SW 处理正文分片离线", /chapters\//.test(swText) && /networkFirst/.test(swText));
  check("所有页面注册 SW", Object.keys(htmls).every(k => /serviceWorker\.register\('\.\/sw\.js'\)/.test(htmls[k])));
  check("所有页面含 manifest 链接", Object.keys(htmls).every(k => /rel="manifest"\s+href="manifest\.webmanifest"/.test(htmls[k])));
  check("所有页面含 theme-color", Object.keys(htmls).every(k => /name="theme-color"\s+content="#F8F2E6"/.test(htmls[k])));
  check("所有页面含 apple-touch-icon", Object.keys(htmls).every(k => /rel="apple-touch-icon"/.test(htmls[k])));

  /* ================= 7. 分片清单与索引瘦身 ================= */
  console.log("\n【7】分片清单与索引瘦身");
  function shardDir(slug) {
    const d = path.join(ROOT, "chapters", slug);
    return fs.existsSync(d) ? fs.readdirSync(d).filter(f => f.endsWith(".js")) : [];
  }
  const s1files = shardDir(SLUG), s2files = shardDir(SLUG2);
  check("主书分片数量", s1files.length === TOTAL_CHAPTERS, `${s1files.length} 个`);
  check("第二本书分片数量", s2files.length === TOTAL2_CHAPTERS, `${s2files.length} 个`);
  const nameOk = s1files.every((f, i) => f === String(i).padStart(3, "0") + ".js");
  check("分片命名零填充三位且连续", nameOk, s1files.length ? `${s1files[0]} … ${s1files[s1files.length - 1]}` : "无");

  // 抽样：随机 6 个分片必须能被正确求值并产出正文
  const sampleIdx = [0, 1, 80, 200, 300, TOTAL_CHAPTERS - 1];
  let sampleOk = true, sampleMsg = [];
  for (const i of sampleIdx) {
    const w = {};
    try {
      const src = fs.readFileSync(path.join(ROOT, "chapters", SLUG, String(i).padStart(3, "0") + ".js"), "utf8");
      new (require("vm").Script)("var window = this; window.__CH__ = window.__CH__ || {};" + src).runInNewContext(w);
      const data = w.__CH__[`${SLUG}/${i}`];
      sampleOk = sampleOk && Array.isArray(data) && data.length >= 3;
      sampleMsg.push(`${i}:${Array.isArray(data) ? data.length : "×"}段`);
    } catch (e) { sampleOk = false; sampleMsg.push(`${i}:异常`); }
  }
  check("抽样分片可解析且有正文", sampleOk, sampleMsg.join(" "));

  const booksSize = fs.statSync(path.join(ROOT, "js/books.js")).size;
  check("目录索引已瘦身（<100KB 且无正文）", booksSize < 100 * 1024 && !/[\u4e00-\u9fa5]{200,}/.test(booksJs), `${(booksSize / 1024).toFixed(1)} KB`);
  const sourceSize = fs.statSync(path.join(ROOT, "js/books.source.js")).size;
  check("唯一正文源存在", sourceSize > 1024 * 1024, `${(sourceSize / 1048576).toFixed(2)} MB`);
  check("索引中已声明自动生成", booksJs.indexOf("请勿手改") !== -1 || booksJs.indexOf("自动生成") !== -1);

  /* ================= 汇总 ================= */
  const failed = results.filter(r => !r.ok);
  console.log("\n========== 汇总 ==========");
  console.log(`通过 ${results.length - failed.length}/${results.length}`);
  if (failed.length) {
    console.log("失败项：");
    failed.forEach(f => console.log(" - " + f.name));
    process.exit(1);
  } else {
    console.log("🎉 全部通过！");
    process.exit(0);
  }
})().catch(err => {
  console.error("测试异常：", err);
  process.exit(1);
});
