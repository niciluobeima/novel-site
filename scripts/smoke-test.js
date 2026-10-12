/* 拾卷站点端到端冒烟测试
   使用 playwright-core 驱动本机 Edge，验证：
   1. 首页渲染小说卡片
   2. 搜索过滤
   3. 分类筛选
   4. 书籍详情页
   5. 章节目录页
   6. 阅读页 + 进度记录 + 上下章
   7. 书架页
*/
const { chromium } = require("playwright-core");
const path = require("path");

const BASE = "http://127.0.0.1:8765";
const SLUG = "jinshi";
const TOTAL_CHAPTERS = 461;
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const results = [];
let browser, page;

function check(name, ok, extra) {
  results.push({ name, ok, extra: extra || "" });
  console.log((ok ? "✅" : "❌") + " " + name + (extra ? " — " + extra : ""));
}

(async () => {
  browser = await chromium.launch({
    executablePath: EDGE,
    headless: true,
    args: ["--no-sandbox", "--no-proxy-server", "--proxy-bypass-list=*"]
  });
  page = await browser.newPage({ viewport: { width: 390, height: 844 } }); // 手机尺寸

  // 1. 首页
  await page.goto(BASE + "/index.html", { waitUntil: "networkidle" });
  const cardCount = await page.locator(".novel-card").count();
  check("首页渲染小说卡片", cardCount === 1, `共 ${cardCount} 本`);

  const heroTitle = await page.locator(".hero-center h1").textContent();
  check("首页品牌标题", heroTitle.includes("拾卷"), heroTitle);

  // 2. 分类筛选
  await page.click(".chip[data-cat='kh']");
  await page.waitForTimeout(300);
  const khCount = await page.locator(".novel-card").count();
  check("分类筛选「科幻」", khCount === 1, `过滤后 ${khCount} 本`);
  await page.click(".chip[data-cat='all']");
  await page.waitForTimeout(300);

  // 3. 搜索
  const searchInput = page.locator("#homeSearchInput");
  await searchInput.fill("烬世");
  await page.waitForTimeout(400);
  const searchCount = await page.locator(".novel-card").count();
  const searchName = await page.locator(".novel-card .nc-name").first().textContent();
  check("搜索「烬世」", searchCount === 1 && searchName.includes("烬世"), searchName);

  // 4. 书籍详情
  await page.goto(BASE + "/novel.html?slug=" + SLUG, { waitUntil: "networkidle" });
  const detailTitle = await page.locator(".detail-info h1").textContent();
  check("详情页书名", detailTitle.includes("烬世：灰域觉醒"), detailTitle);
  const startBtn = await page.locator("a.btn-primary:has-text('开始阅读')").first().count();
  check("详情页开始阅读按钮", startBtn > 0);
  const volCards = await page.locator(".detail-vol-card").count();
  check("详情页分卷卡片", volCards === 5, `${volCards} 个分卷卡片`);

  // 5. 章节目录（全部 + 按卷）
  await page.goto(BASE + "/chapters.html?slug=" + SLUG, { waitUntil: "networkidle" });
  const chapterItems = await page.locator(".chapter-item").count();
  check("章节目录渲染", chapterItems === TOTAL_CHAPTERS, `共 ${chapterItems} 章`);
  const volHeads = await page.locator(".chapter-vol-head").count();
  check("目录按卷分组", volHeads === 5, `${volHeads} 个卷分组`);

  // 按卷目录：点击第三卷 chip
  await page.goto(BASE + "/chapters.html?slug=" + SLUG + "&vol=2", { waitUntil: "networkidle" });
  const v3Items = await page.locator(".chapter-item").count();
  check("按卷目录·第三卷", v3Items === 41, `${v3Items} 章`);
  const v3FirstHref = await page.locator(".chapter-item").first().getAttribute("href");
  check("按卷目录·全局索引", (v3FirstHref || "").includes("ch=150"), v3FirstHref);

  // 6. 阅读页
  await page.goto(BASE + "/reader.html?slug=" + SLUG + "&ch=0", { waitUntil: "networkidle" });
  const readerTitle = await page.locator(".reader-title").textContent();
  check("阅读页章节标题", readerTitle.includes("第001章"), readerTitle);
  const contentParas = await page.locator(".reader-content p").count();
  check("阅读页正文段落", contentParas >= 3, `共 ${contentParas} 段`);

  // 进度记忆
  const shelfData = await page.evaluate(() => localStorage.getItem("shijuan_shelf_v1"));
  check("阅读进度写入 localStorage", shelfData && shelfData.includes(SLUG));

  // 顶部进度条
  const progWidth = await page.locator("#readerProgressFill").evaluate(el => el.style.width);
  check("阅读进度条", progWidth !== "");

  // 目录抽屉打开/关闭
  await page.click("#readerCatalogBtn");
  await page.waitForTimeout(300);
  const catOpen = await page.locator("#readerCatalog").evaluate(el => el.classList.contains("open"));
  check("目录抽屉打开", catOpen);
  const rcItems = await page.locator(".rc-item").count();
  check("目录抽屉章节列表", rcItems === TOTAL_CHAPTERS, `${rcItems} 章`);
  await page.click("#readerCatalogClose");
  await page.waitForTimeout(300);

  // 下一章
  const nextBtn = page.locator("#nextCh");
  await nextBtn.click();
  await page.waitForTimeout(400);
  const nextTitle = await page.locator(".reader-title").textContent();
  check("下一章切换", nextTitle.includes("第002章"), nextTitle);

  // 阅读设置面板
  await page.click("#readerSettingsBtn");
  await page.waitForTimeout(300);
  const panelOpen = await page.locator("#readerSettings").evaluate(el => el.classList.contains("open"));
  check("阅读设置面板打开", panelOpen);
  await page.click(".theme-dot[data-theme='dark']");
  await page.waitForTimeout(300);
  const darkApplied = await page.evaluate(() => document.body.classList.contains("reader-theme-dark"));
  check("夜间主题切换", darkApplied);
  await page.click("#readerSettingsClose");
  await page.waitForTimeout(300);

  // 7. 书架
  await page.goto(BASE + "/library.html", { waitUntil: "networkidle" });
  const shelfCards = await page.locator(".shelf-card").count();
  check("书架渲染最近阅读", shelfCards >= 1, `${shelfCards} 本`);

  // 全绿汇总
  const failed = results.filter(r => !r.ok);
  console.log("\n========== 汇总 ==========");
  console.log(`通过 ${results.length - failed.length}/${results.length}`);
  if (failed.length) {
    console.log("失败项：");
    failed.forEach(f => console.log(" - " + f.name + (f.extra ? " (" + f.extra + ")" : "")));
    process.exit(1);
  } else {
    console.log("🎉 全部通过！");
    process.exit(0);
  }
})().catch(err => {
  console.error("测试异常：", err);
  process.exit(1);
});