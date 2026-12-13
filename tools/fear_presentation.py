"""Battle-opening presentation of the native GFEJ01 Horror aura."""

import struct

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FLAG = 0x80003AFC
BOSS_FLAG, BOSS_OWNER = 0x800050FC, 0x817D3280
BOSS_CHAPTER, BOSS_PERSON_IDS, BOSS_PENALTY = 31, (46, 281), 2
BASE, END = 0x817D3440, 0x817D4440
STATE = 0x817D4000
WAIT_SCRIPT, SOUND, SCALE = BASE + 0xB0, BASE + 0xC0, BASE + 0xD8
SOUND_KEY = b"SFX_EVT_MAGIC_SPELL1\0"
CAMERA = 0x817D3E40
SOURCE_LEFT, SOURCE_RIGHT = 12, 16
EFFECT, FRAME_BUDGET = 20, 28
CAMERA_SAVED, CAMERA_VECTOR, SOUND_PENDING = 32, 36, 64
TILE_CENTER, TILE_ALPHA = 72, 76
MIST_LAYERED = -0x120  # Render-synchronous flag in the reserved word before STATE.
NATIVE_EFFECT_SCRIPT = 0x802804E8
GAME = 0x8032E788
EFFECT_TIMEOUT = 150
DISPATCH, AURA = 0x800279D4, 0x801A5F44
MAP_START, FULL_START = 0x800279E0, 0x800279F0
MAP_BATTLE, FULL_BATTLE = 0x80097000, 0x800D31D0
MAP_OPEN, MAP_INIT = 0x80284798, 0x80098484
EFFECT_SCALE = 0x80052800
MESH_DRAW, GX_DRAW_LIST = 0x8006B8E8, 0x8021F21C
MIST_LAYER_SITE, MIST_LAYER = 0x800659AC, 0x817D2DC0
MIST_BLEND, MIST_BLEND_END = 0x817D2F40, 0x817D3040
TILE_BOUNDS = 0x817D3EA0
YME_MIST_DRAW, GX_ALPHA_COMPARE = 0x8006BCEC, 0x8021E610
YME_OPAQUE_QUEUE, YME_CUTOUT_QUEUE, YME_TRANSLUCENT_QUEUE = 0x11C, 0x130, 0x144
MAP_UNIT_STRIDE = 0x280
UNIT_MODELS = 0x802AF600
UNIT_MODEL_END = UNIT_MODELS + 0x9F * MAP_UNIT_STRIDE
MAP = 0x802C8618
TILE_GATE, TILE_TEV, TILE_DRAW = 0x80049118, 0x800491C0, 0x800492D8
UNIT_STRIDE = 0x2E0
ORIGINAL = 0x280
SKILL = 59
EQ, NE, LT = 0x41820000, 0x40820000, 0x41800000


