# FE9 Rekindled · 苍炎再燃

**简体中文** · [English](README.en.md)

《火焰之纹章 苍炎之轨迹》的非官方改版。项目为 Dolphin 提供宽屏和界面修正，也探索拉格兹化身、战场指令、奥义与终章剧情的新玩法。

## 下载 · Windows x64 / Android

**首周目推荐 [0.2-dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)。** 这个版本的通关流程测试覆盖更广。[dev175 安装说明](https://github.com/12ds95/fe9-rekindled/blob/v0.2-dev175/INSTALL.md)

**使用 GCM 或 ISO，想加快游戏回合，或遇到第 8 章守城结束后游戏中断等问题，推荐使用最新预发布版 [0.2-dev198](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev198)。** 两个版本都包含「原版增强」和「完整改版」。[安装说明](INSTALL.md) · [完整更新与升级指南](docs/release-0.2-dev198.md)

## dev198 新增功能

**助手 dev198（游戏 dev197）**。两档均支持汉化 V1.2 的 GCZ、GCM 和 ISO。镜像校验未通过时可[接受风险或取消](INSTALL.md)。本版未在 Windows 或 Android 设备上实测。

两档的「敌方回合」也适用于黄方友军和绿方中立军，选项名称不变，帮助文字已更新。

## dev196 新增功能

两档均可在「环境设置」分别设置「我方回合」与「敌方回合」。默认「无」沿用「游戏速度」。「正常」固定原速，「快速」只加快移动，「极简」加快移动并跳过攻击动作，保留技能提示、受击和血量变化。[使用示例](docs/phase-speed-dev196.md)

## dev196 问题修复

- **两档共用**。修复章节奖励经验提示占用游戏启动参数区的问题。
- **完整改版**。修复开启黑龙招募时第 8 章守城结束可能中断的问题。拉格兹守护现在也能减免逆鳞、翼之守护和疾风之刃的追加伤害。风切剑、烈风剑和旋风剑的两格必杀在完整动画中会正确显示受击特效。

## dev196 测试范围

- **Android**　在一加 9R（Android 14，官方 Dolphin 2609b）上通过 ADB 覆盖升级助手，完成两档安装、双向切换、重新校验和恢复安装前配置。完整改版冷启动后，用普通存档副本进入第 1 章并打开地图菜单。
- **Mac**　在 Dolphin 2609a 上用完整改版第 28 章普通档抽检了设置、移动、敌方战斗和下一回合操作。原版增强在 Mac 上仅做构建和指令测试。
- **Windows**　尚未实机验证。两端均未用最终安装包重新通关。

## 平台与准备

已发布的 dev175 和 dev196 都需自备未修改的汉化 V1.2 GCZ。两端助手界面均为中文。

- **Windows x64** 选择 EXE。单文件自带运行库，未签名。已在 Mac 交叉构建并测试核心逻辑，Windows 尚未实测。桌面参考版本为 Mac 实测的 2609a。退出 Dolphin 后选择 Dolphin.exe，核对用户目录，选择游戏镜像并安装。备份与配置保存在同一目录。
- **Android 9+** 选择 APK。老用户请直接覆盖升级，先打开官方 Dolphin 首页，再用助手重新安装所选档位。[操作和实测范围](android/README.md)

达到参考版本的其他环境仍需验证。低于参考版本或无法识别时可单次跳过版本检查。请先备份普通存档，切换后冷启动，勿跨版本使用即时档。

## B 站实机演示

两期演示均使用中文界面。

- [第一期 · 原生 16:9 宽屏与拉格兹机制重做](https://www.bilibili.com/video/BV1PDyNzSEjX/)（04:46，03:47 起含终章剧透）
- [第二期 · 新增技能、奥义重做与特典回想](https://www.bilibili.com/video/BV1tyCyzAE15/)（03:09）

## 两种玩法

| 档位 | 适合谁 | 主要内容 |
| --- | --- | --- |
| 原版增强 | 想沿用原版攻略，补完剧情和支援的玩家 | 16:9 宽屏、[对话雪景](tools/dialogue_snow.py)和 HUD 修正、战斗信息、技能拆卸返书、据点与支援回想、六张附加地图。保留原版成长和战斗规则。 |
| 完整改版 | 想重新安排出战阵容和战术的玩家 | 包含增强版的体验改进，加入主动化身和半化身、人形弱反击、龙族两格吐息、追猎、拉、穿越、武装解除、奥义和首领调整，以及库尔特纳加的剧情与入队。 |

两档都由 Dolphin OnFrame 在运行时应用。**请保留改版前的普通存档。** 扩展道具、职业和角色会写入存档，关闭补丁无法撤销存档里的变化。不要跨版本沿用即时存档。

## 先检查源码

使用 Python 3.11，在仓库根目录运行以下命令。无需游戏文件或第三方依赖。

```sh
python3 -IB tests/test_source.py
```

这会检查源码导入、配置表、错误底包拒绝逻辑，以及 87 处基础宽屏修改的内存映射和 OnFrame 写入值。这里使用合成数据，游戏内表现需另行验收。

## 生成两档配置

需要 **GFEJ01 火花天龙剑与 3DM 联合汉化版 V1.2** 的原始 GCZ。镜像应未打宽屏补丁，文件名可以不同。日版、其他汉化版本和重新压缩的镜像不在当前校验范围内。仓库不提供游戏镜像、汉化包、存档或 Dolphin。

```text
SHA-256  cf0e8f2c9e09d2e8a7f927268baa4975fe664be76efa59ef6e3dcdf11804c816
```

按照[构建说明](BUILD.md)运行 `tools/build_installer_recipes.sh`，得到含原生界面汉化的最终配置。单独运行 `verify.py` 或原版增强生成器得到的是中间文件。完整改版用 FE09 自带立绘合成库尔特纳加战绩卡。

选择 `full.ini`（完整改版）或 `plus.ini`（原版增强），改名为 `GFEJ01.ini`，放到独立 Dolphin 用户目录的 `GameSettings`。不要合并两档。冷启动同一 GCZ 并读取普通存档副本。生成的配置含自备镜像数据，请勿提交到仓库。

## 从哪里开始改

| 想做的事 | 入口 |
| --- | --- |
| 看宽屏写入和原始指令校验 | [宽屏表与校验逻辑](rom/widescreen.py) |
| 调整数值 | [基础参数](patches/phase1-config.json) · [追猎环参数](patches/hunting-ring-config.json) |
| 看技能、指令与加载顺序 | [战术模块组合](tools/build_tactical_bundle.py) · [技能发动提示](tools/combat_skill_hud.py) |
| 看回想与角色资源 | [据点回想](tools/base_intel_replay.py) · [黑龙入队](tools/black_dragon_recruitment.py) · [战绩卡](tools/kurth_card_cv.py) |
| 核对改动 | [验证入口](verify.py) · [基准摘要](tests/reference.py) · [开发说明](CONTRIBUTING.md) |

`VERSION` 标识源码基准。部分模块保留早期的 `lab`、`probe` 文件名，用途是生成或核对补丁数据。请从验证入口运行，避免混用中间配置。

## 技术说明与测试记录

- [原生写入检查](docs/native-layout.md) · [Dolphin FIFO 保护](docs/dolphin-fifo-guard.md) · [macOS 配置](docs/fe09-settings-macos.md)
- [版面记录](docs/trial-preparation-record.md) · [敌军部署](docs/trial-balance-dev188.md) · [第六图调整](docs/trial-balance-dev189.md) · [十回合实战](docs/trial-six-run-dev189.md)

各项记录对应当时的测试版本。[dev196 发布](docs/release-0.2-dev196.md)后的补充验证见上方的 [dev196 测试范围](#dev196-测试范围)。

## 许可与致谢

项目原创代码按 [MIT](LICENSE) 许可。游戏及其角色、美术、文本、汉化内容和第三方软件各归原权利人所有。感谢火花天龙剑、3DM 汉化团队和 Dolphin 开发者。本项目与任天堂、Intelligent Systems 及上述团队无隶属关系。
