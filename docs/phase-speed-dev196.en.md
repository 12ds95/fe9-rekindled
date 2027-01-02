# Phase speed (dev196–dev197)

[简体中文](phase-speed-dev196.md)

In Vanilla+ and Full, open Settings (环境设置). Player Phase (我方回合) and Enemy Phase (敌方回合) appear below Game Speed (游戏速度). You can set each side separately.

**Installer dev198 includes game dev197.** Both profiles use Player Phase for blue units’ turns and Enemy Phase for red, yellow and green turns. The Enemy Phase help text also mentions allied and neutral units. The active phase also controls counterattacks and follow-ups. In the dev196 download, yellow and green turns still follow Game Speed and Battle Animations.

| Option | Effect |
| --- | --- |
| None (无) | Follow Game Speed for movement and Battle Animations for combat. |
| Normal (正常) | Move at normal speed and follow Battle Animations (战斗动画). |
| Fast (快速) | Move faster and follow Battle Animations. |
| Minimal (极简) | Move faster and skip attack motions on the map. Skill notices, hits and HP changes remain visible. |

Set both to None to control movement with Game Speed alone. To speed up enemy movement, choose None for Player Phase and Fast for Enemy Phase. None is the default. Earlier development saves keep their numeric values, so Normal, Fast and Minimal now map to None, Normal and Fast respectively. Manual acceleration still works.

[Version guidance and test coverage](release-0.2-dev196.en.md)
