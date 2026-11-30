# s.p.l.i.t 汉化项目

> 本文件由 `start-translate` skill 自动生成，请补充游戏信息与汉化方案。

## 游戏信息
- 原名：s.p.l.i.t
- 中文名：沿用原名
- 开发商：Mike Klubnika
- 发行商：Mike Klubnika、Oro Interactive
- 发行平台：Steam（Windows、Linux），2025 年 7 月 24 日发售
- 引擎：Godot 4.4.1（本机 Windows 版可执行文件内嵌的 PCK 头）
- 原语言：英语（商店列出的界面与配音语言）

## 游戏简介

玩家以第一人称操作终端，并通过 IRC 和同伴交换线索，在一座电子设施中推进调查。这是一部以命令输入与解谜为主要玩法的短篇心理恐怖游戏。商店提示包含暴力、自伤和自杀描写。 [Steam 商店](https://store.steampowered.com/app/3684610/split/)

## 汉化目标
- 范围：菜单、剧情、终端可读文本和图片文字，保留游戏识别的命令及参数。
- 目标语言：简体中文
- 图片文字翻译：启用

## 图片文字流程
- 选择记录：`localization_project.json`。
- 启用时：常规解包 → `game-image-extract` → `game-translate`（常规/图片数据集独立）→ `game-image-repack` → 引擎回填。

## 技术栈
| 环节 | 工具 | 版本 |
|------|------|------|
| 提取 | GDRE Tools、Python | 2.6.4、3.12.10 |
| 图片抽取 | PP-OCRv6 medium CUDA、本地 Qwen3-VL、Codex 视觉确认 | PP-OCRv6、Qwen3-VL 8B |
| 翻译 | `game-translate` 共用程序 | API 优先级与故障转移沿用工作区配置 |
| 回填 | GDRE Tools、Godot CTEX、Noto Sans SC | GDRE Tools 2.6.4、Godot 4.4.1 |

## 文本提取

- 本机版本的资源位于 `Game/split_Windows/split.exe` 内嵌的 PCK 中。原版 EXE 的 SHA-256 为 `2f5e7e3ec06e1e3eca3623e75df65de342dc39e21b886b59ba5d455bc752c9f6`。
- 使用 GDRE Tools 2.6.4 的无头 `--recover` 将项目还原到 `Analysis/recovered/`。工具校验并提取了 1,346 个文件，反编译了 117 个脚本。GDScript 字节码版本为 `77af6ca`。 [GDRE Tools 2.6.4](https://github.com/GDRETools/gdsdecomp/releases/tag/v2.6.4)
- 运行 `python extract_text.py Analysis/recovered s-p-l-i-t_text.csv`，从场景、动画和脚本中导出 430 条文本，包括 122 条 IRC 消息。配套 `.mapping.json` 逐条记录资源位置及原文哈希，`.context.json` 提供场景和说话人信息。
- IRC 说话人、延时及事件标记是脚本解析的一部分。启动日志包含脚本依赖的时序标记，首批提取保留该日志。示意图和档案表格先提取标题，表格内容仍需逐栏核对。

## 图片文字提取

- 解包后索引 260 个栅格图文件，按像素去重后为 202 张。Godot 来源清单记录了原图和实际导入的 CTEX 路径。
- 通过正式入口 `Tools/image_text/run.ps1 pipeline` 使用 GPU PP-OCRv6 medium 扫描 202 张，103 张送至本地 Qwen，97 张返回可收集结果。对话中查看了 69 张联系表，按原图核对优先界面的文字与位置。
- 导出 42 条已确认原文，覆盖 78 处位置。清单包含启动警告、登录框、IRC、命令提示符、浏览器和部分场景道具。38 张包含未裁决区域或缺少可用复核，保留原始图片和记录。

## 翻译

- 常规 430 条及已确认图片 42 条各走独立的术语冻结、试译、正文、草稿校验、润色和独立审校。最终正式导出记录保存在两份 `final_validation.json`。
- IRC 语气按说话人处理。终端命令、参数、文件名、BBCode、printf 占位符与脚本识别标记按 `TranslateFiles/exclusion_list.json` 及逐条语境保护。终端帮助的固定行数经过定向结构复查。

## 回填

- `stage_text.py` 根据字段位置和原文哈希回填。IRC 剧情触发同时识别对应中文消息，思绪提示显示中文并保留原有英文按键序列。游戏加载原字体时追加 Noto Sans SC 中文回退字体。
- 图片文字采用笔画级清理和同尺寸重绘。复核预览后，按原图修正命令提示符、IRC 菜单和发送键的文本区域，再按原 GPU 资源路径导入 19 张 CTEX，保留原始纹理尺寸、页内边框与 mipmap 数量。 [Godot 4.4.1 纹理导入器](https://github.com/godotengine/godot/blob/4.4.1-stable/editor/import/resource_importer_texture.cpp)
- `build_godot_patch.py` 验证原版 EXE、正式译文及贴图清单，编译 16 个 GDScript、重映射 7 个场景，用 GDRE Tools 重建内嵌 PCK。构建物位于 `Analysis/local-build-v1.009-03/`。
- 在隔离存档目录中，以原版引擎无头加载游戏入口、菜单、主场景、林间道路及结尾场景，五项均返回 0。启动和主场景强制退出时报告的音频资源与原版对照一致。Noto Sans SC 覆盖两份正式译文的全部汉字。
- 已通过 `install_local.ps1` 同步至 Steam 的 `split_Windows/split.exe`，并校验安装文件及同目录的 `split.exe.original-v1.009.bak`。从 Steam 正常启动即可。
- 字体修复构建位于 `Analysis/local-build-v1.009-font650/`。用 fontTools 从 Noto Sans SC 可变字体生成字重 650 的静态回退字体，原文件默认字重为 100。Godot 以 2 倍超采样绘制中文。菜单未选中项提高到 82% 不透明度，无法继续时保留 55% 的禁用样式。
- 在同一个 1024×768 菜单场景渲染旧版与修复版，逐项查看「开始」「继续」「选项」「退出」及署名。五个场景通过加载检查，具体结果绑定本次 EXE 哈希并记录在 `Verification/font-readability.json`。修复版已同步至 Steam，原版与上一版补丁均已备份。

## 已知问题

- 已通过主菜单实机渲染对比。实机交互、存档继续、思绪键入位置和终端中文排版仍待游玩验证。
- 部分道具小字、装饰 CRT 的文件列表和启动日志保留原文，图片映射清单记录 38 张待进一步核对的图片。

## 版本记录
- 2026-11-27 - 初始化汉化项目工作区（start-translate skill）
- 2026-11-27 - 完成第一版本机简体中文回填，适配 Steam v1.009（Stable）。
- 2026-11-30 - 修复极细中文字体及菜单低对比度。

## 对外发布

- 首发包 `s.p.l.i.t_子非鱼汉化1.0.zip`，支持 Windows Steam v1.009（Stable）。通过安装脚本将差分应用到本地原版，安装完成后从 Steam 启动。[GitHub Releases](https://github.com/zfyu222/s-p-l-i-t-hanhua/releases/)
- 发布工程提供[常规译文](s-p-l-i-t_text_translated.csv)、[常规资源映射](s-p-l-i-t_text.mapping.json)、[贴图译文](s-p-l-i-t_images_text_translated.csv)、[贴图资源映射](s-p-l-i-t_images_text.mapping.json)、[构建入口](build_godot_patch.py)及[重建指引](Release/BUILD.md)。
- 七项安装回放通过。完整的游戏交互验收仍待记录，已知范围见本档案「已知问题」。[安装验证](Verification/release-installer.json)
- 封面为 `Dispatch/Artwork/title.png`，使用 Steam 官方胶囊图作为构图与配色参考，由 ImageGen 生成。署名使用「子.非.鱼.汉.化」。[封面](Dispatch/Artwork/title.png) [素材记录](Dispatch/Artwork/source.json)
