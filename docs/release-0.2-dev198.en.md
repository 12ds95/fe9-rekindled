# FE9 Rekindled 0.2-dev198

[简体中文](release-0.2-dev198.md) · **English**

For a first playthrough with the original GCZ, we still recommend [dev175](https://github.com/12ds95/fe9-rekindled/releases/tag/v0.2-dev175). Choose dev198 for GCM or ISO support, faster turns or fixes such as the Chapter 8 defense interruption.

### Changes

- **Image support**. Vanilla+ and Full on Windows and Android can read Chinese V1.2 GCZ, GCM and ISO images without conversion. The installer leaves the image untouched.
- **Verification warning**. If the check fails, Cancel (取消) closes only the warning. Later actions reopen it. Choose Accept risk (接受风险), then try the action again. You can also select another image or exit. Continuing may cause missing changes, glitches or crashes. You will need to troubleshoot these yourself.
- **Phase speed**. Installer dev198 includes game dev197. In both profiles, Enemy Phase (敌方回合) also controls yellow allied and green neutral turns. The option keeps its name and the help text has been updated.

### Download and upgrade

Back up in-game saves and stop emulation. Under Assets, download the APK for Android 9 or later or the unsigned EXE for Windows x64. Verify it against SHA256SUMS.txt. On Android, upgrade in place without uninstalling. Reinstall your existing profile, cold boot the same image and load an in-game save. Avoid cross-version save states.

### Test coverage

On Mac, we checked both installer cores, both profiles and the packaged assets. The ISO test used an .iso alias of the same GCM. We did not test this release on Windows or Android devices or run gameplay checks with these installers.
