/* =====================================================
   拾卷 · 全站公共脚本
   包含：导航、书架/阅读进度（localStorage）、
   Toast、滚动渐显、页脚注入、小说卡片渲染
   ===================================================== */
(function() {
  "use strict";

  /* ---------- 工具 ---------- */
  function $ (sel, ctx) { return (ctx || document).querySelector(sel); }
  function $$ (sel, ctx) { return Array.from((ctx || document).querySelectorAll(sel)); }

  /* 取"有章节的卷"：过滤掉 0 章的空占位卷，避免出现点进去空白的死链分卷卡片。
     空卷不贡献章节数，因此过滤后各卷的全局章节起始下标保持不变。
     全为空时回退为原始卷（兼容无卷结构的书）。 */
  function realVolumes(book) {
    if (!book) return [];
    const vols = (book.volumes && book.volumes.length)
      ? book.volumes
      : (book.chapters ? [{ name: book.title || "", chapters: book.chapters }] : []);
    const kept = vols.filter(v => (v.chapters || []).length > 0);
    return kept.length ? kept : vols;
  }

  /* ---------- 书架/阅读进度（localStorage 持久化） ---------- */
  const SHELF_KEY = "shijuan_shelf_v1";
  const Shelf = {
    get() {
      try {
        return JSON.parse(localStorage.getItem(SHELF_KEY)) || [];
      } catch(e) { return []; }
    },
    save(items) {
      localStorage.setItem(SHELF_KEY, JSON.stringify(items));
      window.dispatchEvent(new CustomEvent("shelf:changed", { detail: items }));
    },
    // 记录阅读进度
    record(slug, chapterIndex) {
      const items = this.get();
      const book = window.BOOKS && window.BOOKS[slug];
      const novel = window.findNovel && window.findNovel(slug);
      const flat = window.getFlatChapters ? window.getFlatChapters(slug) : [];
      const total = flat.length;
      const existing = items.find(i => i.slug === slug);
      const entry = {
        slug: slug,
        name: novel ? novel.name : slug,
        coverClass: novel ? novel.coverClass : "c1",
        chapterIndex: chapterIndex,
        chapterTitle: flat[chapterIndex] ? flat[chapterIndex].title : "",
        total: total,
        updatedAt: Date.now()
      };
      if (existing) {
        existing.chapterIndex = chapterIndex;
        existing.chapterTitle = entry.chapterTitle;
        existing.total = total;
        existing.updatedAt = Date.now();
      } else {
        items.push(entry);
      }
      // 最近阅读在前
      items.sort((a, b) => b.updatedAt - a.updatedAt);
      this.save(items);
    },
    // 获取某本书进度
    getProgress(slug) {
      return this.get().find(i => i.slug === slug) || null;
    },
    // 渲染书架（若存在）
    renderShelf() {
      const grid = $("#shelfGrid");
      if (!grid) return;
      const items = this.get();
      if (!items.length) {
        grid.innerHTML = `
          <div class="empty" style="grid-column:1/-1">
            <div class="e-icon">📖</div>
            <p>书架还是空的，去书城挑一本吧。</p>
            <a href="index.html" class="btn btn-primary">去书城逛逛</a>
          </div>`;
        return;
      }
      grid.innerHTML = items.map(it => {
        const pct = it.total ? Math.min(100, Math.round(((it.chapterIndex + 1) / it.total) * 100)) : 0;
        return `
          <a href="reader.html?slug=${it.slug}&ch=${it.chapterIndex}" class="shelf-card reveal">
            <div class="shelf-cover ${it.coverClass}">
              <div class="cover-art"></div>
              <div class="cover-title">${it.name}</div>
            </div>
            <div class="shelf-body">
              <div class="shelf-name">${it.name}</div>
              <div class="shelf-progress">读到：${it.chapterTitle || "第" + (it.chapterIndex + 1) + "章"} · ${pct}%</div>
              <div class="progress-bar"><div class="fill" style="width:${pct}%"></div></div>
              <div class="shelf-resume">继续阅读 <span class="arrow">→</span></div>
            </div>
          </a>`;
      }).join("");
      initReveal();
    }
  };
  window.GHShelf = Shelf;

  /* ---------- 初始化：导航状态 ---------- */
  function initNav() {
    const nav = $("#nav");
    if (!nav) return;
    const onScroll = () => nav.classList.toggle("scrolled", window.scrollY > 20);
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();

    // 移动端汉堡菜单
    const burger = $(".nav-burger");
    const links = $(".nav-links");
    if (burger && links) {
      burger.addEventListener("click", () => {
        burger.classList.toggle("open");
        links.classList.toggle("open");
      });
      $$("a", links).forEach(a => a.addEventListener("click", () => {
        burger.classList.remove("open");
        links.classList.remove("open");
      }));
    }

    // 高亮当前页导航
    const current = location.pathname.split("/").pop() || "index.html";
    const map = {
      "index.html": "home",
      "library.html": "library"
    };
    const activeKey = map[current];
    $$(".nav-links a").forEach(a => {
      if (a.dataset.page === activeKey) a.classList.add("active");
    });
  }

  /* ---------- Toast ---------- */
  function showToast(msg, duration) {
    let toast = $("#toast");
    if (!toast) {
      toast = document.createElement("div");
      toast.className = "toast";
      toast.id = "toast";
      toast.innerHTML = '<span class="tick">✓</span><span class="toast-msg"></span>';
      document.body.appendChild(toast);
    }
    $(".toast-msg", toast).textContent = msg;
    toast.classList.add("show");
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => toast.classList.remove("show"), duration || 3000);
  }
  window.GHToast = showToast;

  /* ---------- 滚动渐显 ---------- */
  function initReveal() {
    const els = $$(".reveal");
    if (!els.length) return;
    if (!("IntersectionObserver" in window)) {
      els.forEach(el => el.classList.add("in"));
      return;
    }
    const ob = new IntersectionObserver(entries => {
      entries.forEach(e => {
        if (e.isIntersecting) {
          e.target.classList.add("in");
          ob.unobserve(e.target);
        }
      });
    }, { threshold: 0.12 });
    els.forEach(el => ob.observe(el));
  }

  /* ---------- 页脚注入（统一多页页脚） ---------- */
  function injectFooter() {
    // 阅读页不注入页脚：
    // 「读到底自动下一章」依赖用户滑到页面最底部，页脚会挤占下滑距离并打断沉浸阅读，
    // 因此阅读页底部改用纯空白缓冲 .reader-bottom-buffer（见 reader.html / style.css）。
    if ($("#readerPage")) return;
    if (document.getElementById("siteFooter")) return;
    const footer = document.createElement("footer");
    footer.id = "siteFooter";
    footer.innerHTML = `
      <div class="footer-grid">
        <div class="footer-brand">
          <div class="footer-logo"><span class="dot"></span>拾卷</div>
          <div class="footer-slogan">拾卷 · 阅世界</div>
          <p>一个安静的小说与漫剧观看站。让每一次翻开，都成为一段旅程的开始。</p>
        </div>
        <div class="footer-col">
          <h4>书城</h4>
          <ul>
            <li><a href="index.html">首页书城</a></li>
            <li><a href="library.html">我的书架</a></li>
          </ul>
        </div>
        <div class="footer-col">
          <h4>分类</h4>
          <ul id="footerCats"></ul>
        </div>
        <div class="footer-col">
          <h4>漫剧</h4>
          <ul>
            <li><a href="index.html">漫剧频道</a></li>
            <li><a href="index.html#manju">即将上线</a></li>
          </ul>
        </div>
      </div>
      <div class="footer-bottom">
        <div class="footer-inner">
          <div class="footer-copy">© 2026 拾卷 · <span class="mono">SHIJUAN · READ THE WORLD</span></div>
          <div class="footer-links" style="display:flex;gap:16px">
            <a href="index.html" style="font-size:12px;color:var(--muted);text-decoration:none">书城</a>
            <a href="library.html" style="font-size:12px;color:var(--muted);text-decoration:none">书架</a>
          </div>
        </div>
      </div>
    `;
    // 注入分类链接
    const catsBox = $("#footerCats", footer);
    if (catsBox && window.CATEGORIES) {
      const keys = Object.keys(window.CATEGORIES).filter(k => k !== "全部");
      catsBox.innerHTML = keys.map(k => `<li><a href="index.html?cat=${window.CATEGORIES[k]}">${k}</a></li>`).join("");
    }
    document.body.appendChild(footer);
  }

  /* ---------- 小说卡片渲染 ---------- */
  function renderNovelCards(novels, container, opts) {
    opts = opts || {};
    const grid = typeof container === "string" ? $(container) : container;
    if (!grid) return;
    if (!novels.length) {
      grid.innerHTML = `<div class="empty" style="grid-column:1/-1"><div class="e-icon">🔍</div><p>没有找到匹配的小说，换个关键词试试。</p></div>`;
      return;
    }
    grid.innerHTML = novels.map(n => `
      <a href="novel.html?slug=${n.slug}" class="novel-card reveal">
        <div class="nc-cover ${n.coverClass}">
          <div class="cover-art"></div>
          <div class="cover-title">${n.name}</div>
        </div>
        <div class="nc-body">
          <div class="nc-tag-row">${n.tags.map(t => `<span class="tag ${n.tagClass || 'green'}">${t}</span>`).join("")}</div>
          <div class="nc-name">${n.name}</div>
          <div class="nc-author">${n.author}</div>
          <div class="nc-desc">${n.tagline || n.desc}</div>
          <div class="nc-foot">
            <span class="nc-status ${n.status === '完结' ? 'finished' : 'ongoing'}">${n.status}</span>
            <span class="nc-link">查看详情 <span class="arrow">→</span></span>
          </div>
        </div>
      </a>
    `).join("");
    // 重新触发渐显
    initReveal();
  }
  window.GHRenderNovels = renderNovelCards;

  /* ---------- 首页：书城（分类+搜索+排序） ---------- */
  function initHome() {
    const grid = $("#homeNovelGrid");
    if (!grid) return;

    const state = {
      cat: "all",
      q: "",
      sort: "default"
    };

    // 从 URL 读取参数
    const params = new URLSearchParams(location.search);
    if (params.get("cat")) state.cat = params.get("cat");
    if (params.get("q")) {
      state.q = params.get("q");
      const searchInput = $("#homeSearchInput");
      if (searchInput) searchInput.value = state.q;
    }

    function filtered() {
      let list = window.NOVELS.slice();
      if (state.cat !== "all") {
        const catKey = Object.keys(window.CATEGORIES).find(k => window.CATEGORIES[k] === state.cat);
        list = list.filter(n => n.category === catKey);
      }
      if (state.q) {
        const q = state.q.trim().toLowerCase();
        list = list.filter(n =>
          (n.name || "").toLowerCase().includes(q) ||
          (n.author || "").toLowerCase().includes(q) ||
          (n.tagline || "").toLowerCase().includes(q) ||
          (n.desc || "").toLowerCase().includes(q) ||
          (n.tags || []).join(" ").toLowerCase().includes(q)
        );
      }
      if (state.sort === "words-desc") list.sort((a, b) => (b.words || 0) - (a.words || 0));
      if (state.sort === "words-asc") list.sort((a, b) => (a.words || 0) - (b.words || 0));
      return list;
    }

    function render() {
      const list = filtered();
      renderNovelCards(list, grid);
      const count = $("#homeCount");
      if (count) count.textContent = `共 ${list.length} 本`;
      // 更新分类 chips 高亮
      $$("#homeChips .chip").forEach(c => c.classList.toggle("active", c.dataset.cat === state.cat));
    }

    // 分类 chips
    const chips = $("#homeChips");
    if (chips && window.CATEGORIES) {
      chips.innerHTML = Object.keys(window.CATEGORIES).map(k => {
        const val = window.CATEGORIES[k];
        return `<button class="chip ${state.cat === val ? 'active' : ''}" data-cat="${val}">${k}</button>`;
      }).join("");
      chips.addEventListener("click", e => {
        const chip = e.target.closest(".chip");
        if (!chip) return;
        state.cat = chip.dataset.cat;
        render();
      });
    }

    // 排序
    const sortSel = $("#homeSort");
    if (sortSel) {
      sortSel.addEventListener("change", () => {
        state.sort = sortSel.value;
        render();
      });
    }

    // 搜索框实时过滤
    const searchInput = $("#homeSearchInput");
    if (searchInput) {
      searchInput.addEventListener("input", () => {
        state.q = searchInput.value;
        render();
      });
    }

    render();
  }

  /* ---------- 书籍详情页 ---------- */
  function initNovelDetail() {
    const wrap = $("#novelDetail");
    if (!wrap) return;
    const params = new URLSearchParams(location.search);
    const slug = params.get("slug");
    const novel = slug ? window.findNovel(slug) : null;
    if (!novel) {
      wrap.innerHTML = `<div class="empty"><div class="e-icon">📕</div><p>未找到该小说。</p><a href="index.html" class="btn btn-primary">返回书城</a></div>`;
      return;
    }
    const book = window.BOOKS && window.BOOKS[slug];
    const flat = window.getFlatChapters ? window.getFlatChapters(slug) : [];
    const chapterCount = flat.length || (novel.chapters || 0);
    const latest = novel.latest || (flat.length ? flat[flat.length - 1].title : "");

    document.title = novel.name + " · 拾卷";
    document.querySelector('meta[name="description"]') &&
      (document.querySelector('meta[name="description"]').content = novel.tagline);

    // 卷信息（可点击进入对应卷目录）
    const volumes = realVolumes(book);
    const progress = window.GHShelf.getProgress(slug);
    const continueIndex = progress ? progress.chapterIndex : -1;
    const volInfo = volumes.length ? volumes.map((v, i) => {
      const start = volumes.slice(0, i).reduce((s, x) => s + (x.chapters || []).length, 0);
      const isInThisVol = continueIndex >= start && continueIndex < start + (v.chapters || []).length;
      return `
        <a class="detail-vol-card ${isInThisVol ? 'current' : ''}" href="chapters.html?slug=${novel.slug}&vol=${i}">
          <span class="dv-name">${v.name}</span>
          <span class="dv-count">${(v.chapters || []).length} 章</span>
          ${isInThisVol ? '<span class="dv-current">在读</span>' : ''}
          <span class="dv-arrow">→</span>
        </a>`;
    }).join("") : "";

    // 继续阅读按钮（有进度时优先显示）
    const resumeBtn = continueIndex >= 0
      ? `<a href="reader.html?slug=${novel.slug}&ch=${continueIndex}" class="btn btn-primary btn-block">继续阅读 · ${progress.chapterTitle || "第" + (continueIndex + 1) + "章"}</a>
         <a href="reader.html?slug=${novel.slug}&ch=0" class="btn btn-ghost btn-block" style="margin-top:8px">从头开始</a>`
      : `<a href="reader.html?slug=${novel.slug}&ch=0" class="btn btn-primary btn-block">开始阅读</a>`;

    wrap.innerHTML = `
      <div class="breadcrumb"><a href="index.html">书城</a><span class="sep">/</span><span class="current">${novel.name}</span></div>
      <div class="detail-grid">
        <div class="detail-cover-wrap">
          <div class="detail-cover ${novel.coverClass}">
            <div class="cover-art"></div>
            <div class="cover-title">${novel.name}</div>
          </div>
          ${resumeBtn}
        </div>
        <div class="detail-info">
          <h1>${novel.name}</h1>
          <div class="detail-author">${novel.author}</div>
          <div class="detail-tags">${novel.tags.map(t => `<span class="tag green">${t}</span>`).join("")}</div>
          <p class="detail-desc">${novel.desc}</p>
          <div class="detail-meta-row">
            <div class="detail-meta"><span class="dk">状态</span><span class="dv">${novel.status}</span></div>
            <div class="detail-meta"><span class="dk">字数</span><span class="dv">${(novel.words / 10000).toFixed(0)} 万</span></div>
            <div class="detail-meta"><span class="dk">章节</span><span class="dv">${chapterCount} 章</span></div>
            <div class="detail-meta"><span class="dk">作者</span><span class="dv">${novel.author}</span></div>
          </div>
          ${volInfo ? `<div class="detail-volumes"><div class="dk" style="font-size:12px;color:var(--muted);margin-bottom:8px">本书分卷 · 点击进入卷目录</div><div class="detail-vol-grid">${volInfo}</div></div>` : ''}
          <div class="detail-actions">
            <a href="reader.html?slug=${novel.slug}&ch=0" class="btn btn-primary">开始阅读</a>
            <a href="chapters.html?slug=${novel.slug}" class="btn btn-ghost">查看目录</a>
          </div>
          <div class="detail-points">
            <div class="detail-point">
              <div class="dp-icon">📖</div>
              <div class="dp-text"><b>沉浸阅读</b><span>暖白纸张风排版，字号行距舒适，适合长时间阅读。</span></div>
            </div>
            <div class="detail-point">
              <div class="dp-icon">🔖</div>
              <div class="dp-text"><b>进度记忆</b><span>自动记录阅读进度，下次打开直接续读。</span></div>
            </div>
            <div class="detail-point">
              <div class="dp-icon">🎬</div>
              <div class="dp-text"><b>漫剧筹备</b><span>「漫剧」功能即将上线，敬请期待。</span></div>
            </div>
          </div>
        </div>
      </div>
    `;
    initReveal();
  }

  /* ---------- 章节目录页 ---------- */
  function initChapters() {
    const wrap = $("#chapterWrap");
    if (!wrap) return;
    const params = new URLSearchParams(location.search);
    const slug = params.get("slug");
    const novel = slug ? window.findNovel(slug) : null;
    const book = window.BOOKS && window.BOOKS[slug];
    if (!novel || !book) {
      wrap.innerHTML = `<div class="empty"><div class="e-icon">📕</div><p>未找到该小说或目录。</p><a href="index.html" class="btn btn-primary">返回书城</a></div>`;
      return;
    }

    document.title = novel.name + " · 章节目录 · 拾卷";

    const progress = window.GHShelf.getProgress(slug);
    // 目录数据：若有卷结构，则按卷分组
    const volumes = realVolumes(book);
    // 全局章节索引映射（用于跨卷跳转）
    const flat = window.getFlatChapters ? window.getFlatChapters(slug) : [];
    // 当前选中的卷（-1 = 全部）
    const volParam = parseInt(params.get("vol"), 10);
    let activeVol = (!isNaN(volParam) && volParam >= 0 && volParam < volumes.length) ? volParam : -1;
    let reversed = false;

    function renderList() {
      // 按卷分组渲染
      const sections = volumes.map((vol, vi) => {
        const chapters = vol.chapters || [];
        if (!chapters.length) return "";
        // 若指定了卷，只渲染该卷
        if (activeVol >= 0 && activeVol !== vi) return "";
        const items = (reversed ? chapters.slice().reverse() : chapters).map((c, ci) => {
          // 卷内展示序号（正向：ci；反向：从卷尾推算）
          const offset = reversed ? (chapters.length - 1 - ci) : ci;
          // 计算全局索引
          let globalIndex = -1;
          if (flat.length) {
            // 找到该卷起始全局索引
            let start = 0;
            for (let i = 0; i < vi; i++) start += (volumes[i].chapters || []).length;
            globalIndex = start + offset;
          }
          const isLast = progress && progress.chapterIndex === globalIndex;
          return `
            <a href="reader.html?slug=${slug}&ch=${globalIndex}" class="chapter-item">
              <span class="ch-index">第 ${offset + 1} 章</span>
              <span class="ch-name">${c.title}</span>
              ${isLast ? '<span class="tag green">读到</span>' : ''}
              <span class="ch-arrow">→</span>
            </a>`;
        }).join("");
        return `
          <div class="chapter-volume">
            <div class="chapter-vol-head">
              <span class="vol-badge">卷 ${vi + 1}</span>
              <span class="vol-name">${vol.name}</span>
              <span class="vol-count">${chapters.length} 章</span>
            </div>
            <div class="chapter-vol-list">${items}</div>
          </div>`;
      }).join("");

      // 卷切换 chips
      const chips = volumes.map((vol, vi) =>
        `<a class="chip ${activeVol === vi ? 'active' : ''}" href="chapters.html?slug=${slug}&vol=${vi}">${vol.name.replace(/^第/, '').replace(/卷[·\-]?/, '卷')}</a>`
      ).join("");
      const allChip = `<a class="chip ${activeVol === -1 ? 'active' : ''}" href="chapters.html?slug=${slug}">全部目录</a>`;

      const countBox = $("#chapterCount");
      if (countBox) {
        if (activeVol >= 0) {
          countBox.textContent = `共 ${volumes[activeVol].chapters.length} 章 · ${volumes[activeVol].name}`;
        } else {
          countBox.textContent = `共 ${flat.length || book.chapters.length} 章 · ${volumes.length} 卷`;
        }
      }
      const chipsBox = $("#volChips");
      if (chipsBox) chipsBox.innerHTML = allChip + chips;
      $("#chapterList").innerHTML = sections;
    }

    wrap.innerHTML = `
      <div class="breadcrumb"><a href="index.html">书城</a><span class="sep">/</span><a href="novel.html?slug=${slug}">${novel.name}</a><span class="sep">/</span><span class="current">目录</span></div>
      <div class="page-head" style="text-align:left;margin-bottom:20px">
        <h1 class="section-title">${novel.name} · 目录</h1>
        <div class="detail-author">${novel.author} · ${novel.status}</div>
      </div>
      <div class="vol-chips" id="volChips"></div>
      <div class="chapter-toolbar">
        <span class="chapter-count" id="chapterCount"></span>
        <button class="chapter-sort-btn" id="chapterSortBtn">倒序显示</button>
      </div>
      <div id="chapterList" class="chapter-list"></div>
    `;

    renderList();

    const sortBtn = $("#chapterSortBtn");
    if (sortBtn) {
      sortBtn.addEventListener("click", () => {
        reversed = !reversed;
        sortBtn.textContent = reversed ? "正序显示" : "倒序显示";
        renderList();
      });
    }
  }

  /* ---------- 阅读页 ---------- */
  /* ---------- 章节正文按需加载 ---------- */
  const CHAPTER_DIR = "chapters/";
  function loadChapterContent(slug, index) {
    const key = slug + "/" + index;
    if (window.__CH__ && window.__CH__[key]) return Promise.resolve(window.__CH__[key]);
    return new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = CHAPTER_DIR + slug + "/" + String(index).padStart(3, "0") + ".js";
      s.async = true;
      s.onload = () => {
        const c = window.__CH__ && window.__CH__[key];
        if (c) resolve(c);
        else reject(new Error("章节数据缺失：" + key));
      };
      s.onerror = () => reject(new Error("章节加载失败：" + key));
      document.head.appendChild(s);
    });
  }

  function initReader() {
    const wrap = $("#readerWrap");
    if (!wrap) return;
    const params = new URLSearchParams(location.search);
    const slug = params.get("slug");
    const chParam = parseInt(params.get("ch"), 10);
    const novel = slug ? window.findNovel(slug) : null;
    const book = window.BOOKS && window.BOOKS[slug];
    const flat = window.getFlatChapters ? window.getFlatChapters(slug) : [];
    if (!novel || !book || !flat.length) {
      wrap.innerHTML = `<div class="empty"><div class="e-icon">📕</div><p>未找到该章节。</p><a href="index.html" class="btn btn-primary">返回书城</a></div>`;
      return;
    }

    const volumes = realVolumes(book);
    let current = Math.max(0, Math.min(isNaN(chParam) ? 0 : chParam, flat.length - 1));

    // 渲染目录抽屉
    function renderCatalog() {
      const body = $("#readerCatalogBody");
      if (!body) return;
      body.innerHTML = volumes.map((vol, vi) => {
        const chapters = vol.chapters || [];
        if (!chapters.length) return "";
        const items = chapters.map((c, ci) => {
          let gIndex = 0;
          for (let i = 0; i < vi; i++) gIndex += (volumes[i].chapters || []).length;
          gIndex += ci;
          const isCurrent = gIndex === current;
          return `
            <a href="reader.html?slug=${slug}&ch=${gIndex}" class="rc-item ${isCurrent ? 'current' : ''}">
              <span class="rc-ch">第 ${ci + 1} 章</span>
              <span class="rc-name">${c.title}</span>
              ${isCurrent ? '<span class="rc-current-tag">在读</span>' : ''}
            </a>`;
        }).join("");
        return `
          <div class="rc-vol">
            <div class="rc-vol-head"><span class="vol-badge">卷 ${vi + 1}</span><span class="vol-name">${vol.name}</span><span class="vol-count">${chapters.length} 章</span></div>
            <div class="rc-vol-list">${items}</div>
          </div>`;
      }).join("");
    }

    function openCatalog() {
      renderCatalog();
      const cat = $("#readerCatalog");
      const mask = $("#readerMask");
      if (cat) cat.classList.add("open");
      if (mask) mask.classList.add("show");
      document.body.classList.add("reader-lock");
    }
    function closeCatalog() {
      const cat = $("#readerCatalog");
      const mask = $("#readerMask");
      if (cat) cat.classList.remove("open");
      if (mask) mask.classList.remove("show");
      document.body.classList.remove("reader-lock");
    }

    let loadToken = 0;

    function goTo(index) {
      const i = Math.max(0, Math.min(index, flat.length - 1));
      if (i === current) return;
      current = i;
      autoNextCancel();
      renderChapter();
      window.scrollTo({ top: 0, behavior: "smooth" });
    }

    async function renderChapter() {
      const ch = flat[current];
      const myIndex = current;
      document.title = novel.name + " · " + ch.title + " · 拾卷";
      // 记录阅读进度
      window.GHShelf.record(slug, current);

      // 更新顶部工具条
      const bookLink = $("#readerBookLink");
      if (bookLink) {
        bookLink.href = "novel.html?slug=" + slug;
        bookLink.textContent = "《" + novel.name + "》";
      }
      const backLink = $("#readerBackLink");
      if (backLink) backLink.href = "chapters.html?slug=" + slug;

      const prevDisabled = current <= 0 ? "disabled" : "";
      const nextDisabled = current >= flat.length - 1 ? "disabled" : "";

      // 章节下拉框：按卷分组
      const selectOptions = volumes.map((vol, vi) => {
        const opts = (vol.chapters || []).map((c, ci) => {
          let gIndex = 0;
          for (let i = 0; i < vi; i++) gIndex += (volumes[i].chapters || []).length;
          gIndex += ci;
          return `<option value="${gIndex}" ${gIndex === current ? 'selected' : ''}>${c.title}</option>`;
        }).join("");
        return `<optgroup label="${vol.name}">${opts}</optgroup>`;
      }).join("");

      wrap.innerHTML = `
        <div class="reader-head">
          <a class="book-link" href="novel.html?slug=${slug}">《${novel.name}》</a>
          <h1 class="reader-title">${ch.title}</h1>
          <div class="reader-index">${ch.volumeName ? ch.volumeName + " · " : ""}第 ${current + 1} 章 · 共 ${flat.length} 章</div>
        </div>
        <div class="reader-divider"><span class="dot"></span><span>拾卷 · 阅世界</span><span class="dot"></span></div>
        <div class="reader-content" id="readerBody"><div class="reader-loading">正文加载中…</div></div>
        <div class="reader-nav">
          <button class="btn btn-ghost" id="prevCh" ${prevDisabled}>← 上一章</button>
          <select class="reader-chapter-select" id="chapterSelect" aria-label="选择章节">
            ${selectOptions}
          </select>
          <button class="btn btn-primary" id="nextCh" ${nextDisabled}>下一章 →</button>
        </div>
      `;

      $("#prevCh").addEventListener("click", () => goTo(current - 1));
      $("#nextCh").addEventListener("click", () => goTo(current + 1));
      $("#chapterSelect").addEventListener("change", e => goTo(parseInt(e.target.value, 10)));

      // 正文按需加载（拆包后正文在 chapters/ 独立文件中）
      const token = ++loadToken;
      let paras = ch.content;
      if (!paras || !paras.length) {
        try {
          paras = await loadChapterContent(slug, myIndex);
        } catch (err) {
          if (token === loadToken) {
            const b = $("#readerBody");
            if (b) b.innerHTML = '<div class="reader-error">本章正文加载失败，请检查网络后重试。</div>';
          }
          return;
        }
      }
      if (token !== loadToken || myIndex !== current) return;
      const bodyEl = $("#readerBody");
      if (bodyEl) bodyEl.innerHTML = (paras || []).map(p => `<p>${p}</p>`).join("");
      // 末章没有再下一章，空白缓冲已无意义，收起它
      const bufEl = $(".reader-bottom-buffer");
      if (bufEl) bufEl.style.display = (current >= flat.length - 1) ? "none" : "";
    }

    /* ---------- 读到底自动下一章 ---------- */
    let autoNextTimer = null;
    const hintEl = $("#autoNextHint");
    function autoNextCancel() {
      if (autoNextTimer) { clearTimeout(autoNextTimer); autoNextTimer = null; }
      if (hintEl) hintEl.classList.remove("show");
    }
    function checkAutoNext() {
      const s = window.GHReaderSettings ? window.GHReaderSettings.load() : {};
      if (!s.autoNext) return;
      if (current >= flat.length - 1) return;
      const doc = document.documentElement;
      const atBottom = window.innerHeight + window.scrollY >= doc.scrollHeight - 48;
      if (atBottom && !autoNextTimer) {
        if (hintEl) hintEl.classList.add("show");
        autoNextTimer = setTimeout(() => {
          autoNextTimer = null;
          if (hintEl) hintEl.classList.remove("show");
          goTo(current + 1);
        }, 1600);
      } else if (!atBottom && autoNextTimer) {
        autoNextCancel();
      }
    }
    window.addEventListener("scroll", checkAutoNext, { passive: true });
    const anCancelBtn = $("#autoNextCancel");
    if (anCancelBtn) anCancelBtn.addEventListener("click", (e) => { e.stopPropagation(); autoNextCancel(); });

    /* ---------- 点屏翻页：左 1/3 上一章 · 中 1/3 切工具栏 · 右 1/3 下一章 ---------- */
    const readerPageEl = $("#readerPage");
    if (readerPageEl) {
      readerPageEl.addEventListener("click", (e) => {
        if (e.target.closest("a, button, select, option, input, .reader-settings, .reader-catalog, .reader-mask, .reader-topbar, .reader-nav")) return;
        const x = e.clientX, w = window.innerWidth;
        if (x < w * 0.3) goTo(current - 1);
        else if (x > w * 0.7) goTo(current + 1);
        else { const tb = $("#readerTopbar"); if (tb) tb.classList.toggle("hidden"); }
      });
    }

    /* ---------- 全屏沉浸 ---------- */
    const fullBtn = $("#readerFullBtn");
    if (fullBtn) {
      fullBtn.addEventListener("click", () => {
        const d = document, el = d.documentElement;
        if (!d.fullscreenElement && !d.webkitFullscreenElement) {
          const fn = el.requestFullscreen || el.webkitRequestFullscreen;
          if (fn) fn.call(el);
        } else {
          const fn = d.exitFullscreen || d.webkitExitFullscreen;
          if (fn) fn.call(d);
        }
      });
    }

    renderChapter();

    // 一次性绑定目录抽屉事件（静态元素）
    const catBtn = $("#readerCatalogBtn");
    if (catBtn) catBtn.addEventListener("click", (e) => { e.stopPropagation(); openCatalog(); });
    const catClose = $("#readerCatalogClose");
    if (catClose) catClose.addEventListener("click", closeCatalog);
    const mask = $("#readerMask");
    if (mask) mask.addEventListener("click", closeCatalog);
    document.addEventListener("keydown", function esc(e) {
      if (e.key === "Escape") closeCatalog();
    });
  }

  /* ---------- 沉浸阅读：主题/字号/行距/字体设置（localStorage 持久化） ---------- */
  const READER_SETTINGS_KEY = "shijuan_reader_settings_v1";
  // 字号可选档位（A- / A+ 在此数组上步进）
  const READER_FONT_SIZES = [14, 15, 16, 17, 18, 20, 22, 24, 26, 28];
  // 字体族映射（优先本机中文字体，回退到 Web 字体）
  const READER_FONTS = {
    serif: "'Songti SC','SimSun','Source Han Serif SC','Noto Serif CJK SC',Georgia,serif",
    sans: "'PingFang SC','Microsoft YaHei','SimHei','Hiragino Sans GB',-apple-system,'Segoe UI',sans-serif",
    kai: "'Kaiti SC',KaiTi,'STKaiti','Songti SC',serif",
    fangsong: "'FangSong','STFangsong','Songti SC',serif"
  };
  const READER_DEFAULTS = { theme: "sepia", fontSize: 17, lineHeight: 2.0, fontFamily: "serif", autoNext: true };

  function loadReaderSettings() {
    try {
      return Object.assign(
        Object.assign({}, READER_DEFAULTS),
        JSON.parse(localStorage.getItem(READER_SETTINGS_KEY)) || {}
      );
    } catch(e) {
      return Object.assign({}, READER_DEFAULTS);
    }
  }
  function saveReaderSettings(settings) {
    try { localStorage.setItem(READER_SETTINGS_KEY, JSON.stringify(settings)); } catch(e) {}
  }

  function applyReaderSettings() {
    const settings = loadReaderSettings();
    const body = document.body;
    // 清除旧主题
    ["reader-theme-sepia", "reader-theme-paper", "reader-theme-green", "reader-theme-dark"]
      .forEach(c => body.classList.remove(c));
    body.classList.add("reader-theme-" + (settings.theme === "paper" ? "paper" : settings.theme));
    body.style.setProperty("--reader-size", settings.fontSize + "px");
    body.style.setProperty("--reader-line", settings.lineHeight);
    body.style.setProperty("--reader-font", READER_FONTS[settings.fontFamily] || READER_FONTS.serif);
    // 章末空白缓冲高度：开启「自动下一章」时留出一段蓄意下滑的距离，
    // 关闭时压到最小，避免读完后拖着一大片空白。
    body.style.setProperty("--reader-buffer", settings.autoNext ? "40vh" : "24px");
    // 同步设置面板 UI（若存在）
    const sizeVal = $("#fontSizeValue");
    if (sizeVal) sizeVal.textContent = settings.fontSize;
    $$(".rs-opt[data-line]").forEach(el => {
      el.classList.toggle("active", Math.abs(parseFloat(el.dataset.line) - settings.lineHeight) < 0.06);
    });
    $$(".rs-opt[data-fontfam]").forEach(el => {
      el.classList.toggle("active", el.dataset.fontfam === settings.fontFamily);
    });
    // 自动下一章：单枚开关（on/off + aria-checked 同步）
    const autoSw = $("#autoNextSwitch");
    if (autoSw) {
      const on = !!settings.autoNext;
      autoSw.classList.toggle("on", on);
      autoSw.dataset.autonext = on ? "on" : "off";
      autoSw.setAttribute("aria-checked", on ? "true" : "false");
    }
    $$(".theme-dot").forEach(el => {
      el.classList.toggle("active", el.dataset.theme === settings.theme);
    });
  }
  window.GHReaderSettings = { load: loadReaderSettings, apply: applyReaderSettings };

  function initReaderSettingsPanel() {
    const panel = $("#readerSettings");
    if (!panel) return;
    const settings = loadReaderSettings();

    // 字号：A- / A+ 步进（基于档位数组，取最接近档位后前后移动）
    function stepFontSize(dir) {
      const cur = settings.fontSize;
      let idx = 0, best = Infinity;
      READER_FONT_SIZES.forEach((s, i) => {
        const d = Math.abs(s - cur);
        if (d < best) { best = d; idx = i; }
      });
      idx = Math.max(0, Math.min(READER_FONT_SIZES.length - 1, idx + dir));
      settings.fontSize = READER_FONT_SIZES[idx];
      saveReaderSettings(settings);
      applyReaderSettings();
    }
    const minusBtn = $("#fontSizeMinus");
    const plusBtn = $("#fontSizePlus");
    if (minusBtn) minusBtn.addEventListener("click", () => stepFontSize(-1));
    if (plusBtn) plusBtn.addEventListener("click", () => stepFontSize(1));

    // 行距
    $$("#readerSettings [data-line]").forEach(el => {
      el.addEventListener("click", () => {
        settings.lineHeight = parseFloat(el.dataset.line);
        saveReaderSettings(settings);
        applyReaderSettings();
      });
    });
    // 字体
    $$("#readerSettings [data-fontfam]").forEach(el => {
      el.addEventListener("click", () => {
        settings.fontFamily = el.dataset.fontfam;
        saveReaderSettings(settings);
        applyReaderSettings();
      });
    });
    // 自动下一章：开关点击即取反（状态以 settings 为准，不依赖 data 属性）
    const autoSwBtn = $("#autoNextSwitch");
    if (autoSwBtn) {
      autoSwBtn.addEventListener("click", () => {
        settings.autoNext = !settings.autoNext;
        saveReaderSettings(settings);
        applyReaderSettings();
      });
    }
    // 主题
    $$("#readerSettings [data-theme]").forEach(el => {
      el.addEventListener("click", () => {
        settings.theme = el.dataset.theme;
        saveReaderSettings(settings);
        applyReaderSettings();
      });
    });
    // 打开/关闭
    const openBtn = $("#readerSettingsBtn");
    const closeBtn = $("#readerSettingsClose");
    if (openBtn) {
      openBtn.addEventListener("click", () => {
        panel.classList.toggle("open");
        openBtn.classList.toggle("active", panel.classList.contains("open"));
      });
    }
    if (closeBtn) {
      closeBtn.addEventListener("click", () => {
        panel.classList.remove("open");
        if (openBtn) openBtn.classList.remove("active");
      });
    }
  }

  /* ---------- 沉浸阅读：滚动自动隐藏工具条 ---------- */
  function initReaderProgress() {
    const page = $("#readerPage");
    if (!page) return;
    const topbar = $("#readerTopbar");
    let lastY = 0;

    function onScroll() {
      if (!topbar) return;
      const y = window.scrollY;
      // 向下滚动隐藏，向上滚动显示
      if (y > lastY && y > 120) {
        topbar.classList.add("hidden");
      } else {
        topbar.classList.remove("hidden");
      }
      lastY = y;
    }

    window.addEventListener("scroll", onScroll, { passive: true });
  }

  /* ---------- 启动 ---------- */
  document.addEventListener("DOMContentLoaded", () => {
    initNav();
    initReveal();
    injectFooter();
    initHome();
    initNovelDetail();
    initChapters();
    initReader();
    initReaderSettingsPanel();
    initReaderProgress();
    applyReaderSettings();
    window.GHShelf.renderShelf();
    window.addEventListener("shelf:changed", () => window.GHShelf.renderShelf());
  });
})();