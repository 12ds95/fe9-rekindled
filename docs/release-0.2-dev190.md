# 苍炎再燃 0.2-dev190 · Windows x64 / Android 双档预发布

**[首选推荐 · 0.2-dev175 预发布版](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)** · [尝鲜 · 0.2-dev190 预发布版](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev190)

首次游玩建议选择 [dev175 并按对应说明安装](https://github.com/12ds95/fe9-rekindled/blob/v0.2-dev175/INSTALL.md)。下文介绍 dev190 的新增功能和修复。

> **游戏只做了部分冷启动测试，覆盖面小于此前的通关测试。** 主线已经通关，这一轮没有从序章重新打到终章。开发期间在 Mac 的 Dolphin 上用普通存档副本分阶段复测了部分流程，例如第 19 章据点与战前菜单、终章流星、附加版面第一图的记录恢复与出击。没有逐章重测，也没有逐条播放所有修订对白。
>
> **Android 已在一加 9R 实测**（Android 14、官方 Dolphin 2609b，沿用原共享目录）。从 dev175 覆盖升级、两档安装、双向切换、重新校验和恢复配置均通过。原版增强读档通过，完整改版进入附加版面第一图的战前菜单。手机端未测战斗和高清补充，Windows 版尚未实机测试。

## 下载和升级

请自备未修改的 **GFEJ01 火花天龙剑与 3DM 联合汉化 V1.2 GCZ** 和官方 Dolphin。备份普通存档并停止模拟。GitHub 连接不稳时可刷新页面，展开下方 **Assets**，按平台下载一个安装包。Source code 是源码。

- **Android 9 及以上** 下载 APK。已有助手请直接覆盖升级，勿先卸载。首次使用先打开官方 Dolphin 首页，再用助手选 GCZ，在系统文件选择器左上角进入「Dolphin Emulator → GameSettings」并授权。
- **Windows x64** 下载 EXE。启动过一次 Dolphin 后完全退出，运行助手，核对 Dolphin.exe、用户目录和 GCZ。单文件自带运行库，未签名。可用 SHA256SUMS.txt 核对下载文件。
- **升级助手后还需重新安装配置。** 在助手里选「原版增强」或「完整改版」，执行安装或切换，等待回读核对成功。用 Dolphin 重新启动同一 GCZ，从普通存档继续。旧即时档会带回旧代码。已有新增角色、职业或物品的存档请继续用完整改版。

## 汉化与原版修复（两档共用）

- 补齐 **132 项中文界面**，包括存读档章名、章节标题、据点、部队状态、战斗预报和教学菜单。无需高清包。
- 补齐 **14 段物品、金币和武器等级通知**，包括「获得」「已损坏」「送入输送队」「武器等级上升」。据点分配经验时会显示实际数值，战前选人时会显示还能出击几人。
- 修订剧情、支援、教学和旁白 **52 条文本中的 56 处残留日文**，包括伊娜、卡利亚等名称。另修正转职条件、装饰品说明、地名和假名索引。
- 修复玛夏的大、小头像闭眼时仍露出蓝色虹膜的问题。

## 从 dev175 更新后怎么玩

**两档共用**

- **战前特技装卸**。主线和附加版面都能在「物品整理」下方选择「特技装卸」，选人后可拆下或装回特技，按 B 返回。奖励经验仍在据点分配。
- **版面记录**。标题画面选「特典 → 附加版面」，选择通关档和地图。调整物品、特技、人选和位置后，选「版面记录」并确认，等待「记录完成」。下次用同一通关格进入时选「是」即可恢复。物品、仓库、特技和环境跨图共用，每图单独记住出击人员和站位。记录保存在记忆卡 A 的独立文件中，不改通关档。出击和战斗不会自动保存准备。
- **图鉴**。在「特典 → 图鉴」中可直接查看四个分类的全部 174 张插画。

**仅完整改版**

- **流星**从 2 点耐久起可发动，仅第 1、3、5 击耗耐久。剩 1 点照常攻击。
- **武器破坏**由额外扣耐久改为暂时降低武器威力，最多降 6 点，当轮战斗立即生效。
- **敌军调整**。困难和疯狂从第 23 章起强化部分敌军本武，第 28 章和终章加入少量精英。附加版面按通关档难度调整开场与增援，普通保留原配置。建议出击前查看敌军武器和技能。
- **可选高清补充**。已有 PNG 高清包的玩家可将其解压到 Dolphin 用户目录的 `Load/Textures/GFEJ01`。安装完整改版并停止模拟后，在助手点「生成改版高清补充（可选）」，Android 另选该纹理目录。在 Dolphin 开启自定义纹理并冷启动。未使用高清包可跳过，安装包不含高清包。

[安装、高清补充与恢复](https://github.com/12ds95/fe9-rekindled/blob/main/INSTALL.md) · [版面记录详解](https://github.com/12ds95/fe9-rekindled/blob/main/docs/trial-preparation-record.md#玩家操作) · [从源码构建](https://github.com/12ds95/fe9-rekindled/blob/v0.2-dev190/BUILD.md) · [旧版 dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)

**Android tested on a OnePlus 9R** with Android 14, official Dolphin 2609b and an existing shared directory. Upgrading from dev175, installing and verifying both profiles, switching both ways and restoring settings passed. Vanilla+ loaded a save. Full reached preparations on the first Trial Map. Mobile combat, HD generation and Windows remain untested.
