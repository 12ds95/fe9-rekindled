# 苍炎再燃 0.2-dev190 · Windows x64 / Android 双档预发布

> **本次未实机测试。** 两个安装包仅在 Mac 上完成构建和程序校验。Windows 和 Android 均未实机验证本版安装、升级、切换或游戏流程。此前一加 9R 的测试仅适用于旧版。开发期间的 Mac Dolphin 回归另见[测试记录](https://github.com/12ds95/fe9-rekindled/blob/v0.2-dev190/docs/trial-record-weapons-dev190.md)。

## 下载和升级

请自备未修改的 **GFEJ01 火花天龙剑与 3DM 联合汉化 V1.2 GCZ** 和官方 Dolphin。备份普通存档并停止模拟。GitHub 连接不稳时可刷新页面，展开下方 **Assets**，按平台下载一个安装包。Source code 是源码。

- **Android 9 及以上** 下载 APK。已有助手请直接覆盖升级，勿先卸载。首次使用先打开官方 Dolphin 首页，再用助手选 GCZ，在系统文件选择器左上角进入「Dolphin Emulator → GameSettings」并授权。
- **Windows x64** 下载 EXE。启动过一次 Dolphin 后完全退出，运行助手，核对 Dolphin.exe、用户目录和 GCZ。单文件自带运行库，未签名。可用 SHA256SUMS.txt 核对下载文件。
- **升级助手后还需重新安装配置。** 在助手里选「原版增强」或「完整改版」，执行安装或切换，等待回读核对成功。用 Dolphin 重新启动同一 GCZ，从普通存档继续。旧即时档会带回旧代码。已有新增角色、职业或物品的存档请继续用完整改版。

## 从 dev175 更新后怎么玩

**两档共用**

- **战前特技装卸**。主线和附加版面都能在「物品整理」下方选择「特技装卸」，选人后可拆下或装回特技，按 B 返回。奖励经验仍在据点分配。
- **版面记录**。标题画面选「特典 → 附加版面」，选择通关档和地图。调整物品、特技、人选和位置后，选「版面记录」并确认，等待「记录完成」。下次用同一通关格进入时选「是」即可恢复。物品、仓库、特技和环境跨图共用，每图单独记住出击人员和站位。记录保存在记忆卡 A 的独立文件中，不改通关档。出击和战斗不会自动保存准备。已修复交换化身腕轮后误报记录无效的问题。
- **中文界面与图鉴**。新增原生界面和物品提示汉化，修正对白、玛夏闭眼和战前特技菜单退出黑屏。特典图鉴开放全部 174 张插画，无需高清包。

**仅完整改版**

- **流星**从 2 点耐久起可发动，仅第 1、3、5 击耗耐久。剩 1 点照常攻击。修复地图动画多打和完整动画必杀命中特效。
- **武器破坏**命中后按技巧百分比发动，降低目标当前武器一半威力，降幅向下取整、最多 6 点，持续至目标下次行动结束。天然武器也有效，换另一把武器可避开影响。艾塔尔德、拉格尼尔和古尔古兰特免疫。
- **敌军调整**。困难和疯狂从第 23 章起强化部分敌军本武，第 28 章和终章加入少量精英。附加版面按通关档难度调整开场与增援，普通保留原配置。已修复升级武器后熟练度不足的问题。建议出击前查看敌军武器和技能。
- **可选高清补充**。已有 PNG 高清包的玩家可将其解压到 Dolphin 用户目录的 `Load/Textures/GFEJ01`。安装完整改版并停止模拟后，在助手点「生成改版高清补充（可选）」，Android 另选该纹理目录。在 Dolphin 开启自定义纹理并冷启动。未使用高清包可跳过，安装包不含高清包。

[安装、高清补充与恢复](https://github.com/12ds95/fe9-rekindled/blob/v0.2-dev190/INSTALL.md) · [版面记录详解](https://github.com/12ds95/fe9-rekindled/blob/v0.2-dev190/docs/trial-preparation-record.md) · [从源码构建](https://github.com/12ds95/fe9-rekindled/blob/v0.2-dev190/BUILD.md) · [旧版 dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)

**Untested on Windows and Android devices.** Both installers offer Vanilla+ and Full. Supply the original Chinese V1.2 GCZ, reinstall your selected profile after upgrading the helper and cold boot from an in-game save.
