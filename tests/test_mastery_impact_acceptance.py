import unittest

from mastery_impact_acceptance import (
    FULL_CRITICAL_EFFECT,
    FULL_RECEIVER,
    MAP_RECEIVER,
    log_receiver_events,
    profile_receiver_events,
    require_receiver_hits,
)


class MasteryImpactAcceptanceTests(unittest.TestCase):
    def test_old_completion_labels_cannot_pass_without_receiver_samples(self):
        for old_summary in ("PLAYBACK [] HUD [(100, 45)] HP [-22] hit-result []",
                            "ROAR_FULL_PASS 60 40 0x8027f65c",
                            "CLIP 150 0000000100000000",
                            "EVENT 201 0x800d0080 0x0"):
            with self.subTest(summary=old_summary):
                lines = ["CASE hawk full False", old_summary, "CASE_END hawk full"]
                with self.assertRaisesRegex(ValueError, "No full receiver dispatch"):
                    require_receiver_hits("full", log_receiver_events(lines, "full", "hawk"), [False])

    def test_normal_and_critical_full_hits_require_the_right_effect_in_order(self):
        normal = (FULL_RECEIVER, 0)
        critical = (FULL_RECEIVER, 1)
        flash = (FULL_CRITICAL_EFFECT, None)
        require_receiver_hits("full", [normal, critical, flash], [False, True])
        for events in ([normal], [normal, critical], [normal, flash, critical],
                       [normal, critical, flash, flash], [critical, flash, normal]):
            with self.subTest(events=events):
                with self.assertRaisesRegex(ValueError, "differs"):
                    require_receiver_hits("full", events, [False, True])

    def test_map_profiles_check_each_result_at_the_actual_dispatch(self):
        rows = [[MAP_RECEIVER, 1, 1, 0x50, 0], [MAP_RECEIVER, 1, 1, 0x51, 0]]
        require_receiver_hits("map", profile_receiver_events(rows), [False, True])
        with self.assertRaisesRegex(ValueError, "differs"):
            require_receiver_hits("map", profile_receiver_events(rows), [False, False])
        with self.assertRaisesRegex(ValueError, "No full receiver dispatch"):
            require_receiver_hits("full", profile_receiver_events(rows), [False, True])

    def test_case_selection_ignores_other_battles_and_rejects_ambiguous_matches(self):
        lines = [
            "CASE hawk map False",
            "EVENT 100 0x80098998 0x1 0x1 result=0x50",
            "CASE hawk full True",
            "EVENT 200 0x80112380 0x1 0x1",
            "EVENT 200 0x801128d0",
        ]
        require_receiver_hits("map", log_receiver_events(lines, "map", "hawk"), [False])
        require_receiver_hits("full", log_receiver_events(lines, "full", "hawk"), [True])
        with self.assertRaisesRegex(ValueError, "More than one matching battle"):
            list(log_receiver_events(lines + lines, "full", "hawk"))
        with self.assertRaisesRegex(ValueError, "Missing map receiver result"):
            list(log_receiver_events(["EVENT 100 0x80098998 0x1 0x1"], "map"))
