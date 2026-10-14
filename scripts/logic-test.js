/* 拾卷 · jsdom 逻辑验证
   在 Node 中用 jsdom 模拟浏览器 DOM，验证 main.js 的渲染逻辑。
   不依赖真实浏览器网络，直接加载数据文件 + 页面模板。
   当前数据源：《烬世：灰域觉醒》（slug: jinshi，五卷合并，461 章）。
   覆盖功能：首页/详情页（分卷卡片可点、继续阅读）/按卷目录/阅读页（进度条、目录抽屉、跨卷）/书架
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

// 读取数据文件
const novelsJs = fs.readFileSync(path.join(ROOT, "js/novels.js"), "utf8");
const booksJs = fs.readFileSync(path.join(ROOT, "js/books.js"), "utf8");
const mainJs = fs.readFileSync(path.join(ROOT, "js/main.js"), "utf8");

const SLUG = "jinshi";
const BOOK_NAME = "烬世：灰域觉醒";
const TOTAL_CHAPTERS = 461;
const VOLUME_COUNT = 5;
// 阅读页测试用到的章节（拆包后正文在 chapters/ 独立文件，jsdom 不自动加载）
const NEEDED_CH = [0, 1, 79, 80, TOTAL_CHAPTERS - 1];

function injectChapters(window) {
  window.__CH__ = window.__CH__ || {};
  NEEDED_CH.forEach(i => {
    const f = path.join(ROOT, "chapters", SLUG, String(i).padStart(3, "0") + ".js");
    if (fs.existsSync(f)) window.eval(fs.readFileSync(f, "utf8"));
  });
}

function makeDom(html, url) {
  const dom = new JSDOM(html, {
    url: url || "http://localhost/index.html",
    runScripts: "outside-only",
    pretendToBeVisual: true,
    beforeParse(window) {
      window.scrollTo = () => {};
      window.matchMedia = window.matchMedia || (() => ({ matches: false, addListener() {}, removeListener() {} }));
    }
  });
  const { window } = dom;
  // 执行数据脚本
  window.eval(novelsJs);
  window.eval(booksJs);
  // 预注入测试所需章节正文
  injectChapters(window);
  // 执行 main.js
  window.eval(mainJs);
  return dom;
}

(async () => {
  // ---------- 首页 ----------
  const homeHtml = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
  const cleanHome = homeHtml.replace(/<script src="[^"]*"><\/script>/g, "");
  const home = makeDom(cleanHome);
  await new Promise(r => setTimeout(r, 300)); // 等 DOMContentLoaded 执行
  const cardCount = home.window.document.querySelectorAll(".novel-card").length;
  const expectBooks = home.window.NOVELS.length;
  check("首页渲染小说卡片", cardCount === expectBooks, `共 ${cardCount} 本（期望 ${expectBooks}）`);

  const chips = home.window.document.querySelectorAll("#homeChips .chip").length;
  const expectCats = Object.keys(home.window.CATEGORIES).length;
  check("首页分类 chips", chips === expectCats, `共 ${chips} 个分类（期望 ${expectCats}）`);

  // 分类筛选：点击科幻（当前 1 本书属科幻，期望 1 本）
  const khChip = home.window.document.querySelector(".chip[data-cat='kh']");
  if (khChip) {
    khChip.dispatchEvent(new home.window.Event("click", { bubbles: true }));
    await new Promise(r => setTimeout(r, 50));
    const afterClick = home.window.document.querySelectorAll(".novel-card").length;
    check("分类筛选「科幻」", afterClick === 1, `过滤后 ${afterClick} 本`);
  }

  // 搜索（先重置分类为全部）
  const allChip = home.window.document.querySelector(".chip[data-cat='all']");
  if (allChip) {
    allChip.dispatchEvent(new home.window.Event("click", { bubbles: true }));
    await new Promise(r => setTimeout(r, 50));
  }
  const input = home.window.document.querySelector("#homeSearchInput");
  if (input) {
    input.value = "烬世";
    input.dispatchEvent(new home.window.Event("input", { bubbles: true }));
    await new Promise(r => setTimeout(r, 50));
    const searchCount = home.window.document.querySelectorAll(".novel-card").length;
    check("搜索「烬世」", searchCount === 1, `搜到 ${searchCount} 本`);
  }
  home.window.close();

  // ---------- 书籍详情页 ----------
  const detailHtml = fs.readFileSync(path.join(ROOT, "novel.html"), "utf8").replace(/<script src="[^"]*"><\/script>/g, "");
  const detail = makeDom(detailHtml, `http://localhost/novel.html?slug=${SLUG}`);
  await new Promise(r => setTimeout(r, 300));
  const dTitle = detail.window.document.querySelector(".detail-info h1")?.textContent || "";
  check("详情页渲染书名", dTitle.includes(BOOK_NAME), dTitle);
  const dActions = detail.window.document.querySelectorAll(".detail-actions .btn").length;
  check("详情页操作按钮", dActions >= 2, `${dActions} 个`);
  const dChapters = detail.window.document.querySelectorAll(".detail-meta .dv")[2]?.textContent || "";
  check("详情页章节数显示", dChapters.includes(String(TOTAL_CHAPTERS)), `${dChapters}（期望 ${TOTAL_CHAPTERS}）`);
  const dVolCards = detail.window.document.querySelectorAll(".detail-vol-card").length;
  check("详情页分卷卡片可点击", dVolCards === VOLUME_COUNT, `${dVolCards} 个分卷卡片`);
  const firstVolHref = detail.window.document.querySelector(".detail-vol-card")?.getAttribute("href") || "";
  check("分卷卡片链接指向卷目录", firstVolHref.includes("chapters.html?slug=jinshi&vol=0"), firstVolHref);
  // 无进度时应显示"开始阅读"
  const startBtnText = detail.window.document.querySelector(".detail-cover-wrap .btn-primary")?.textContent || "";
  check("详情页开始阅读按钮", startBtnText.includes("开始阅读"), startBtnText);
  detail.window.close();

  // ---------- 详情页：有进度时显示"继续阅读" ----------
  const detailDom2 = new JSDOM(detailHtml, {
    url: `http://localhost/novel.html?slug=${SLUG}`,
    runScripts: "outside-only",
    pretendToBeVisual: true,
    beforeParse(window) {
      window.scrollTo = () => {};
      window.localStorage.setItem("shijuan_shelf_v1", JSON.stringify([{
        slug: SLUG, name: BOOK_NAME, coverClass: "c3",
        chapterIndex: 100, chapterTitle: "某章", total: TOTAL_CHAPTERS, updatedAt: Date.now()
      }]));
    }
  });
  detailDom2.window.eval(novelsJs);
  detailDom2.window.eval(booksJs);
  detailDom2.window.eval(mainJs);
  await new Promise(r => setTimeout(r, 300));
  const resumeText = detailDom2.window.document.querySelector(".detail-cover-wrap .btn-primary")?.textContent || "";
  check("详情页继续阅读按钮", resumeText.includes("继续阅读"), resumeText);
  detailDom2.window.close();

  // ---------- 章节目录页：全部 ----------
  const chHtml = fs.readFileSync(path.join(ROOT, "chapters.html"), "utf8").replace(/<script src="[^"]*"><\/script>/g, "");
  const chapters = makeDom(chHtml, `http://localhost/chapters.html?slug=${SLUG}`);
  await new Promise(r => setTimeout(r, 300));
  const chItems = chapters.window.document.querySelectorAll(".chapter-item").length;
  check("章节目录渲染", chItems === TOTAL_CHAPTERS, `共 ${chItems} 章`);
  const volHeads = chapters.window.document.querySelectorAll(".chapter-vol-head").length;
  check("目录按卷分组", volHeads === VOLUME_COUNT, `${volHeads} 个卷分组`);
  const countText = chapters.window.document.querySelector("#chapterCount")?.textContent || "";
  check("目录总数显示", countText.includes(String(TOTAL_CHAPTERS)), countText);
  const volChips = chapters.window.document.querySelectorAll("#volChips .chip").length;
  check("目录卷切换chips", volChips === VOLUME_COUNT + 1, `${volChips} 个 chip（含全部目录）`);
  chapters.window.close();

  // ---------- 章节目录页：按卷过滤（vol=2 第三卷，41章） ----------
  const chaptersV3 = makeDom(chHtml, `http://localhost/chapters.html?slug=${SLUG}&vol=2`);
  await new Promise(r => setTimeout(r, 300));
  const v3Items = chaptersV3.window.document.querySelectorAll(".chapter-item").length;
  check("按卷目录·第三卷章节数", v3Items === 41, `${v3Items} 章`);
  const v3Heads = chaptersV3.window.document.querySelectorAll(".chapter-vol-head").length;
  check("按卷目录·仅一卷分组", v3Heads === 1, `${v3Heads} 个卷分组`);
  const v3CountText = chaptersV3.window.document.querySelector("#chapterCount")?.textContent || "";
  check("按卷目录·卷名显示", v3CountText.includes("第三卷"), v3CountText);
  // 第三卷所有章节链接应指向正确的全局索引（80+70=150 起）
  const firstV3Href = chaptersV3.window.document.querySelector(".chapter-item")?.getAttribute("href") || "";
  check("按卷目录·全局索引正确", firstV3Href.includes("ch=150"), firstV3Href);
  chaptersV3.window.close();

  // ---------- 阅读页（第一卷开头） ----------
  const readerHtml = fs.readFileSync(path.join(ROOT, "reader.html"), "utf8").replace(/<script src="[^"]*"><\/script>/g, "");
  const reader = makeDom(readerHtml, `http://localhost/reader.html?slug=${SLUG}&ch=0`);
  await new Promise(r => setTimeout(r, 300));
  const rTitle = reader.window.document.querySelector(".reader-title")?.textContent || "";
  check("阅读页章节标题", rTitle.includes("第001章"), rTitle);
  const rParas = reader.window.document.querySelectorAll(".reader-content p").length;
  check("阅读页正文段落", rParas >= 4, `${rParas} 段`);

  // 进度写入 localStorage
  const shelf = JSON.parse(reader.window.localStorage.getItem("shijuan_shelf_v1") || "[]");
  check("阅读进度写入", shelf.length === 1 && shelf[0].slug === SLUG, shelf[0]?.chapterTitle);

  // 进度条已移除（阅读页不再显示任何进度线条）
  const progFill = reader.window.document.querySelector("#readerProgressFill");
  check("阅读页无进度条", !progFill, progFill ? "仍存在" : "已移除");

  // 目录抽屉按钮存在
  const catBtn = reader.window.document.querySelector("#readerCatalogBtn");
  check("目录抽屉按钮存在", !!catBtn);

  // 打开目录抽屉
  if (catBtn) {
    catBtn.dispatchEvent(new reader.window.Event("click", { bubbles: true }));
    await new Promise(r => setTimeout(r, 50));
    const catOpen = reader.window.document.querySelector("#readerCatalog")?.classList.contains("open");
    check("目录抽屉可打开", catOpen === true);
    const rcItems = reader.window.document.querySelectorAll(".rc-item").length;
    check("目录抽屉章节列表", rcItems === TOTAL_CHAPTERS, `${rcItems} 章`);
    const maskShow = reader.window.document.querySelector("#readerMask")?.classList.contains("show");
    check("目录抽屉遮罩显示", maskShow === true);
    // 关闭
    const catClose = reader.window.document.querySelector("#readerCatalogClose");
    if (catClose) catClose.dispatchEvent(new reader.window.Event("click", { bubbles: true }));
    await new Promise(r => setTimeout(r, 50));
    const catClosed = !reader.window.document.querySelector("#readerCatalog")?.classList.contains("open");
    check("目录抽屉可关闭", catClosed === true);
  }

  // 下一章
  const nextBtn = reader.window.document.querySelector("#nextCh");
  if (nextBtn) {
    nextBtn.dispatchEvent(new reader.window.Event("click", { bubbles: true }));
    await new Promise(r => setTimeout(r, 50));
    const nextTitle = reader.window.document.querySelector(".reader-title")?.textContent || "";
    check("下一章切换", nextTitle.includes("第002章"), nextTitle);
  }

  // 章节下拉框按卷分组
  const optgroups = reader.window.document.querySelectorAll("#chapterSelect optgroup").length;
  check("阅读页下拉按卷分组", optgroups === VOLUME_COUNT, `${optgroups} 个 optgroup`);

  // 点屏翻页：点击右侧 1/3 → 下一章
  const pageEl = reader.window.document.querySelector("#readerPage");
  const beforeTitle = reader.window.document.querySelector(".reader-title")?.textContent || "";
  pageEl.dispatchEvent(new reader.window.MouseEvent("click", { bubbles: true, clientX: 900 }));
  await new Promise(r => setTimeout(r, 80));
  const afterTitle = reader.window.document.querySelector(".reader-title")?.textContent || "";
  check("点屏右侧翻下一章", afterTitle !== beforeTitle && afterTitle.length > 0, `${beforeTitle} → ${afterTitle}`);

  // 设置面板：自动下一章开关默认高亮
  const autoOn = reader.window.document.querySelector("#autoNextSwitch");
  check("自动下一章开关默认开启", !!autoOn && autoOn.classList.contains("on") && autoOn.getAttribute("aria-checked") === "true");

  // 全屏按钮存在
  check("全屏按钮存在", !!reader.window.document.querySelector("#readerFullBtn"));
  reader.window.close();

  // ---------- 阅读页：跨卷边界（第80章→第81章，即卷一末→卷二首） ----------
  const readerBoundary = makeDom(readerHtml, `http://localhost/reader.html?slug=${SLUG}&ch=79`);
  await new Promise(r => setTimeout(r, 300));
  const bTitle = readerBoundary.window.document.querySelector(".reader-title")?.textContent || "";
  check("跨卷边界·卷一末章", bTitle.includes("第080章"), bTitle);
  const bNext = readerBoundary.window.document.querySelector("#nextCh");
  if (bNext) {
    bNext.dispatchEvent(new readerBoundary.window.Event("click", { bubbles: true }));
    await new Promise(r => setTimeout(r, 50));
    const bNextTitle = readerBoundary.window.document.querySelector(".reader-title")?.textContent || "";
    check("跨卷边界·跳入卷二", bNextTitle.includes("第001章") && !bNextTitle.includes("第081章"), bNextTitle + "（期望第二卷第001章）");
  }
  readerBoundary.window.close();

  // ---------- 阅读页：第五卷大结局（第461章） ----------
  const readerEnd = makeDom(readerHtml, `http://localhost/reader.html?slug=${SLUG}&ch=${TOTAL_CHAPTERS - 1}`);
  await new Promise(r => setTimeout(r, 300));
  const endTitle = readerEnd.window.document.querySelector(".reader-title")?.textContent || "";
  check("阅读页大结局", endTitle.includes("第200章"), endTitle);
  const endNext = readerEnd.window.document.querySelector("#nextCh");
  if (endNext) check("大结局无下一章", endNext.hasAttribute("disabled"), "");
  const endProg = readerEnd.window.document.querySelector("#readerProgressFill");
  check("大结局无进度条", !endProg);
  readerEnd.window.close();

  // 书架页需要预置进度数据
  const shelfHtml = fs.readFileSync(path.join(ROOT, "library.html"), "utf8").replace(/<script src="[^"]*"><\/script>/g, "");
  const shelfDom = new JSDOM(shelfHtml, {
    url: "http://localhost/library.html",
    runScripts: "outside-only",
    pretendToBeVisual: true,
    beforeParse(window) {
      window.scrollTo = () => {};
      // 直接使用 jsdom 自带 localStorage，预置进度数据
      window.localStorage.setItem("shijuan_shelf_v1", JSON.stringify([{
        slug: SLUG, name: BOOK_NAME, coverClass: "c3",
        chapterIndex: 1, chapterTitle: "第002章 零级废物", total: TOTAL_CHAPTERS, updatedAt: Date.now()
      }]));
    }
  });
  shelfDom.window.eval(novelsJs);
  shelfDom.window.eval(booksJs);
  shelfDom.window.eval(mainJs);
  await new Promise(r => setTimeout(r, 300));
  const shelfCards = shelfDom.window.document.querySelectorAll(".shelf-card").length;
  check("书架渲染最近阅读", shelfCards === 1, `${shelfCards} 本`);
  const shelfProgress = shelfDom.window.document.querySelector(".shelf-progress")?.textContent || "";
  check("书架进度显示", shelfProgress.includes("第002章"), shelfProgress);
  shelfDom.window.close();

  // ---------- 汇总 ----------
  const failed = results.filter(r => !r.ok);
  console.log("\n========== 汇总 ==========");
  console.log(`通过 ${results.length - failed.length}/${results.length}`);
  if (failed.length) {
    console.log("失败项：");
    failed.forEach(f => console.log(" - " + f.name));
    process.exit(1);
  } else {
    console.log("🎉 全部逻辑通过！");
    process.exit(0);
  }
})().catch(err => {
  console.error("测试异常：", err);
  process.exit(1);
});