def build(enqueue, enqueue_highlight, draw, notice_buffer, hud_flag, *, native_only=False):
    from combat_skill_hud import CURRENT, LANES, MAP_PARENT, NOTICE_PROC, OWNER, PARTICIPANTS, TIMER
    from fear_effect_assets import BOSS_KEY_ADDRESS, KEY_ADDRESS

    c = PPC(BASE + 0x100, BASE + 0x680)
    hooks, preimages = {}, {}

    def hook(site, word, *, linked=False):
        assert rom.u32(site) == word, (hex(site), hex(rom.u32(site)), hex(word))
        hooks[site] = branch(site, c.pc, linked)
        preimages[site] = word

    def flag():
        c.load_address(12, FLAG)
        c.lwz(12, 12, 0)
        c.cmp(12, 1)

    hook(AURA, 0x901C0000)
    c.e(preimages[AURA])
    if not native_only:
        c.mr(3, 26)
        c.call(BOSS_OWNER)
        c.cmp(3, 0)
        c.j(EQ, "record_aura")
        # Native checks for skill, hostility and radius have already succeeded.
        # The original code applies its normal crit penalty following this hook.
        for output in (28, 30):
            c.lwz(11, output, 0)
            c.addi(11, 11, -BOSS_PENALTY)
            c.stw(11, output, 0)
        c.label("record_aura")
    c.load_address(12, STATE)
    c.lwz(11, 12, 0)
    c.cmpw(11, 27)
    c.j(NE, "ordinary_aura")
    # Prefer a combatant when multiple units apply the same aura.
    c.lwz(10, 12, 4)
    c.cmpw(10, 26)
    c.j(EQ, "remember")
    c.lwz(9, 12, 8)
    c.cmp(9, 0)
    c.j(NE, "ordinary_aura")
    c.label("remember")
    c.stw(26, 12, 8)
    c.label("ordinary_aura")
    c.tail(AURA + 4)

    hook(DISPATCH, 0x80850CAC)
    c.load_address(12, STATE)
    c.li(0, 0)
    for offset in (SOURCE_LEFT, SOURCE_RIGHT, EFFECT, FRAME_BUDGET, CAMERA_SAVED, SOUND_PENDING):
        c.stw(0, 12, offset)
    flag()
    c.j(NE, "ordinary_dispatch")
    c.lwz(0, 5, ORIGINAL)
    c.cmp(0, 0)
    c.j(EQ, "ordinary_dispatch")
    c.lwz(0, 5, UNIT_STRIDE + ORIGINAL)
    c.cmp(0, 0)
    c.j(EQ, "ordinary_dispatch")
    c.enter(29, 48)
    c.stw(3, 1, 8)
    c.mr(31, 5)
    c.load_address(30, STATE)
    c.li(29, 0)
    c.label("side")
    c.d(7, 4, 29, UNIT_STRIDE)
    c.add(3, 31, 4)
    c.stw(3, 30, 0)
    c.d(26, 29, 4, 1)
    c.d(7, 4, 4, UNIT_STRIDE)
    c.add(4, 31, 4)
    c.lwz(4, 4, ORIGINAL)
    c.stw(4, 30, 4)
    c.li(0, 0)
    c.stw(0, 30, 8)
    # Reuse the native aura query with disposable outputs. Its skill, faction
    # and radius checks are also used by forecast and the actual battle.
    for register, offset in ((4, 12), (5, 16), (6, 20)):
        c.addi(register, 1, offset)
    c.call(0x801A5E68)
    c.lwz(0, 30, 8)
    c.slwi(4, 29, 2)
    c.add(4, 30, 4)
    c.stw(0, 4, SOURCE_LEFT)
    c.addi(29, 29, 1)
    c.cmp(29, 2)
    c.j(LT, "side")
    c.li(0, 0)
    c.stw(0, 30, 0)
    c.lwz(3, 1, 8)
    c.mr(5, 31)
    c.leave(29, 48, returns=False)
    c.label("ordinary_dispatch")
    c.e(preimages[DISPATCH])
    c.tail(DISPATCH + 4)

    hook(FULL_START, branch(FULL_START, FULL_BATTLE, True), linked=True)
    c.load_address(12, STATE)
    c.lwz(10, 12, SOURCE_LEFT)
    c.lwz(11, 12, SOURCE_RIGHT)
    c.x(444, 10, 10, 11, True)
    c.j(EQ, "launch_full")
    c.enter(30)
    c.mr(30, 3)
    c.mr(4, 3)
    c.load_address(3, WAIT_SCRIPT)
    c.call(0x8000CA70)
    c.cmp(3, 0)
    c.j(EQ, "no_child")
    c.load_address(31, FULL_BATTLE)
    c.stw(31, 3, 0x30)  # Keep the continuation on its owning process.
    c.mr(4, 3)
    c.load_address(3, 0)
    draw_address = c.pc - 8
    c.call(0x800584C8)  # Native map HUD draw callback, owned by the prelude.
    c.leave(30)
    c.label("no_child")
    c.mr(3, 30)
    c.leave(30, returns=False)
    c.label("launch_full")
    c.tail(FULL_BATTLE)

    # Start the native simplified-battle HP windows before pausing its attacks.
    assert rom.u32(MAP_OPEN) == MAP_INIT
    hooks[MAP_OPEN], preimages[MAP_OPEN] = c.pc, MAP_INIT
    c.enter(31)
    c.mr(31, 3)
    c.call(MAP_INIT)
    c.load_address(12, STATE)
    c.lwz(10, 12, SOURCE_LEFT)
    c.lwz(11, 12, SOURCE_RIGHT)
    c.x(444, 10, 10, 11, True)
    c.j(EQ, "map_init_done")
    c.load_address(3, WAIT_SCRIPT)
    c.mr(4, 31)
    c.call(0x8000CA70)
    c.cmp(3, 0)
    c.j(EQ, "map_init_done")
    c.li(0, 0)
    c.stw(0, 3, 0x30)  # The simplified battle has already been launched.
    c.label("map_init_done")
    c.leave(31)

    c.label("map_tick")
    c.enter(31)
    c.mr(31, 3)
    c.jmp("tick", link=True)
    c.cmp(3, 0)
    c.j(NE, "map_tick_done")
    c.lwz(12, 31, 0x30)
    c.cmp(12, 0)
    c.j(EQ, "end_wait")
    c.lwz(3, 31, 0x18)
    c.e(0x7D8903A6)  # mtctr r12
    c.e(0x4E800421)  # bctrl
    c.label("end_wait")
    c.mr(3, 31)
    c.call(0x8000C158)
    c.label("map_tick_done")
    c.leave(31)

    c.label("map_draw")
    c.load_address(12, STATE)
    c.lwz(11, 12, EFFECT)
    c.cmp(11, 0)
    c.j(EQ, "draw_done")
    c.lwz(11, 12, FRAME_BUDGET)
    c.cmp(11, 16)
    c.j(LT, "draw_done")
    c.mr(4, 3)
    c.load_address(3, notice_buffer)
    c.lwz(3, 3, NOTICE_PROC)
    c.cmp(3, 0)
    c.j(EQ, "draw_done")
    c.lwz(11, 3, OWNER)
    c.cmpw(11, 4)
    c.j(NE, "draw_done")
    # The prelude's lifetime owns this notice, independent of renderer cadence.
    c.lbz(11, 3, LANES + CURRENT)
    c.cmp(11, SKILL)
    c.j(NE, "draw_pending")
    c.li(0, 2)
    c.stb(0, 3, LANES + TIMER)
    c.label("draw_pending")
    c.load_address(12, SCALE)
    c.d(48, 1, 12, 8)
    c.d(48, 2, 12, 12)
    c.li(4, 0)
    c.tail(draw)
    c.label("draw_done")
    c.e(0x4E800020)

    c.label("tick")
    c.enter(26, 48)
    c.mr(26, 3)
    c.load_address(27, STATE)
    c.lwz(3, 27, EFFECT)
    c.cmp(3, 0)
    c.j(EQ, "choose_source")
    c.lwz(11, 3, 0)
    c.load_address(12, NATIVE_EFFECT_SCRIPT)
    c.cmpw(11, 12)
    c.j(NE, "effect_ended")
    c.lwz(11, 27, FRAME_BUDGET)
    c.addi(11, 11, -1)
    c.stw(11, 27, FRAME_BUDGET)
    c.cmp(11, 0)
    c.j(NE, "effect_sound")
    c.call(0x8000C158)  # A failed resource load must release the battle.
    c.label("effect_ended")
    c.li(0, 0)
    c.stw(0, 27, EFFECT)

    c.jmp("choose_source")
    c.label("effect_sound")
    c.lwz(0, 27, SOUND_PENDING)
    c.cmp(0, 0)
    c.j(EQ, "keep_waiting")
    c.lwz(11, 3, 0x30)
    c.cmp(11, 0)
    c.j(EQ, "keep_waiting")
    c.lwz(11, 11, 0x5C)
    c.cmp(11, 0)
    c.j(EQ, "keep_waiting")
    c.li(0, 0)
    c.stw(0, 27, SOUND_PENDING)
    c.load_address(3, SOUND)
    c.li(4, 82)
    c.call(0x80144F04)
    c.jmp("keep_waiting")

    c.label("choose_source")
    c.li(29, 0)
    c.lwz(31, 27, SOURCE_LEFT)
    c.cmp(31, 0)
    c.j(NE, "take_source")
    c.li(29, 1)
    c.lwz(31, 27, SOURCE_RIGHT)
    c.cmp(31, 0)
    c.j(EQ, "restore_camera")
    c.label("take_source")
    c.slwi(30, 29, 2)
    c.add(30, 27, 30)
    c.li(0, 0)
    c.stw(0, 30, SOURCE_LEFT)
    c.li(0, EFFECT_TIMEOUT)
    c.stw(0, 27, FRAME_BUDGET)
    c.li(0, 1)
    c.stw(0, 27, SOUND_PENDING)
    c.lhz(0, 31, 0x19E)
    c.stw(0, 27, TILE_CENTER)
    c.mr(3, 31)
    c.call(CAMERA)
    c.load_address(12, hud_flag)
    c.lwz(12, 12, 0)
    c.cmp(12, 1)
    c.j(NE, "spawn")
    c.lwz(0, 26, 0x30)
    c.cmp(0, 0)
    c.j(EQ, "map_notice")
    c.li(3, SKILL)
    c.load_address(4, WAIT_SCRIPT)
    c.call(enqueue)
    c.jmp("spawn")
    c.label("map_notice")
    # Prefer the aura holder's HP lane. A third unit has no HP window, so
    # use the affected combatant's lane for that case.
    c.d(26, 29, 30, 1)  # xori r30,r29,1
    c.d(7, 0, 30, UNIT_STRIDE)
    c.load_address(4, PARTICIPANTS)
    c.add(4, 4, 0)
    c.lwz(4, 4, ORIGINAL)
    c.cmpw(4, 31)
    c.j(EQ, "map_notice_side")
    c.mr(30, 29)
    c.label("map_notice_side")
    c.slwi(3, 30, 7)
    c.addi(3, 3, SKILL)
    c.load_address(4, MAP_PARENT)
    c.call(enqueue_highlight)
    c.label("spawn")
    if not native_only:
        c.mr(3, 31)
        c.call(BOSS_OWNER)
        c.cmp(3, 0)
        c.j(NE, "effect_key")
    c.load_address(3, KEY_ADDRESS)
    c.label("effect_key")
    c.mr(4, 26)
    c.call(0x80052EEC)
    c.cmp(3, 0)
    c.j(EQ, "choose_source")
    c.stw(3, 27, EFFECT)
    c.mr(4, 31)
    c.call(0x80052988)
    c.lwz(3, 27, EFFECT)
    c.call(0x80052328)
    c.jmp("keep_waiting")

    c.label("keep_waiting")
    c.li(3, 1)
    c.jmp("tick_done")

    c.label("restore_camera")
    c.lwz(3, 27, CAMERA_SAVED)
    c.cmp(3, 0)
    c.j(EQ, "tick_done")
    c.li(0, 0)
    c.stw(0, 27, CAMERA_SAVED)
    c.addi(4, 27, CAMERA_VECTOR)
    for offset in range(0, 7 * 4, 4):
        c.lwz(0, 4, offset)
        c.stw(0, 3, 0x524 + offset)
    c.li(3, 1)  # Redraw the map with the restored camera before battle launch.
    c.label("tick_done")
    c.leave(26, 48)

    hook(EFFECT_SCALE, branch(EFFECT_SCALE, 0x801FCF18, True), linked=True)
    c.load_address(12, STATE)
    c.lwz(11, 12, EFFECT)
    c.cmpw(11, 30)  # Native renderer's current effect.
    c.j(NE, "scale_native")
    c.load_address(12, SCALE)
    c.d(48, 0, 12, 0)
    c.e(0xEC210032)  # fmuls f1,f1,f0
    c.e(0xEC630032)  # fmuls f3,f3,f0
    c.d(48, 0, 12, 4)
    c.e(0xEC420032)  # fmuls f2,f2,f0
    c.label("scale_native")
    c.tail(0x801FCF18)

    data = {STATE + i: 0 for i in range(0, TILE_ALPHA + 4, 4)}
    data[STATE + MIST_LAYERED] = 0
    data.update(
        dict(zip(range(WAIT_SCRIPT, WAIT_SCRIPT + 16, 4), (0x100A, 0x201A, c.labels["map_tick"], 0)))
    )
    raw_sound = SOUND_KEY.ljust(SCALE - SOUND, b"\0")
    data.update({SOUND + 4 * i: w for i, (w,) in enumerate(struct.iter_unpack(">I", raw_sound))})
    data.update(
        {
            SCALE + 4 * i: w
            for i, (w,) in enumerate(struct.iter_unpack(">I", struct.pack(">4f", 2.35, 0.085, 304, 84)))
        }
    )
    preimages[MESH_DRAW] = branch(MESH_DRAW, GX_DRAW_LIST, True)
    assert rom.u32(MESH_DRAW) == preimages[MESH_DRAW]
    hooks[MESH_DRAW] = branch(MESH_DRAW, MIST_BLEND, True)
    preimages[MIST_LAYER_SITE] = 0x38000001
    assert rom.u32(MIST_LAYER_SITE) == preimages[MIST_LAYER_SITE]
    hooks[MIST_LAYER_SITE] = branch(MIST_LAYER_SITE, MIST_LAYER, True)
    draw_callback = c.labels["map_draw"]
    c.words[draw_address] |= draw_callback >> 16
    c.words[draw_address + 4] |= draw_callback & 0xFFFF
    tiles, tile_hooks, tile_preimages = tile_shade_code()
    hooks.update(tile_hooks)
    preimages.update(tile_preimages)
    if native_only:
        from fear_effect_assets import SOURCE, source_layout
        source_layout()
        key = SOURCE.encode("ascii").ljust(16, b"\0")
        data.update({KEY_ADDRESS + i: int.from_bytes(key[i:i+4], "big") for i in range(0, 16, 4)})
    return (
        {
            **data,
            **c.finish(),
            **camera_code(),
            **mist_layer_code(),
            **mist_blend_code(),
            **tiles,
            **({} if native_only else boss_owner_code(BOSS_KEY_ADDRESS)),
        },
        hooks,
        preimages,
    )


