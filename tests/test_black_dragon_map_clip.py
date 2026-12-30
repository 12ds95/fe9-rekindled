import unittest

import black_dragon_map_lab as pose
from laguz_transform_lab import rom
from test_phase1 import machine, p, reg, word


class BlackDragonMapClip(unittest.TestCase):
    def test_map_clip_is_scoped_to_black_dragon_casts_and_the_unit_renderer(self):
        u = machine()
        entry, unit, job, clip, original_name = (
            0x817D2430, 0x80500000, 0x80501000, 0x80502000, 0x80503000)
        words, hooks = pose.build(entry, clip)
        for address, value in (words | {site: values[1] for site, values in hooks.items()}).items():
            word(u, address, value)
        word(u, unit + 0x18C, job)
        direct_parent = 0x81700044
        routes = ((pose.BLEND_SITE, 28, pose.BLEND_LOADER, True),
                  (pose.DIRECT_SITE, 30, pose.DIRECT_LOADER, True),
                  (pose.DIRECT_SITE, 30, pose.DIRECT_LOADER, False))
        for site, unit_reg, default, unit_call in routes:
            for job_id, action in ((93, 12), (93, 13), (93, 6), (94, 12)):
                with self.subTest(site=hex(site), unit_call=unit_call, job=job_id, action=action):
                    result = clip if unit_call and job_id == 93 and action in (12, 13) else original_name
                    word(u, direct_parent, pose.DIRECT_UNIT_RETURN if unit_call else 0)
                    u.mem_write(job + 0x38, job_id.to_bytes(2, 'big'))
                    u.reg_write(reg(unit_reg), unit + (0x1C if site == pose.DIRECT_SITE else 0))
                    u.reg_write(reg(31), 0)
                    u.reg_write(reg(29), action)
                    u.reg_write(reg(3), original_name)
                    until = default if result == original_name else site + 4
                    u.emu_start(site, until, count=40)
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), until)
                    self.assertEqual(u.reg_read(reg(3)), result)

    def test_direct_playback_uses_model_owner_when_previous_clip_is_not_a_unit(self):
        u = machine()
        unit, job, old_clip, name = 0x802AF5E4, 0x80501000, 0x80502000, 0x80503000
        normal, critical = 0x817A1000, 0x817A3200
        words, hooks = pose.build(0x817A0580, normal, critical_clip=critical)
        for address, value in words.items():
            word(u, address, value)
        # Run the native instructions which overwrite r31 and set r30 before
        # the call. A test starting with a unit in r31 misses the chapter 8 crash.
        start = 0x8005E890
        for pc in range(start, pose.DIRECT_SITE, 4):
            word(u, pc, rom.u32(pc))
        word(u, pose.DIRECT_SITE, hooks[pose.DIRECT_SITE][1])
        word(u, unit + 0x18C, job)
        word(u, old_clip + 0x18C, 5)
        for previous in (0, old_clip):
            for job_id, action, result in ((1, 12, name), (1, 13, name),
                                           (93, 12, normal), (93, 13, critical),
                                           (93, 6, name)):
                with self.subTest(previous=previous, job=job_id, action=action):
                    word(u, 0x81700044, pose.DIRECT_UNIT_RETURN)
                    word(u, unit + 0x1C + 0x44, previous)
                    u.mem_write(job + 0x38, job_id.to_bytes(2, 'big'))
                    u.reg_write(reg(3), unit + 0x1C)
                    u.reg_write(reg(4), name)
                    u.reg_write(reg(29), action)
                    until = pose.DIRECT_LOADER if result == name else pose.DIRECT_SITE + 4
                    u.emu_start(start, until, count=50)
                    self.assertEqual(u.reg_read(p.UC_PPC_REG_PC), until)
                    self.assertEqual(u.reg_read(reg(31)), previous)
                    self.assertEqual(u.reg_read(reg(3)), result)
