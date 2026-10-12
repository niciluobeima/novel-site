/* 拾卷 · jsdom 逻辑验证
   在 Node 中用 jsdom 模拟浏览器 DOM，验证 main.js 的渲染逻辑。
   不依赖真实浏览器网络，直接加载数据文件 + 页面模板。
   当前数据源：《烬世：灰域觉醒》（slug: jinshi，五卷合并，461 章）。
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
  const dVolumes = detail.window.document.querySelectorAll(".detail-vol-grid .detail-meta").length;
  check("详情页分卷信息", dVolumes === VOLUME_COUNT, `${dVolumes} 卷`);
  detail.window.close();

  // ---------- 章节目录页 ----------
  const chHtml = fs.readFileSync(path.join(ROOT, "chapters.html"), "utf8").replace(/<script src="[^"]*"><\/script>/g, "");
  const chapters = makeDom(chHtml, `http://localhost/chapters.html?slug=${SLUG}`);
  await new Promise(r => setTimeout(r, 300));
  const chItems = chapters.window.document.querySelectorAll(".chapter-item").length;
  check("章节目录渲染", chItems === TOTAL_CHAPTERS, `共 ${chItems} 章`);
  const volHeads = chapters.window.document.querySelectorAll(".chapter-vol-head").length;
  check("目录按卷分组", volHeads === VOLUME_COUNT, `${volHeads} 个卷分组`);
  const countText = chapters.window.document.querySelector("#chapterCount")?.textContent || "";
  check("目录总数显示", countText.includes(String(TOTAL_CHAPTERS)), countText);
  chapters.window.close();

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