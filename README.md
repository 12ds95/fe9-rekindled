# FE9 Rekindled · 苍炎再燃

**简体中文** · [English](README.en.md)

《火焰之纹章 苍炎之轨迹》的非官方改版。项目为 Dolphin 提供宽屏和界面修正，也探索拉格兹化身、战场指令、奥义与终章剧情的新玩法。

**[下载 Windows x64 和 Android 测试版 0.2-dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175)**

**源码版 dev184** 修复两档从战前「特技装卸」退出时的黑屏。主线和特典附加版面都适用。更新后请结束当前游戏，重新启动并读取普通存档。

**源码版 dev183** 更新完整改版的「武器破坏」。命中后按技巧百分比发动，降低当前武器一半威力，降幅向下取整、最多 6 点，持续至目标下次行动结束。天然武器也有效。困难与疯狂从第 23 章起按等级强化普通敌军本武，第 28 章和终章有少量技能精英。疯狂终章只有中央 B 阶红龙拥有逆鳞。请冷启动并从敌军部署前的普通档进入。

**源码版 dev182** 更新了流星和游戏内说明。完整改版的「流星」从 2 点耐久起可发动，只有第 1、3、5 击各耗 1 点。剩 1 点时照常攻击。发动率、伤害和各击独立必杀的规则不变。

**源码版 dev181** 在原版增强和完整改版中加入战前「特技装卸」。普通章节和特典的附加版面都可在「物品整理」下方直接装卸技能，经验分配仍在据点。更新后请冷启动并读取普通存档。

两档都修正了育成经验、出击人数等中文提示及 52 条对白和说明。两档都包含玛夏闭眼修复，并开放特典图鉴全部 174 张插画。这些改动无需高清材质。上方 dev175 安装包尚未包含这些更新。

两个安装助手都提供原版增强与完整改版，需自备未修改的汉化 V1.2 GCZ。[安装、切换与恢复](INSTALL.md) · [从源码打包](BUILD.md)

- **Windows x64** 选择 EXE。单文件自带运行库，未签名。已在 Mac 交叉构建并测试核心逻辑，Windows 尚未实测。桌面参考版本为 Mac 实测的 2609a。
- **Android 9+** 选择 APK。已在一加 9R、Android 14、官方 Dolphin 2609b（43134）上验证覆盖升级和双档切换。[实测范围](android/README.md)

达到参考版本的其他环境理论可用。低于参考版本或无法识别时可单次跳过版本检查。请先备份普通存档，切换后冷启动，勿跨版本使用即时档。

## B 站实机演示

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

在 macOS 或 Linux 终端中，选择所需档位的命令，把镜像路径换成自己的文件路径。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
# Vanilla+ / 原版增强
.venv/bin/python -IB tools/build_vanilla_plus.py --rom "/path/to/GFEJ01.gcz" --out build/plus
# Full / 完整改版
.venv/bin/python verify.py --rom "/path/to/GFEJ01.gcz" --output GFEJ01.ini
```

Windows PowerShell 可使用 `py -3.11 -m venv .venv`，并将后两行的解释器换成 `.venv\Scripts\python.exe`。当前验证环境为 macOS 和 Python 3.11。

完整改版的验证脚本只读镜像，在临时目录重建 dev184 基准，从游戏自带立绘合成库尔特纳加战绩卡。全部检查通过后，才会生成新的 `GFEJ01.ini`。已有文件不会被覆盖。省略 `--output GFEJ01.ini` 可以只做验证。

在独立的 Dolphin 用户目录下，将生成文件放入 `GameSettings`，冷启动同一份原始 GCZ，从游戏内读取普通存档副本。87 处基础宽屏修改由首个 OnFrame 组应用。无需写入镜像。相同游戏 ID 的其他镜像也会读取这份配置，请将它们分开测试。生成文件包含从自备游戏提取的数据，请勿提交到仓库。

## 从哪里开始改

| 想做的事 | 入口 |
| --- | --- |
| 看宽屏写入和原始指令校验 | [宽屏表与校验逻辑](rom/widescreen.py) |
| 调整数值 | [基础参数](patches/phase1-config.json) · [追猎环参数](patches/hunting-ring-config.json) |
| 看技能、指令与加载顺序 | [战术模块组合](tools/build_tactical_bundle.py) · [技能发动提示](tools/combat_skill_hud.py) |
| 看回想与角色资源 | [据点回想](tools/base_intel_replay.py) · [黑龙入队](tools/black_dragon_recruitment.py) · [战绩卡](tools/kurth_card_cv.py) |
| 核对改动 | [验证入口](verify.py) · [基准摘要](tests/reference.py) · [开发说明](CONTRIBUTING.md) |

`VERSION` 标识源码基准。部分模块保留早期的 `lab`、`probe` 文件名，用途是生成或核对补丁数据。请从验证入口运行，避免混用中间配置。

## 许可与致谢

项目原创代码按 [MIT](LICENSE) 许可。游戏及其角色、美术、文本、汉化内容和第三方软件各归原权利人所有。感谢火花天龙剑、3DM 汉化团队和 Dolphin 开发者。本项目与任天堂、Intelligent Systems 及上述团队无隶属关系。
