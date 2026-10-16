# 拾卷 · 阅世界 — 小说 / 漫剧观看站

一个以 **手机观看舒适为主、PC 正常观看** 的小说与漫剧观看网站。支持书籍浏览、分类/搜索、章节目录、沉浸式阅读（字号/行距/主题可调）、阅读进度记忆（书架），并预留「漫剧」功能位。

> 📱 已支持 **PWA**：可添加到手机桌面（自带图标）、独立窗口运行、离线阅读已缓存章节。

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
│   ├── books.source.js # ★ 唯一正文数据源（全量正文，约 3.2MB，只有它需要写）
│   ├── books.js        # 目录索引（由 scripts/split_books.js 自动生成，勿手改）
│   └── main.js         # 全站公共脚本（渲染/搜索/分类/进度/阅读设置/导航）
├── chapters/           # 正文分片（按需加载，由 split_books.js 自动生成）
│   ├── jinshi/000.js … 460.js   # 461 个分片
│   └── nily/000.js … 146.js     # 147 个分片
├── scripts/
│   ├── import_book.py     # ★ 统一导入脚本（txt / md / 目录，增量更新，自动转换中文引号）
│   ├── split_books.js     # ★ 拆包脚本：books.source.js → books.js + chapters/*（Node）
│   ├── _regenerate_books.py  # 从源 md 一键重新生成干净的 books.source.js（引号规范化）
│   ├── import_nilizhangcheng.py # 《逆炼长生》分卷合并导入专用
│   ├── clean_nily.py      # 清理 nily 块中的 `---` 占位段落
│   ├── check_books.py     # 数据完整性检查（各卷章节数 + novels.js 一致性）
│   ├── book_words.py      # 统计任意书的章节数与总字数
│   ├── logic-test.js      # jsdom 逻辑自测（Node）
│   ├── settings-test.js   # 阅读设置自测（字号/行距/字体/持久化）
│   ├── smoke-test.js      # 端到端冒烟测试（jsdom 直读真实分片，无需浏览器）
│   └── import-merge-test.py   # 导入合并逻辑测试（按卷插入/新建卷/去重/完整性）
└── source/             # 放置待导入的 txt 小说
```

### 数据分层（为什么会有两个 books 文件）

```
js/books.source.js  ──split_books.js──▶  js/books.js（目录索引，仅标题，约 31KB）
      （唯一正文源）                  └▶  chapters/{slug}/{三位序号}.js（正文分片，按需加载）
```

- **`js/books.source.js`**：全站唯一需要手写/脚本写入的正文数据源。
- **`js/books.js`**：只含书名与各卷章节标题，**由脚本生成，请勿手改**（手改会在下次拆包时被覆盖）。
- **`chapters/`**：每章一个文件，阅读页滚到哪章才加载哪章，首屏因此从 3.2MB 降到约 31KB。
- 任何脚本写完 `books.source.js` 后都会**自动调用 `split_books.js`** 重建索引与分片，无需手动跑两步。

---

## 二、怎么添加/修改小说

本站是**纯静态站点**，数据全部在 `js/novels.js`（元数据）与 `js/books.source.js`（正文）两个文件中。有 2 种管理方式：

### 方式一：直接编辑数据文件（最简单）

- 新增/修改书籍：编辑 `js/novels.js` 的 `window.NOVELS` 数组。
- 新增/修改章节：编辑 `js/books.source.js`，按 `window.BOOKS["slug"] = { title, volumes: [{ name, chapters: [{ title, content }] }] }` 添加（单卷书也可用旧扁平结构 `{ title, chapters }`）。
- **改完必须跑一次拆包**：`node scripts/split_books.js`（会重建 `js/books.js` 与 `chapters/`）。
- 保存后刷新页面即可看到。**不要手改 `js/books.js`**（它是生成物）。

### 方式二：一键导入脚本（推荐，适合任何小说）

**`scripts/import_book.py` 是统一导入工具**，txt / md / 目录都能导，一条命令搞定：

```bash
# 1) 单个 txt 文件（按「第X章/序章/楔子…」自动拆章）
python scripts/import_book.py "E:\你的小说.txt" --slug ni-de-xiaoshuo --name 书名

# 2) 单个 md 文件
python scripts/import_book.py "E:\第1章.md" --name 书名

# 3) 目录（每文件一章的 md，合并为一本书）
python scripts/import_book.py "E:\小说目录"

# 4) 分卷目录（子目录=卷，卷内每章一个 md）→ 每卷一本书（自动以 --prefix 生成 v1/v2/v3…）
python scripts/import_book.py "E:\烬世-灰域觉醒\长篇版" --prefix jinshi

