# Forest20Cap — 《森林》1–20 人联机上限调节器

突破《The Forest》（森林，Steam AppID `242760`）原版 8 人房间上限的 ModAPI 模组。主机可在游戏内 **1–20 人**之间自由调节，配置自动持久化。全部源码、构建脚本、部署脚本、验证工具与打包产物均在本仓库开源（MIT）。

## 功能

- 将 `CoopSteamNGUI.GetHostPlayersMax()` 的返回值钳制到 `1..20`，并同步写入 `_hostMaxPlayers` 与大厅 `_playerCountInput.value`
- 主机进入多人模式后显示 F8 可开关的 IMGUI 面板：滑块（1–20）、快捷按钮（4/8/12/16/20）、当前上限、>12 人卡顿提示、配置文件路径
- 解锁大厅房间名输入长度限制（`_gameNameInput.characterLimit = int.MaxValue`）
- 配置保存至 `%LOCALAPPDATA%\Forest20Cap\cap.cfg`，重启后自动恢复；输入非法/缺失时回退到 8 并钳制到合法区间
- 仅主机生效，不修改客户端其他玩家的文件，不联网、不收集数据、无可执行文件

## 兼容与前置条件

| 项目 | 要求 |
| --- | --- |
| 游戏 | The Forest（经典版，**非** Sons of the Forest；后者为 IL2CPP，ModAPI 不支持） |
| 游戏版本 | `1.11b`（主构建，已按该站同类多人模组 `Advanced Hosting` 的注入点构建）；`1.12` 变体见 `dist/variants-1.12/`，未实机验证 |
| 加载器 | [ModAPI v2](https://github.com/FluffyFishGames/ModAPI)（推荐 v2.0.9623） |
| 使用范围 | 主机/自建服务器房主；请勿在未经他人同意的公开服务器使用 |

> 说明：本环境未安装《森林》本体，因此已完成 C# 编译、Mono 2.0 PE 校验、ModAPI XML 头/CheckSum/UniqueId 全项静态验证，**尚未进行实机联机测试**。首次使用请备份存档并用 2–4 人小范围测试，再逐步提高人数。超过 12 人可能卡顿或不同步。

## 快速安装（本地部署）

1. 通过 Steam 安装《森林》并至少启动一次（生成游戏文件校验记录）。
2. 下载并启动 [ModAPI v2.0.9623](https://github.com/FluffyFishGames/ModAPI/releases/download/ModAPI_v2.0.9623/ModAPI.v2.0.9623-20260920.zip)。
3. 将 `dist/Forest20Cap-1.0.0.0-*.mod` 复制到 `<ModAPI>/mods/TheForest/`。
4. 启动 `ModAPI.exe`，在 Mods 页勾选 **Forest20Cap**，点击 Start Game。
5. 进入多人主机大厅后按 **F8** 打开面板调节 1–20 人；设置会自动保存。

自动化部署（同时下载 ModAPI v2 并尝试自动勾选）：

```bash
python tools/deploy.py --download-modapi
```

校验已部署的 `.mod`：

```bash
python tools/verify_mod.py dist/Forest20Cap-1.0.0.0-*.mod
```

## 从源码构建

需要 Python 3.10+、.NET Framework 4.8（Windows）。构建脚本会通过 NuGet / GitHub 自动下载 Roslyn 与 Mono.Cecil，不打包任何第三方二进制或游戏文件：

```bash
python tools/build_mod.py                       # 生成 1.11b 主构建
python tools/build_mod.py --compatible 1.12 --out dist/variants-1.12
```

构建流程：
1. Roslyn 以 C# 5 / .NET 2.0 `mscorlib` 编译 `src/Forest20Coop/*.cs`，得到 `v2.0.50727` 的 Mono 2.0 DLL（无需 PE 重映射）。
2. Mono.Cecil 读取 DLL，按 ModAPI 规则生成 `<InjectInto>` / `<AddMethod>` / `<AddField>` 与 MD5 CheckSum。
3. `GZip(XML头 + CRLF + Base64(DLL))` 打包为 `{ID}-{Version}-{MD5}.mod` 并复验 UniqueId、校验和与嵌入 DLL。

也可使用 Visual Studio 打开 `src/Forest20Coop/Forest20Coop.csproj`（按 [ModAPI 官方开发文档](https://modapi.survivetheforest.net/documentation) 流程创建/构建项目后再打包）。

## 上传至 ModAPI Hub

站点上传入口 `/upload/` 需要 **Steam 账号登录**，因此无法由本仓库代替登录上传。上传规范、分类、表单建议与自检清单见 [docs/UPLOAD_GUIDE.md](docs/UPLOAD_GUIDE.md)。

## 仓库结构

```
src/Forest20Coop/CoopLobby.cs      # 全部 Mod 逻辑（C#）
tools/stubs/Assembly-CSharp.cs     # 仅编译期签名存根，不含游戏代码
tools/build_mod.py                 # 编译 + .mod 打包 + 校验
tools/verify_mod.py                # 独立包校验器
tools/deploy.py                    # 本地 ModAPI 部署脚本
config/modinfo.json                # Mod 元数据（多语言名称/描述/兼容版本）
dist/*.mod + manifest.json         # 可直接部署的成品与 SHA-256
docs/UPLOAD_GUIDE.md               # ModAPI Hub 上传规范与步骤
.github/workflows/build.yml        # CI：构建、校验并上传 artifact
```

## 免责声明

ModAPI Hub 的 FAQ 明确说明：官方不推崇多人用途，多人使用风险自负；VAC 当前未对《森林》生效，但请勿在他人管理的联机会话中使用。本模组遵守站点条款：非商业、无恶意代码、不含游戏本体/破解文件、仅用于自己主持的房间。