def boss_owner_code(key):
    c = PPC(BOSS_OWNER, BASE)
    c.load_address(11, BOSS_FLAG)
    c.lwz(11, 11, 0)
    c.cmp(11, 1)
    c.j(NE, "ordinary")
    c.load_address(11, GAME)
    c.lbz(11, 11, 0x10)
    c.cmp(11, BOSS_CHAPTER)
    c.j(NE, "ordinary")
    c.lwz(11, 3, 0x188)
    c.cmp(11, 0)
    c.j(EQ, "ordinary")
    c.lhz(11, 11, 0x18)
    c.cmp(11, BOSS_PERSON_IDS[0])
    c.j(EQ, "boss")
    c.cmp(11, BOSS_PERSON_IDS[1])
    c.j(NE, "ordinary")
    c.label("boss")
    c.load_address(3, key)
    c.e(0x4E800020)
    c.label("ordinary")
    c.li(3, 0)
    c.e(0x4E800020)
    return c.finish()


def mist_layer_code():
    # The map renders opaque terrain before the cutout pass holding the unit
    # bodies. Pull the native Fear model out of the later translucent queue.
    c = PPC(MIST_LAYER, MIST_BLEND)
    c.load_address(12, STATE)
    c.lwz(12, 12, EFFECT)
    c.cmp(12, 0)
    c.j(EQ, "done")
    c.load_address(10, NATIVE_EFFECT_SCRIPT)
    c.lwz(11, 12, 0)
    c.cmpw(10, 11)
    c.j(NE, "done")
    c.lwz(12, 12, 0x30)
    c.cmp(12, 0)
    c.j(EQ, "done")
    c.lwz(12, 12, 0x5C)
    c.cmp(12, 0)
    c.j(EQ, "done")

    # Some scenes can submit units to the opaque pass. Retain the native
    # depth-tested composition there, since those bodies already drew.
    c.addi(3, 31, YME_OPAQUE_QUEUE)
    c.addi(4, 31, YME_CUTOUT_QUEUE)
    c.load_address(8, UNIT_MODELS)
    c.load_address(9, UNIT_MODEL_END)
    c.li(10, MAP_UNIT_STRIDE)
    c.label("opaque_head")
    c.lwz(5, 3, 0)
    c.label("opaque_next")
    c.cmp(5, 0)
    c.j(EQ, "advance_opaque")
    c.lwz(6, 5, 0xC)
    c.cmpw(6, 8, unsigned=True)
    c.j(LT, "opaque_link")
    c.cmpw(6, 9, unsigned=True)
    c.j(0x40800000, "opaque_link")  # bge
    c.sub(6, 6, 8)
    c.x(459, 7, 6, 10)  # divwu r7,r6,r10
    c.x(235, 7, 7, 10)  # mullw r7,r7,r10
    c.cmpw(6, 7)
    c.j(EQ, "done")
    c.label("opaque_link")
    c.lwz(5, 5, 0)
    c.jmp("opaque_next")
    c.label("advance_opaque")
    c.addi(3, 3, 4)
    c.cmpw(3, 4)
    c.j(NE, "opaque_head")

    c.addi(3, 31, YME_TRANSLUCENT_QUEUE)
    c.addi(4, 31, YME_TRANSLUCENT_QUEUE + 5 * 4)
    c.load_address(8, YME_MIST_DRAW)
    c.label("try_head")
    c.mr(5, 3)
    c.label("try_node")
    c.lwz(6, 5, 0)
    c.cmp(6, 0)
    c.j(EQ, "advance_head")
    c.lwz(7, 6, 0xC)
    c.cmpw(7, 12)
    c.j(NE, "next_node")
    c.lwz(7, 6, 8)
    c.cmpw(7, 8)
    c.j(EQ, "draw")
    c.label("next_node")
    c.mr(5, 6)
    c.jmp("try_node")
    c.label("advance_head")
    c.addi(3, 3, 4)
    c.cmpw(3, 4)
    c.j(NE, "try_head")
    c.jmp("done")

    c.label("draw")
    c.lwz(7, 6, 0)
    c.stw(7, 5, 0)
    c.enter(30, 32)
    c.mr(30, 12)
    c.load_address(31, STATE)
    c.li(0, 1)
    c.stw(0, 31, MIST_LAYERED)
    c.li(0, 2)
    c.stb(0, 13, -0x7FD0)  # Preserve translucent material setup for this model.
    for reg, value in ((3, 4), (4, 0), (5, 1), (6, 0), (7, 0)):
        c.li(reg, value)
    c.call(GX_ALPHA_COMPARE)
    c.mr(3, 30)
    c.call(YME_MIST_DRAW)
    c.li(0, 0)
    c.stw(0, 31, MIST_LAYERED)
    c.leave(30, 32, returns=False)
    c.label("done")
    c.li(0, 1)  # The unchanged cutout setup resets the GX state and stage.
    c.e(0x4E800020)
    return c.finish()