# 5) 分卷目录 + --slug：全部卷合并进同一本已有书，按卷名自动找到对应卷插入
python scripts/import_book.py "E:\烬世-灰域觉醒\长篇版\第三卷-灰潮起源" --slug jinshi --volume 第三卷-灰潮起源
```

> **合并为一本书（按卷合并）**：加 `--slug` 即可，脚本会按卷名（忽略「第/卷/-/·/空格」等差异，如 `第四卷-禁忌之战` 能匹配到 `第四卷·禁忌之战`）把章节插进**已有的那一卷**；卷名不存在时会**自动新建一卷**；章节标题重复的会自动跳过（去重）。导入结束会自动重建索引与分片。

> **引号规范化**：`import_book.py` 与 `_regenerate_books.py` 都会把正文中的 ASCII 直引号 `"` 成对转换为中文弯引号 `“` `”`，因此数据中不需要反斜杠转义，浏览器渲染不会出现 `\` 符号。若旧数据已含反斜杠，用 `_regenerate_books.py` 重新生成即可彻底清除。

可选参数：

- `--slug`：URL 标识（英文/拼音），如 `jinshi`（不填则自动从文件名生成）｜ 加 `--slug` 即启用「合并进已有书」模式
- `--volume`：指定插入到哪一卷（配合 `--slug` 使用）
- `--name`：书名 ｜ `--author`：作者 ｜ `--category`：分类 ｜ `--status`：连载/完结
- `--tagline`：一句话简介 ｜ `--desc`：完整简介 ｜ `--prefix`：分卷目录的 slug 前缀

脚本特性：

1. 自动识别 txt / md / 目录（分卷 or 平铺）三种来源
2. 自动尝试 utf-8 / gbk / big5 编码
3. 按「第X章 / 序章 / 楔子 / 番外」等标题拆章；md 小节标题（## 一）转为 ※ 分隔符
4. **增量导入去重**：同一 slug 重复导入只追加新章节，已存在的跳过
5. **保留手工元数据**：增量导入只刷新「字数/章节数/最新章节」，书名/作者/简介/封面配色等手工编辑内容不会被覆盖
6. **引号规范化**：写入前自动把 ASCII 直引号 `"` 转成中文弯引号 `“` `”`，数据中无需反斜杠转义，杜绝浏览器显示 `\`
7. **安全增量合并**：旧章节原样保留（不重新序列化），新增章节追加到对应卷的 chapters 末尾，不会产生反斜杠累积
8. 写入 `js/books.source.js` 与 `js/novels.js`（自动备份 `.bak`），随后**自动执行 `split_books.js`** 重建 `js/books.js` 与 `chapters/`，刷新即可看到
9. 之后 `git add . && git commit && git push` 即上线

---

## 二·五、日常操作速查

| 想做什么                     | 命令                                                                                         |
| ------------------------ | ------------------------------------------------------------------------------------------ |
| 导入新章节（追加到某卷）             | `python scripts/import_book.py "路径" --slug jinshi --volume 第三卷-灰潮起源`                       |
| 改完 `books.source.js` 后重建 | `node scripts/split_books.js`                                                              |
| 检查各卷章节数                  | `python scripts/check_books.py`                                                            |
| 统计章节数与总字数                | `python scripts/book_words.py`（可跟 slug，如 `book_words.py nily`）                             |
| 跑全部自测                    | `node scripts/smoke-test.js`（另有 `logic-test.js`/`settings-test.js`/`import-merge-test.py`） |
| **导入新书 / 续写怎么操作**        | 见 [`导入新小说速查.md`](导入新小说速查.md)                                                               |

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

全部测试都不需要浏览器，也不需要另起本地服务：

```bash
# 数据完整性检查（各卷章节数 + novels.js 一致性）
python scripts/check_books.py

# 端到端冒烟测试：真实 HTML + 真实分片按需加载（56 项）
node scripts/smoke-test.js

# 阅读逻辑自测：首页/详情/目录/阅读页/书架（40 项）
node scripts/logic-test.js

# 阅读设置自测：字号/行距/字体/持久化（11 项）
node scripts/settings-test.js

# 导入合并逻辑：按卷插入/新建卷/去重/完整性（17 项）
python scripts/import-merge-test.py
```

> 若提示找不到 `jsdom`，先在项目目录 `npm i -D jsdom`。  
> `smoke-test.js` 会把 `chapters/**.js` 的加载改写到磁盘读取，因此它同时校验了  
> 「文件名规范 / 目录索引 / 分片内容」三者是否互相一致 —— 章节打不开这类问题会立刻暴露。

---

© 2026 拾卷 · 阅世界
