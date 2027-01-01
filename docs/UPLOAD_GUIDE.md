# ModAPI Hub 上传合规指南

目标站点：`https://modapi.survivetheforest.net/mods/`，上传入口 `https://modapi.survivetheforest.net/upload/`（**需要 Steam 账号登录**，未登录会显示 "Login to view this page"）。

## 站点规则核对（来自站点 Imprint / FAQ / 文档）

| 规则 | 本模组符合情况 |
| --- | --- |
| 禁止违法/被禁内容，禁止盗版、破解、游戏本体文件 | ✅ 仅含自研 C# DLL 与 XML 头，不含任何游戏/Unity/ModAPI 文件 |
| 禁止商业用途、广告、用账号托管站外图片素材 | ✅ 非商业，使用纯文本说明，无站外图床托管 |
| 禁止恶意代码、隐瞒功能；上传者自担运行风险 | ✅ 源码全开源、功能与配置文件路径在描述中明确披露 |
| 仅支持正版游戏（FAQ 明确不处理盗版版本） | ✅ 面向 Steam 正版 1.11b |
| 多人模组：官方不推崇，风险自负；勿在他人的联机会话中使用 | ✅ 仅主机生效，描述中写明"主机/自建房间使用"并附稳定性警告 |
| 需清晰说明功能、安装步骤、依赖 | ✅ 见本仓库 README 与下方上传文案 |
| `.mod` 文件格式与命名 | ✅ `GZip(XML头 + Base64 DLL)`，文件名 `{ID}-{Version}-{32位小写MD5}.mod`，符合 ModAPI v2.0.9623 校验正则 |

## 上传步骤

1. 用 Steam 账号登录 `https://modapi.survivetheforest.net`（`?login`）。
2. 打开 `https://modapi.survivetheforest.net/upload/`。
3. 选择游戏 **The Forest**，分类 **Multiplayer**。
4. 上传 `dist/Forest20Cap-1.0.0.0-cd78a8c3f2a19faceb48cb8cc154dfb2.mod`（SHA-256 见 `dist/manifest.json`）。
5. 兼容版本填 **1.11b**，版本号 `1.0.0.0`。
6. 填写名称与描述（可使用下方文案），附上 GitHub 仓库链接以方便审核与开源核验。
7. 发布后从站点下载一次，与本地 `.mod` 比对 SHA-256，并用 `tools/verify_mod.py` 复验。

## 建议上传文案

**标题**：`Forest20Cap - 1-20 Player Multiplayer Cap`

**简介（EN）**：
> Break the vanilla 8-player host lobby cap. Adjust max players from 1 to 20 in-game with F8 (slider + preset buttons), auto-saved to %LOCALAPPDATA%/Forest20Cap/cap.cfg. Host only; requires ModAPI v2 and The Forest 1.11b. Fully open-source on GitHub. Warning: >12 players may lag or desync; use only in your own hosted session.

**简介（中文）**：
> 突破原版 8 人联机上限，主机可在 1–20 人之间自由调节（F8 面板，滑块 + 快捷按钮），配置自动保存。仅主机使用，需 ModAPI v2 与《森林》1.11b。全部源码 GitHub 开源。注意：超过 12 人可能卡顿/不同步，请仅在自己主持的房间使用。

**安装说明**：
> 1. Install ModAPI v2 (https://github.com/FluffyFishGames/ModAPI/releases). 2. Copy the .mod file to `<ModAPI>/mods/TheForest/`. 3. Start ModAPI.exe, enable "Forest20Cap" in Mods tab, Start Game. 4. Host a multiplayer game, press F8 to set 1-20 players.

**开源地址**：填写 GitHub 仓库 URL。

## 上传前自检

- [ ] `python tools/verify_mod.py dist/Forest20Cap-*.mod` 通过
- [ ] 描述包含依赖（ModAPI v2）、安装步骤、兼容版本、多人风险提示、源码链接
- [ ] 压缩包内无 `.exe`、游戏 DLL、破解/盗版内容
- [ ] 未在其他玩家的服务器中测试或使用
- [ ] 如使用 dedicated server，请改用官方 `serverPlayers` / `-serverplayers` 配置（本模组针对主机大厅）
