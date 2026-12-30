# Phase speed (development build dev196)

[简体中文](phase-speed-dev196.md)

In Vanilla+ and Full, open Settings (环境设置). Player Phase (我方回合) and Enemy Phase (敌方回合) appear below Game Speed (游戏速度). You can set each side separately.

| Option | Effect |
| --- | --- |
| None (无) | Follow Game Speed for movement and Battle Animations for combat. |
| Normal (正常) | Move at normal speed and follow Battle Animations (战斗动画). |
| Fast (快速) | Move faster and follow Battle Animations. |
| Minimal (极简) | Move faster and skip attack motions on the map. Skill notices, hits and HP changes remain visible. |

Set both to None to control movement with Game Speed alone. To speed up only enemy movement, choose None for Player Phase and Fast for Enemy Phase. None is the default. Earlier development saves keep their numeric values, so Normal, Fast and Minimal now map to None, Normal and Fast respectively. Manual acceleration still works.

This branch contains development source. Both editions were built locally and passed instruction tests. In-game menu and movement checks used Dolphin on Mac and the development repository’s Full build. The installer, Windows and Android were not retested. The published dev190 does not include this feature. We still recommend dev175 for general use.
