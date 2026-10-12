# 拾卷 · 阅世界 — 小说 / 漫剧观看站

一个以 **手机观看舒适为主、PC 正常观看** 的小说与漫剧观看网站。支持书籍浏览、分类/搜索、章节目录、沉浸式阅读（字号/行距/主题可调）、阅读进度记忆（书架），并预留「漫剧」功能位。

> 纯内容观看站：**不提供联系功能**，前台无邮箱/联系入口。

---

## 一、项目结构

```
novel-site/
├── index.html          # 首页书城（搜索 + 分类 + 排序 + 书籍列表）
├── library.html        # 我的书架（最近阅读 + 进度续读）
├── novel.html          # 书籍详情页
├── chapters.html       # 章节目录页（正序/倒序切换）
├── reader.html         # 沉浸式阅读页（字号/行距/主题可调 + 进度记忆 + 上下章）
├── css/
│   └── style.css       # 全站样式（暖白纸张风）
├── js/
│   ├── novels.js       # 小说元数据（书名/作者/分类/简介/封面配色/标签）
│   ├── books.js        # 章节数据（window.BOOKS[slug] = { title, chapters }）
│   └── main.js         # 全站公共脚本（渲染/搜索/分类/进度/阅读设置/导航）
├── scripts/
│   ├── import_txt.py   # ★ txt 小说一键导入拆章脚本
│   ├── import_jinshi.py# ★ 烬世长篇版批量导入脚本（增量更新）
│   ├── logic-test.js   # jsdom 逻辑自测（Node）
│   └── smoke-test.js   # 浏览器端到端冒烟测试（可选，需 playwright-core + Edge）
└── source/             # 放置待导入的 txt 小说
```

---

## 二、怎么添加/修改小说

本站是**纯静态站点**，数据全部在 `js/novels.js` 与 `js/books.js` 两个文件中。有 2 种管理方式：

### 方式一：直接编辑数据文件（最简单）
- 新增/修改书籍：编辑 `js/novels.js` 的 `window.NOVELS` 数组。
- 新增/修改章节：编辑 `js/books.js`，按 `window.BOOKS["slug"] = { title, chapters: [{ title, content }] }` 添加。
- 保存后刷新页面即可看到。

### 方式二：txt / md 一键导入（推荐，适合整本小说）
把小说放进 `source/` 文件夹，运行：

```bash
python scripts/import_txt.py source/你的小说.txt --slug ni-de-xiaoshuo --name 书名
```

可选参数：
- `--slug`：URL 标识（英文/拼音），如 `shanhai-shiyi`
- `--name`：书名
- `--author`：作者
- `--category`：分类（科幻 / 玄幻 / 古言 / 都市 / 悬疑 / 漫剧）
- `--status`：连载 / 完结
- `--tagline`：一句话简介
- `--desc`：完整简介

脚本会自动：
1. 按「第X章 / 序章 / 楔子 / 番外」等标题拆分章节
2. 统计字数、章节数
3. 生成数据追加到 `js/novels.js` 与 `js/books.js`（自动备份 `.bak`）
4. 刷新页面即可在书城看到新书

---

## 三、漫剧功能预留

- 首页 Hero 已展示「漫剧功能筹备中 · 敬请期待」提示。
- 数据模型 `window.BOOKS` 的章节结构兼容后续漫剧（每章可扩展 `video`、`comic` 等字段）。
- 后续接入漫剧时，只需在书籍详情/章节处增加播放器即可。

---

## 四、本地预览

在项目目录启动静态服务器：

```bash
python -m http.server 8765
```

浏览器打开 `http://localhost:8765/index.html`

---

## 五、部署上线

纯静态站点，可直接部署到 **Cloudflare Pages**（免费，Git 集成自动部署）、GitHub Pages 或任意静态托管。

### Cloudflare Pages（推荐）
1. 将本项目推送到 GitHub 仓库（在项目目录执行）：
   ```bash
   git init
   git add .
   git commit -m "拾卷小说站"
   git branch -M main
   git remote add origin https://github.com/你的用户名/你的仓库.git
   git push -u origin main
   ```
2. Cloudflare Pages → Create project → 连接 GitHub 仓库
3. 框架预设选 **None**，构建命令与输出目录**留空**
4. 部署完成后，每次 `git push` 自动 1-2 分钟更新上线

### 本地改动后上线
```bash
git add .
git commit -m "更新小说/章节"
git push
```

---

## 六、自测

```bash
# 逻辑自测（无需浏览器）
NODE_PATH=... node scripts/logic-test.js

# 浏览器端到端（可选，需要 playwright-core 与 Edge）
node scripts/smoke-test.js
```

---

© 2026 拾卷 · 阅世界