def mist_blend_code():
    c = PPC(MIST_BLEND, MIST_BLEND_END)
    c.load_address(9, STATE)
    c.lwz(12, 9, EFFECT)
    c.cmp(12, 0)
    c.j(EQ, "native")
    c.load_address(10, NATIVE_EFFECT_SCRIPT)
    c.lwz(11, 12, 0)
    c.cmpw(10, 11)
    c.j(NE, "native")
    c.lwz(12, 12, 0x30)
    c.cmp(12, 0)
    c.j(EQ, "native")
    c.lwz(12, 12, 0x5C)
    c.cmpw(12, 23)  # YME renderer's current model.
    c.j(NE, "native")

    c.enter(30, 32)
    c.lwz(12, 2, -0x4D88)  # GX cached state.
    c.lwz(31, 12, 0x1D0)
    c.li(30, 0)
    c.lwz(0, 9, MIST_LAYERED)
    c.cmp(0, 0)
    c.j(EQ, "blend")
    # Only the earlier draw bypasses scenery depth. Keep the original
    # depth buffer so subsequent unit draws still pass their native test.
    c.lwz(30, 12, 0x1D8)
    c.e(0x57CB0034)  # rlwinm r11,r30,0,0,26, clear Z test and writes.
    c.d(15, 12, 0, -0x33FF)
    c.li(0, 0x61)
    c.stb(0, 12, -0x8000)
    c.stw(11, 12, -0x8000)
    c.label("blend")
    # Replace blend enable, logic, source, destination and subtract.
    # Keep color/alpha writes and dithering as configured by the material.
    c.e(0x57EB001E)  # rlwinm r11,r31,0,0,15
    c.e(0x53EB06FA)  # rlwimi r11,r31,0,27,29
    c.d(24, 11, 11, 0x04A1)  # Source alpha, inverse source alpha.
    c.d(15, 12, 0, -0x33FF)
    c.li(0, 0x61)
    c.stb(0, 12, -0x8000)
    c.stw(11, 12, -0x8000)
    c.call(GX_DRAW_LIST)
    c.d(15, 12, 0, -0x33FF)
    c.li(0, 0x61)
    c.stb(0, 12, -0x8000)
    c.stw(31, 12, -0x8000)
    c.cmp(30, 0)
    c.j(EQ, "restore_done")
    c.stb(0, 12, -0x8000)
    c.stw(30, 12, -0x8000)
    c.label("restore_done")
    c.leave(30, 32)
    c.label("native")
    c.tail(GX_DRAW_LIST)
    return c.finish()


