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
│   ├── books.js        # 章节数据（window.BOOKS[slug] = { title, volumes: [{ name, chapters }] }）
│   └── main.js         # 全站公共脚本（渲染/搜索/分类/进度/阅读设置/导航）
├── scripts/
│   ├── import_book.py     # ★ 统一导入脚本（txt / md / 目录，增量更新，自动转换中文引号）
│   ├── _regenerate_books.py  # 从源 md 一键重新生成干净的 books.js（引号规范化）
│   ├── check_books.py     # 数据完整性检查（各卷章节数 + novels.js 一致性）
│   ├── logic-test.js      # jsdom 逻辑自测（Node）
│   ├── settings-test.js   # 阅读设置自测（字号/行距/字体/持久化）
│   └── smoke-test.js      # 浏览器端到端冒烟测试（可选，需 playwright-core + Edge）
└── source/             # 放置待导入的 txt 小说
```

---

## 二、怎么添加/修改小说

本站是**纯静态站点**，数据全部在 `js/novels.js` 与 `js/books.js` 两个文件中。有 2 种管理方式：

### 方式一：直接编辑数据文件（最简单）
- 新增/修改书籍：编辑 `js/novels.js` 的 `window.NOVELS` 数组。
- 新增/修改章节：编辑 `js/books.js`，按 `window.BOOKS["slug"] = { title, volumes: [{ name, chapters: [{ title, content }] }] }` 添加（单卷书也可用旧扁平结构 `{ title, chapters }`）。
- 保存后刷新页面即可看到。

### 方式二：一键导入脚本（推荐，适合任何小说）
**`scripts/import_book.py` 是统一导入工具**，txt / md / 目录都能导，一条命令搞定：

```bash
# 1) 单个 txt 文件（按「第X章/序章/楔子…」自动拆章）
python scripts/import_book.py "E:\你的小说.txt" --slug ni-de-xiaoshuo --name 书名

# 2) 单个 md 文件
python scripts/import_book.py "E:\第1章.md" --name 书名

# 3) 目录（每文件一章的 md，合并为一本书）
python scripts/import_book.py "E:\小说目录"

# 4) 分卷目录（烬世模式：子目录=卷，卷内每章一个 md）→ 每卷一本书（自动以 --prefix 生成 v1/v2/v3…）
python scripts/import_book.py "E:\烬世-灰域觉醒\长篇版" --prefix jinshi
```

> **合并为一本书**：分卷导入得到多本书后，如需合并为「一本含多卷」的书，在 `js/books.js` 末尾手工添加合并卷结构（参考现有 `window.BOOKS["jinshi"]` 的 volumes 写法），并在 `js/novels.js` 中只保留一本、删除各分卷条目即可。
>
> 也可直接用 `scripts/_regenerate_books.py` 从源 md 一次性重新生成只含合并书 `window.BOOKS["jinshi"]`（volumes 内联结构）的干净 `books.js`。

> **引号规范化**：`import_book.py` 与 `_regenerate_books.py` 都会把正文中的 ASCII 直引号 `"` 成对转换为中文弯引号 `"` `"`，因此 `books.js` 中不需要反斜杠转义，浏览器渲染不会出现 `\` 符号。若旧数据已含反斜杠，用 `_regenerate_books.py` 重新生成即可彻底清除。

可选参数：
- `--slug`：URL 标识（英文/拼音），如 `jinshi`（不填则自动从文件名生成）
- `--name`：书名 ｜ `--author`：作者 ｜ `--category`：分类 ｜ `--status`：连载/完结
- `--tagline`：一句话简介 ｜ `--desc`：完整简介 ｜ `--prefix`：分卷目录的 slug 前缀

脚本特性：
1. 自动识别 txt / md / 目录（分卷 or 平铺）三种来源
2. 自动尝试 utf-8 / gbk / big5 编码
3. 按「第X章 / 序章 / 楔子 / 番外」等标题拆章；md 小节标题（## 一）转为 ※ 分隔符
4. **增量导入去重**：同一 slug 重复导入只追加新章节，已存在的跳过
5. **保留手工元数据**：增量导入只刷新「字数/章节数/最新章节」，书名/作者/简介/封面配色等手工编辑内容不会被覆盖
6. **引号规范化**：写入前自动把 ASCII 直引号 `"` 转成中文弯引号 `"` `"`，数据中无需反斜杠转义，杜绝浏览器显示 `\`
7. **安全增量合并**：旧章节原样保留（不重新序列化），新增章节追加到对应卷的 chapters 末尾，不会产生反斜杠累积
8. 写入 `js/novels.js` 与 `js/books.js`（自动备份 `.bak`），刷新即可看到
9. 之后 `git add . && git commit && git push` 即上线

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
# 数据完整性检查（各卷章节数 + novels.js 一致性）
python scripts/check_books.py

# 逻辑自测（无需浏览器）
NODE_PATH=... node scripts/logic-test.js

# 阅读设置自测（字号/行距/字体/持久化）
NODE_PATH=... node scripts/settings-test.js

# 浏览器端到端（可选，需要 playwright-core 与 Edge）
node scripts/smoke-test.js
```

---

© 2026 拾卷 · 阅世界