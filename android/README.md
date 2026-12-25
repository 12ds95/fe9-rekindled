# Android 安装助手 0.2-dev190

**简体中文** · [English](README.en.md)

覆盖升级助手后还要重新安装所选档位。[新版操作说明](../docs/release-0.2-dev190.md)

**[首选推荐 · 0.2-dev175 预发布版](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)** · [尝鲜 · 0.2-dev190 预发布版](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev190)

[dev175 安装说明](https://github.com/12ds95/fe9-rekindled/blob/v0.2-dev175/INSTALL.md) · [dev190 安装、切换与恢复](../INSTALL.md#android-测试版) · [打包源码说明](../BUILD.md)

0.1 和 dev175 用户请直接覆盖升级。切勿先卸载，助手需要原有记录才能管理已写入的配置。只支持官方 Dolphin。系统选择器里若没有 Dolphin Emulator 入口，请先打开官方 Dolphin 的首页，再从左上角菜单找 GameSettings。

1. 备份普通存档，停止模拟，打开官方 Dolphin 首页。在 Android 9 及以上安装 APK，0.1 或 dev175 用户请直接覆盖升级。
2. 选择「原版增强」或「完整改版」，选未修改的汉化 V1.2 GCZ。在系统文件选择器的侧栏进入 Dolphin Emulator → GameSettings 并授权。
3. 安装并等待回读核对通过。用 Dolphin 启动同一 GCZ。切换后请冷启动，不要跨档位载入即时档。含新增职业或物品的完整改版存档请继续用完整改版。
4. 卸载前先选「恢复安装前的配置」移除助手管理的 INI。助手不会改动无关配置。

## dev190 实测范围

**Android 已在一加 9R 实测**（Android 14、官方 Dolphin 2609b，沿用原共享目录）。从 dev175 覆盖升级、两档安装、双向切换、重新校验和恢复配置均通过。原版增强读档通过，完整改版进入附加版面第一图的战前菜单。手机端未测战斗和高清补充，Windows 版尚未实机测试。

测试机为 LE2100，Dolphin 构建号 43134。通过 ADB 覆盖安装发布 APK，沿用游戏选择和目录授权。重开助手后仍能识别配置。两档配置从手机回读后均与发布基准逐字节一致。原版增强读档由玩家本人确认。其他机型、全新私有目录、低版本跳过和断电恢复未验证。
