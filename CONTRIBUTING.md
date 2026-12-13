# 参与开发 · Contributing

## 修改与验证

1. 从 [README](README.md) 中的无镜像检查开始。需要改规则时，先确认对应配置在 [战术组合](tools/build_tactical_bundle.py) 中如何被读取。部分旧参数仅用于生成关闭组或识别旧值。
2. 在 `tests/` 增加可复现的用例。修改 PowerPC 代码时，检查原指令、寄存器、分支返回和关闭路径。变更公共钩子时，还要检查所有可能启用的代码段、静态表与可写区间。
3. 使用自备镜像运行 `verify.py`。它会把源码与参数复制到临时目录，按基础、化身、战术、入队及渲染的依赖顺序计算数据。开发基准有 145 组定义、74 个启用组、290,961 条启用写入。导出时在开头加入 87 条基础宽屏写入，合计 146 组定义、75 个启用组、291,048 条启用写入。
4. 预期内的功能变更也可能触发摘要不符。先比较差异与组序，再在同一次修改中更新相关用例、说明和 [参考摘要](tests/reference.py)。不要为了消除报错直接替换摘要。
5. 报告结果时区分代码、指令测试和游戏内验证。若验证游戏，请注明 Dolphin 版本、平台、镜像版本、选项、普通档入口及实际终点。缺失采样或跳过的用例不能算通过。

仓库仅接收源码、必要参数和测试。请勿提交游戏文件、生成的 INI、提取的角色资源、个人配置、存档、转储或含本机路径的日志。提交代码前请确认你有权按 [MIT](LICENSE) 许可贡献。

## Changes and verification

1. Start with the disc-free checks in the [English guide](README.en.md). Follow each parameter through the [tactical composition](tools/build_tactical_bundle.py). Some legacy values exist only for disabled groups or to recognize older data.
2. Add a reproducible test under `tests/`. For PowerPC changes, check original instructions, registers, return branches and disabled paths. For shared hooks, check executable regions, static tables and writable buffers across affected combinations.
3. Run `verify.py` with your own image. It copies source and parameters to temporary storage and reconstructs the base, transformation, tactical, recruitment and rendering layers in order. The reference contains 145 definitions, 74 enabled groups and 290,961 active writes. The export prepends 87 widescreen writes for 146 definitions, 75 enabled groups and 291,048 active writes.
4. Intentional changes can trigger a digest mismatch. Review the differences and group order before updating the tests, notes and [reference hashes](tests/reference.py) together. Avoid blindly refreshing expected hashes.
5. Distinguish source checks, instruction tests and live gameplay. For a game test, record the Dolphin version, platform, input revision, options, in-game save entry point and observed endpoint. Missing samples and skipped cases do not count as passes.

Keep contributions limited to source, required parameters and tests. Exclude game files, generated INIs, extracted art, personal settings, saves, dumps and logs with local paths. Only contribute code you have the right to license under [MIT](LICENSE).