def tile_shade_code():
    """Draw through the native tile mesh without changing the board's range data."""
    tev_op = 0x8021E184
    hooks, preimages = {}, {}

    def hook(site, native, linked=False):
        assert rom.u32(site) == native
        hooks[site] = branch(site, c.pc, linked)
        preimages[site] = native

    c = PPC(0x817D3F60, STATE)
    hook(TILE_GATE, 0x41820360)
    c.load_address(12, STATE)
    c.li(11, 0)
    c.stw(11, 12, TILE_ALPHA)
    c.lwz(11, 12, EFFECT)
    c.cmp(11, 0)
    c.j(EQ, "ordinary_gate")
    c.load_address(10, NATIVE_EFFECT_SCRIPT)
    c.lwz(9, 11, 0)
    c.cmpw(10, 9)
    c.j(NE, "ordinary_gate")
    c.lwz(11, 11, 0x30)
    c.cmp(11, 0)
    c.j(EQ, "ordinary_gate")
    c.lwz(11, 11, 0x5C)
    c.cmp(11, 0)
    c.j(EQ, "ordinary_gate")
    c.lbz(11, 11, 0x0B)  # Match the effect model's opacity.
    # The stock YME clip can fade internally while its object alpha stays
    # opaque. Feather the tile layer at both ends of the blocking intro.
    c.lwz(9, 12, FRAME_BUDGET)
    c.d(8, 10, 9, EFFECT_TIMEOUT)  # subfic r10,r9,EFFECT_TIMEOUT
    c.cmpw(9, 10)
    c.j(LT, "fade_limit")
    c.mr(9, 10)
    c.label("fade_limit")
    c.slwi(9, 9, 4)
    c.cmpw(11, 9)
    c.j(LT, "alpha_ready")
    c.mr(11, 9)
    c.label("alpha_ready")
    c.cmp(11, 0)
    c.j(EQ, "ordinary_gate")
    c.stw(11, 12, TILE_ALPHA)
    c.tail(0x80049128)
    c.label("ordinary_gate")
    c.cmp(0, 0)  # Native condition was set by clrlwi. r0,r3,24.
    c.j(EQ, "skip")
    c.tail(TILE_GATE + 4)
    c.label("skip")
    c.tail(0x80049478)

    words = c.finish()

    c = PPC(STATE + TILE_ALPHA + 4, 0x817D4100)
    hook(TILE_DRAW, 0xA063218E)
    c.load_address(12, STATE)
    c.lwz(11, 12, TILE_ALPHA)
    c.cmp(11, 0)
    c.j(EQ, "tile_native")
    c.tail(TILE_BOUNDS)
    c.label("in_bounds")
    inside_map = c.pc
    # The render loop includes a border outside the playable map rectangle.
    for register, offset, target in ((27, TILE_CENTER + 2, 9), (28, TILE_CENTER + 3, 10)):
        c.lbz(target, 12, offset)
        c.sub(target, register, target)
        c.e(0x7C000670 | target << 21 | 8 << 16 | 31 << 11)  # srawi r8, delta, 31
        c.x(316, target, target, 8)
        c.sub(target, target, 8)
    c.add(9, 9, 10)
    c.cmp(9, 4)
    c.j(LT, "inside")
    c.tail(0x80049424)
    c.label("inside")
    c.d(8, 9, 9, 4)  # subfic r9,r9,4
    c.x(235, 11, 11, 9)  # mullw
    c.srwi(11, 11, 3)  # Max alpha 127, scaled by distance.
    c.load_address(0, 0x110D2400)
    c.x(444, 11, 11, 0)
    c.stw(11, 1, 8)
    c.li(3, 4)  # GX_COLOR0A0
    c.addi(4, 1, 8)
    c.call(0x8021CA00)
    c.tail(0x800492F8)
    c.label("tile_native")
    c.e(preimages[TILE_DRAW])
    c.tail(TILE_DRAW + 4)

    hook(TILE_TEV, branch(TILE_TEV, tev_op, True), True)
    c.load_address(12, STATE)
    c.lwz(12, 12, TILE_ALPHA)
    c.cmp(12, 0)
    c.j(EQ, "tev_native")
    c.li(4, 4)  # GX_PASSCLR supplies the tile's constant color and alpha.
    c.label("tev_native")
    c.tail(tev_op)
    words.update(c.finish())

    c = PPC(TILE_BOUNDS, TILE_BOUNDS + 0x40)
    c.load_address(8, MAP)
    for axis, register in enumerate((27, 28)):
        for offset, outside in ((8, LT), (10, 0x41810000)):
            c.lbz(9, 8, offset + axis)
            c.cmpw(register, 9)
            c.j(outside, "outside")
    c.tail(inside_map)
    c.label("outside")
    c.tail(0x80049424)
    words.update(c.finish())
    return words, hooks, preimages


def camera_code():
    # Follow the same native unit focus as map command transitions.
    c = PPC(CAMERA, CAMERA + 0xC0)
    c.mr(4, 3)
    c.load_address(3, GAME)
    c.load_address(12, STATE)
    c.lwz(0, 12, CAMERA_SAVED)
    c.cmp(0, 0)
    c.j(NE, "map_aim")
    c.stw(3, 12, CAMERA_SAVED)
    for offset in range(0, 7 * 4, 4):
        c.lwz(0, 3, 0x524 + offset)
        c.stw(0, 12, CAMERA_VECTOR + offset)
    c.label("map_aim")
    c.tail(0x8014A514)
    return c.finish()
