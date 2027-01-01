# Forest20Cap — 《森林》原版下拉框 1–20 人联机上限（无额外 UI）

> 作者 / Author：**HunNingTuu**（MIT 开源，署名见 `LICENSE` 与 `.mod` 内置描述）

突破《The Forest》（森林，Steam AppID `242760`）原版 8 人房间上限的 ModAPI 模组。**不添加任何界面、按钮、快捷键或配置文件**：直接把原游戏「创建多人游戏 / 建立游戏」里的人数下拉框扩展为 **1–20**，房主在原界面正常选人数即可，大厅与 Steam 房间上限随选择生效。全部源码、构建脚本、部署/注入工具、验证器与打包产物均在本仓库开源（MIT）。

## 功能

- 在 `CoopSteamNGUI.Awake()` 阶段把原版 `_lobbySetupScreen._playerCountInput.items` 扩展为 `1..20`（同步维护 `itemData`），**保留游戏原有界面与流程**
- 将 `CoopSteamNGUI.GetHostPlayersMax()` 的钳制由 `2..8` 改为 `1..20`；`OnHostLobbySetup` → `CoopLobbyManager.Create` → `SteamMatchmaking.CreateLobby` 全链路使用新上限
- 零 UI、零快捷键、零配置文件、零外部 DLL 依赖；仅主机/房主生效，不修改客户端其他玩家的文件，不联网、不收集数据、无可执行文件

## 兼容与前置条件

| 项目 | 要求 |
| --- | --- |
| 游戏 | The Forest（经典版，**非** Sons of the Forest；后者为 IL2CPP，ModAPI 不支持） |
| 游戏版本 | `1.11b`（主构建，注入点按 ModAPI 同类多人模组 `Advanced Hosting` 核对）；`1.12` 变体见 `dist/variants-1.12/`，未实机验证 |
| 加载器 | [ModAPI v2](https://github.com/FluffyFishGames/ModAPI)（推荐 v2.0.9623）；或已装 ModAPI v1（BaseModLib）时直接用 `tools/inject_live.py` |
| 使用范围 | 主机/自建服务器房主；请勿在未经他人同意的公开服务器使用 |

## 实机验证（2027-01-01，Steam build `20229486`）

在本机已安装《森林》（v1 环境含 UltimateCheatmenu / Map / ForestFontMod）实测通过：

- 注入后 IL 静态核验：`Awake` 先调用 `ExpandPlayerCountOptions()` 再调用原 `Awake`；`GetHostPlayersMax()` 限幅 `1..20`；全程序集 0 处旧 8 人上限残留；无 `OnGUI` 或自绘控件
- 启动游戏并进入多人主机存档：大厅显示 **玩家: 1/20**，游戏内玩家列表面板同样显示 **玩家: 1/20**，Steam 房间实际按 20 人上限创建
- 进入多人世界稳定运行（约 50–60 FPS），无报错、无额外界面，原有 v1 mod 共存正常

> 超过 12 人可能卡顿或不同步；首次高人数联机请备份存档并逐步增加人数。

## 快速安装（本地部署）

1. 通过 Steam 安装《森林》并至少启动一次。
2. 下载并启动 [ModAPI v2.0.9623](https://github.com/FluffyFishGames/ModAPI/releases/download/ModAPI_v2.0.9623/ModAPI.v2.0.9623-20260920.zip)。
3. 将 `dist/Forest20Cap-2.0.0.0-*.mod` 复制到 `<ModAPI>/mods/TheForest/`。
4. 启动 `ModAPI.exe`，在 Mods 页勾选 **Forest20Cap**，点击 Start Game。
5. 游戏内进入「多人游戏 → 建立游戏 → 新游戏/继续」，直接在原版人数下拉框选 **1–20**，其余流程与原版完全一致。

### 已装 ModAPI v1（BaseModLib）的用户：直接注入

若游戏目录 `TheForest_Data/Managed/` 已有 `BaseModLib.dll` 与 `Mods/RuntimeConfiguration.xml`，可保留现有 v1 mod 不变，直接把本 mod 的 IL 注入游戏程序集（自动备份，可一键回滚）：

```bash
python tools/inject_live.py --game "E:/steam/steamapps/common/The Forest"
# 回滚：
python tools/inject_live.py --game "E:/steam/steamapps/common/The Forest" \
  --restore ../backup_game_before_test/Managed/Assembly-CSharp.dll
```

自动化部署 ModAPI v2（同时下载 ModAPI v2 并尝试自动勾选）：

```bash
python tools/deploy.py --download-modapi
```

校验已部署的 `.mod`：

```bash
python tools/verify_mod.py "dist/Forest20Cap-2.0.0.0-*.mod"
```

## 从源码构建

需要 Python 3.10+（含 `pythonnet`）与 Roslyn/Mono.Cecil；构建脚本会自动从 NuGet / GitHub 下载依赖，不打包任何第三方二进制或游戏文件：

```bash
python tools/build_mod.py                       # 生成 1.11b 主构建
python tools/build_mod.py --compatible 1.12 --out dist/variants-1.12
```

构建流程：
1. Roslyn 以 C# 5 / .NET 2.0 `mscorlib` 编译 `src/Forest20Coop/*.cs`，得到 `v2.0.50727` 的 Mono 2.0 DLL。
2. Mono.Cecil 读取 DLL，按 ModAPI 规则生成 `<InjectInto>` / `<AddMethod>` 与 MD5 CheckSum（仅 4 条条目）。
3. `GZip(XML头 + CRLF + Base64(DLL))` 打包为 `{ID}-{Version}-{MD5}.mod` 并复验 UniqueId、校验和与嵌入 DLL。

## 上传至 ModAPI Hub

站点上传入口 `/upload/` 需要 **Steam 账号登录**，无法由本仓库代替登录上传。上传规范、分类、表单建议与自检清单见 [docs/UPLOAD_GUIDE.md](docs/UPLOAD_GUIDE.md)。

## 仓库结构

```
src/Forest20Coop/CoopLobby.cs      # 全部 Mod 逻辑（C#，无 UI）
tools/stubs/Assembly-CSharp.cs     # 仅编译期签名存根，不含游戏代码
tools/build_mod.py                 # 编译 + .mod 打包 + 校验
tools/verify_mod.py                # 独立包校验器
tools/deploy.py                    # 本地 ModAPI 部署脚本
tools/inject_live.py               # v1 环境直接注入 / 回滚工具
config/modinfo.json                # Mod 元数据（多语言名称/描述/兼容版本）
dist/*.mod + manifest.json         # 可直接部署的成品与 SHA-256
docs/UPLOAD_GUIDE.md               # ModAPI Hub 上传规范与步骤
.github/workflows/build.yml        # CI：构建、校验并上传 artifact
```

## 免责声明

ModAPI Hub 的 FAQ 明确说明：官方不推崇多人用途，多人使用风险自负；VAC 当前未对《森林》生效，但请勿在他人管理的联机会话中使用。本模组遵守站点条款：非商业、无恶意代码、不含游戏本体/破解文件、仅用于自己主持的房间。
