<div align="center">

# Magicka 2 · 简体中文补丁

**原生简体中文补丁 / Native Simplified Chinese localization**

[![CI](https://github.com/Kamisato-Yuna/Magicka2-ZH-Patch/actions/workflows/ci.yml/badge.svg)](https://github.com/Kamisato-Yuna/Magicka2-ZH-Patch/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/code-MIT-blue)](LICENSE)
[![Translation](https://img.shields.io/badge/translation-CC%20BY--NC%204.0-lightgrey)](LICENSE-TRANSLATIONS.md)
[![Release](https://img.shields.io/github/v/release/Kamisato-Yuna/Magicka2-ZH-Patch)](https://github.com/Kamisato-Yuna/Magicka2-ZH-Patch/releases)
[![Platform](https://img.shields.io/badge/platform-Steam%20Windows-0078d4)](https://store.steampowered.com/app/238370/Magicka_2/)
[![Game build](https://img.shields.io/badge/game%20build-3982521-orange)](#兼容性)

[简体中文](README.md) · [English](README.en.md) · [变更日志](CHANGELOG.md)

</div>

> **v1.0.0：完整独立重译的 2,751 条简体中文资源。** 本项目在本地从正版游戏资源生成补丁，不分发游戏原始文件、旧版第三方汉化、DLL 或字体。

## 为什么做这个项目

Magicka 2 的 Steam Windows 版没有官方简体中文。这个项目直接重建游戏的原生资源，在本地解决字符串、中文字体和文本排版，而不是注入第三方 DLL 或替换可执行文件。

| 能力 | 说明 |
| --- | --- |
| 本地化 | 原生英文资源槽的 2,751 个字符串；检查动态引用、按键图标、字幕停顿和格式化参数 |
| 中文字体 | 从本机字体生成新增字形，保留原始英文字形；推荐 Noto Serif SC Medium |
| 过场动画 | 字号 32 → 24，长字幕按语义换行 |
| NPC 对话 | 启用游戏已有简体中文断行规则；英文槽的对话宽度上限为 26 字符 |
| 安全安装 | 精确核验原版和生成文件的 SHA-256，先备份，再替换；未知版本拒绝修改 |
| 回滚 | 一条命令恢复原版资源，不修改游戏存档、EXE、DLL 或其他语言 |

## 兼容性

- Steam App ID：`238370`
- Windows 版游戏 Build ID：`3982521`
- Python 3.11+；推荐 Python 3.12。
- 游戏语言必须保持 **English**。其他语言资源不变。
- 仅本机已有合法安装可用。其他平台、版本、其他 MOD 与旧版汉化加载器尚未验证。

## 快速开始

### 1. 准备

1. Steam 中验证游戏文件完整性，退出游戏，移除旧 DLL 注入类汉化（若有）。
2. 安装 [Python](https://www.python.org/downloads/)。
3. 若电脑未安装 Noto Serif SC，可信字体来源：[Noto CJK 官方仓库](https://github.com/notofonts/noto-cjk)。将字体文件保存在本机。

### 2. 获取补丁

```powershell
git clone https://github.com/Kamisato-Yuna/Magicka2-ZH-Patch.git
cd Magicka2-ZH-Patch
python -m pip install .
```

也可下载 [Release](https://github.com/Kamisato-Yuna/Magicka2-ZH-Patch/releases) 中的 Python wheel，运行 `python -m pip install magicka2_zh_patch-1.0.0-py3-none-any.whl`。

### 3. 构建并安装

```powershell
magicka2-zh apply --font "C:\Path\To\NotoSerifSC-VF.ttf"
```

工具自动检测 Steam 目录。若失败，可以明确指定：

```powershell
magicka2-zh --game "D:\SteamLibrary\steamapps\common\Magicka 2" apply --font "C:\Path\To\NotoSerifSC-VF.ttf"
```

安装完成后正常从 Steam 启动游戏。若本机已有 Noto Serif SC Variable，`--font` 可省略。默认使用内置完整中文词库；自定义译文可通过 `--translation` 加载。

**只构建、不改游戏**：将 `apply` 换成 `build`；稍后退出游戏，运行 `magicka2-zh install`。

### 4. 恢复原版

```powershell
magicka2-zh restore
```

默认备份和构建结果保存在 `%LOCALAPPDATA%\Magicka2-ZH-Patch`，可用 `--state-dir` 指定其他目录。工具只接受原始哈希或自身刚生成的哈希；更新游戏后若检测到不匹配，应停止并验证 Steam 文件完整性。

## 技术设计

```mermaid
flowchart LR
    A[本地正版资源] --> B[哈希和资源表校验]
    C[独立简体中文译文] --> D[占位符/标记校验]
    E[本地字体] --> F[新增字形图集]
    B --> G[资源重建]
    D --> G
    F --> G
    G --> H[本地暂存和校验]
    H --> I[备份 / 原子替换]
    I --> J[回滚]
```

三个资源包分别承载字符串、字形与 UI 布局。LuaJIT 2.0 字节码改动仅作用到已验证的本地源码记录，不分发编译后的游戏脚本。构建器验证其他记录与语言变体逐字节一致。

## 质量保证

- Windows / Linux 合成资源格式与事务式安装逻辑测试（CI 不需要安装游戏）。
- 本机 Steam 3982521 原始资源完整构建与回读校验。
- 本机前身 v3 在实际 LuaJIT 2.0 对话代码上测试 1,013 条文本，没有丢字或报错。真实视觉效果仍取决于显示分辨率与字体。
- 公开独立译文 2,751 / 2,751 条，全部通过原生占位符、字幕标记和资源回读检查。完整独立译文仍有游戏内视觉校对空间，欢迎提交翻译与显示问题。

## 贡献

欢迎提交问题报告、翻译建议和代码改进。请先看 [CONTRIBUTING.md](CONTRIBUTING.md)，不要把游戏资源、原始英语全文、旧汉化文件、存档或诊断日志上传到 Issues。

## 许可与声明

原始工具代码采用 **MIT** 许可证；独立翻译贡献采用 [CC BY-NC 4.0](LICENSE-TRANSLATIONS.md)，仅覆盖可授权的新创作部分。游戏与相关资产的著作权仍属于各自权利人；不是官方汉化，也不包含账号、奖励或 DLC 解锁功能。公开版本仅用于非商业粉丝本地化，详见 [NOTICE.md](NOTICE.md)。
