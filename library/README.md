# FlashGameDownloader

面向 FlashBox 内容整理的固定尺寸 Tauri 2 桌面工具。提供游戏页面下载、本地 SWF/ZIP/目录导入、资料与图像编辑、发行包导出。窗口尺寸为 980 × 720，不支持调整尺寸或最大化。

## 工程结构

- `src/`：TypeScript 工作台；`src/api/backend.ts` 是唯一原生调用边界。
- `src-tauri/`：Tauri 2 主窗口、固定命令与权限白名单。
- `core/`：无界面 Python 下载解析、资源补齐与包管理内核，使用 JSON 标准输入输出协议。
- `library/`：本地编辑档案；`FlashDownloads/`：保留的原下载游戏。
- `.venv/`：保留的既有 Python 环境；启动不下载依赖。
- `scripts/`：开发启动与包内核验证。

人工开发入口为 `启动.cmd`。需已有 Node、Rust、WebView2 与 Python 环境。前端依赖优先使用本目录安装，也可使用 FlashBox 父目录既有依赖。`npm run build` 执行类型检查和前端构建；`cargo check --manifest-path src-tauri/Cargo.toml --offline` 检查原生壳。启动不执行发行打包、签名或发布。

## 数据与发行规则

ZIP 包包含 `game.json`、`game.swf`、引用的图像和可选的附属资源。附属资源保存在 `resources/`，清单的 `resources` 数组保存相对路径。保留现有 `offical-` 编号；`user-` 转换为同后缀 `offical-`；无编号时按 SWF SHA256 确定稳定编号。编号在界面不可修改，相同编号关联不同 SWF 时拒绝导入。重复放入已管理的包保留本地编辑。

资料包含名称、简介、标签、备注、预留状态、`localVersion`、Logo 和截图。`localVersion` 为本地开发版本。缺失字段补默认值，未知 JSON 字段保留。Logo 使用 PNG/JPG/WebP，截图转为 PNG。支持完整 FWS/CWS，单个 SWF 上限 64 MB，ZIP 总解压上限 256 MB。

网站解析沿用原项目的 7k7k、4399 和 17yy 逻辑，仅接收可独立取得的 SWF；需要额外网页依赖的游戏返回错误。素材解析识别 OpenGraph 封面及明确截图区域，7k7k 详情页可同时提取简介和标签。素材失败不会伪造成功；已取得的游戏会保留，并反馈缺失项目。

导出的 ZIP 可以拖入 Windows FlashBox，作为玩家游戏入库。扩展编辑字段仍保存在包内，FlashBox 展示其中已支持的字段。

## 自动补齐游戏资源

后台模块 [`core/resource_repair.py`](../core/resource_repair.py) 的 `ENABLED` 默认是 `True`。维护者可在该文件中改为 `False` 关闭下载时的扫描与补齐。界面不提供开关。关闭后，ZIP 导入和导出仍保留已有的附属资源。

下载 SWF 后，模块扫描其中可识别的相对路径，从 SWF 同源目录请求 XML、JSON、文本、图片或 MP3。每个包最多收录 24 个附属文件，每个文件最大 512 KiB。模块仅处理可识别的路径，运行时动态拼接的路径可按 SWF 的 SHA-256 在 `VERIFIED` 中补规则。资源获取失败时保留已下载的游戏。

已验证关闭开关后不发出补齐请求，也验证了《最后的忍者》第一关资源从 7k7k 下载、ZIP 导出和重新导入、Windows FlashBox 包内读取与实际进关。后续关卡和其他动态路径未逐一验证。

## 来源与保留

原作者：GitHub 用户 **icefairy999**。原项目：<https://github.com/icefairy999/FlashGameDownloader>。原始 README 保留在 `README.upstream.md`，独立 `.git` 保留。`core/HtmlAnalyse.py`、`Common.py`、`GameDownloader.py` 和 `PHPTool.py` 提取自该项目；后两者将 Tk 提示转换为内核异常并移除旧界面导入。本地改造不代表原作者发行。

控件设计直接复用 FlashBox 已移植的 Teddy-personal Components（WebTV 同源），包括色板、字体、按钮、输入框和弹窗规格；源文件为 FlashBox `src/shared/components/library.css`。字体从项目现有资源复制，保持离线使用。

旧 Tk 界面、播放器及不再使用的参考运行内容按用户要求移入系统回收站；没有清除独立 Git、依赖环境和已有游戏数据。

## 交付给 FlashBox 服务器

导出 ZIP 后，在 Teddy-personal 后台的「文件仓库」选择 FlashBox 上传完整游戏包，在「通用模块 → FlashBox 游戏」填写 `game.json` 中的 `offical-` 编号、名称和对应文件，再保存上架。相同 SWF 的资料修订使用同一编号。ZIP 可携带 Logo、截图、简介与附属资源，客户端下载并验证后入库。每日目录仅下发基础字段。独立运行的 SWF 也可直接上传。

软件自身及其 Python 运行环境用于管理者整理内容，运行在后台之外。前端 `dist/` 是网页构建产物。

