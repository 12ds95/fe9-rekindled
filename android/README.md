# Android 安装助手 0.2-dev196

**简体中文** · [English](README.en.md)

覆盖升级助手后还要重新安装所选档位。[新版操作说明](../docs/release-0.2-dev196.md)

**首周目推荐 [0.2-dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)。** **想加快游戏回合，或遇到第 8 章守城结束后游戏中断等问题，推荐使用最新预发布版 [0.2-dev196](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev196)。**

[dev175 安装说明](https://github.com/12ds95/fe9-rekindled/blob/v0.2-dev175/INSTALL.md) · [dev196 安装、切换与恢复](../INSTALL.md#android-测试版) · [打包源码说明](../BUILD.md)

已有助手的玩家请直接覆盖升级。切勿先卸载，助手需要原有记录才能管理已写入的配置。只支持官方 Dolphin。系统选择器里若没有 Dolphin Emulator 入口，请先打开官方 Dolphin 的首页，再从左上角菜单找 GameSettings。

1. 备份普通存档，停止模拟，打开官方 Dolphin 首页。在 Android 9 及以上安装 APK，已有助手的玩家请直接覆盖升级。
2. 选择「原版增强」或「完整改版」，选未修改的汉化 V1.2 GCZ。在系统文件选择器的侧栏进入 Dolphin Emulator → GameSettings 并授权。
3. 安装并等待回读核对通过。用 Dolphin 启动同一 GCZ。切换后请冷启动，不要跨档位载入即时档。含新增职业或物品的完整改版存档请继续用完整改版。
4. 卸载前先选「恢复安装前的配置」移除助手管理的 INI。助手不会改动无关配置。

## dev196 测试范围

在一加 9R（Android 14，官方 Dolphin 2609b）上通过 ADB 覆盖升级助手，完成两档安装、双向切换、重新校验和恢复安装前配置。完整改版冷启动后，用普通存档副本进入第 1 章并打开地图菜单。

本次使用已有的 Dolphin 共享目录。助手能拒绝错误目录和非 GCZ 文件，切换档位中断后重新打开助手，原档位配置保持完整。本次未测试高清纹理。两端安装包均在 Mac 构建，已核对核心逻辑和内置资源。Windows 尚未实机验证。
