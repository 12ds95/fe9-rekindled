#!/usr/bin/python3
"""Standalone macOS .command for Dolphin's GFEJ01 per-game settings."""

import fcntl
import os
from pathlib import Path
import re
import stat
import tempfile


PRESETS = {
    '1': ('Metal', 'Core', {'GFXBackend': 'Metal'}),
    '2': ('OpenGL', 'Core', {'GFXBackend': 'OGL'}),
    '3': ('单核', 'Core', {'CPUThread': 'False', 'SyncGPU': 'False'}),
    '4': ('双核＋GPU 同步', 'Core', {'CPUThread': 'True', 'SyncGPU': 'True'}),
    '5': ('开启高清纹理', 'Video_Settings', {'HiresTextures': 'True'}),
    '6': ('关闭高清纹理', 'Video_Settings', {'HiresTextures': 'False'}),
}
ENABLED, DISABLED = 'OnFrame_Enabled', 'OnFrame_Disabled'
HEADER = re.compile(r'(?m)^[ \t]*\[([^\]\r\n]+)\][ \t]*(?:[#;][^\r\n]*)?(?:\r?\n|\Z)')
HD_KEYS = '$FE09 - Original UI keys for HD'
INHERIT = '跟随全局'


def setting(key):
    return re.compile(rf'(?im)^([ \t]*{re.escape(key)}[ \t]*=[ \t]*)'
                      r'([^\r\n#;]*?)([ \t]*(?:[#;][^\r\n]*)?\r?)$')


class Profile:
    def __init__(self, data):
        self.data = data
        self.text = data.decode('utf-8')
        self.nl = '\r\n' if '\r\n' in self.text else '\n'
        self.sections = {}
        headers = list(HEADER.finditer(self.text))
        for i, header in enumerate(headers):
            name = header[1].casefold()
            if name in self.sections:
                raise ValueError(f'配置区段重复 [{header[1]}]。')
            end = headers[i + 1].start() if i + 1 < len(headers) else len(self.text)
            self.sections[name] = (header.start(), header.end(), end)
        if 'core' not in self.sections:
            raise ValueError('未找到游戏配置的 [Core] 区段。')

    def section(self, name, full=False):
        span = self.sections.get(name.casefold())
        if not span:
            return ''
        return self.text[span[0 if full else 1]:span[2]]

    def replace(self, changes):
        # Apply edits backwards so offsets into the original file stay valid.
        edits = []
        for name, block in changes.items():
            span = self.sections.get(name.casefold())
            if span:
                edits.append((span[0], span[2], block))
            elif block:
                edits.append((len(self.text), len(self.text), block))
        result = self.text
        for start, end, block in sorted(edits, key=lambda e: e[0], reverse=True):
            if block and start and result[start-1] != '\n':
                block = self.nl + block
            result = result[:start] + block + result[end:]
        return result.encode('utf-8')

    def get(self, section, key):
        fields = setting(key).findall(self.section(section))
        if len(fields) > 1:
            raise ValueError(f'[{section}] 有多个 {key} 设置。')
        return fields[0][1] if fields else INHERIT

    def preset(self, choice):
        _, name, values = PRESETS[choice]
        block = self.section(name, full=True) or f'[{name}]' + self.nl
        for key, value in values.items():
            old = self.get(name, key)
            if old.casefold() == value.casefold():
                continue
            block, count = setting(key).subn(lambda m: m[1] + value + m[3], block)
            if not count:
                if not block.endswith('\n'):
                    block += self.nl
                block += f'{key} = {value}' + self.nl
        result = self.replace({name: block})
        if 'HiresTextures' in values:
            return Profile(result).sync_keys()
        return result

    def sync_keys(self):
        # A translated TPL hashes differently. Keep original keys for 4x PNGs.
        if HD_KEYS not in self.names('OnFrame') or not self.names(ENABLED):
            return self.data
        self.check_switches()
        hd = self.get('Video_Settings', 'HiresTextures').casefold() in ('true', '1')
        changes = {}
        for section in (ENABLED, DISABLED):
            block = self.section(section, full=True)
            if HD_KEYS in self.names(section):
                if hd and section == ENABLED:
                    continue
                changes[section] = ''.join(line for line in block.splitlines(True)
                                           if line.strip() != HD_KEYS)
            elif hd and section == ENABLED:
                changes[section] = block.rstrip('\r\n') + self.nl + HD_KEYS + self.nl
        return self.replace(changes)

    def names(self, section):
        return re.findall(r'(?m)^[ \t]*(\$[^\r\n]+)', self.section(section))

    def check_switches(self):
        definitions = self.names('OnFrame')
        selected = self.names(ENABLED) + self.names(DISABLED)
        if (not definitions or len(set(definitions)) != len(definitions)
                or len(set(selected)) != len(selected) or set(selected) - set(definitions)):
            raise ValueError('OnFrame 补丁定义与开关不匹配，已停止。')
        return definitions

    def disable(self):
        definitions = self.check_switches()
        if not self.names(ENABLED):
            return self.data
        return self.replace({ENABLED: f'[{ENABLED}]' + self.nl,
                             DISABLED: self.nl.join([f'[{DISABLED}]', *definitions, ''])})

    def restore(self, saved):
        self.check_switches()
        saved.check_switches()
        if (self.section('OnFrame').replace('\r\n', '\n') !=
                saved.section('OnFrame').replace('\r\n', '\n')):
            raise ValueError('上次记录的补丁定义与当前版本不同，无法恢复。')
        restored = self.replace({name: saved.section(name, full=True) for name in (ENABLED, DISABLED)})
        return Profile(restored).sync_keys()

    def summary(self):
        def flag(section, key, yes='开', no='关'):
            value = self.get(section, key)
            return {'true': yes, 'false': no, '1': yes, '0': no}.get(value.lower(), value)

        video = 'Video_Settings'
        backend = self.get('Core', 'GFXBackend')
        if backend.upper() == 'OGL':
            backend = 'OpenGL'
        cpu = flag('Core', 'CPUThread', '双核', '单核')
        hd = flag(video, 'HiresTextures')
        if hd == '开':
            load = flag(video, 'CacheHiresTextures', '预加载', '按需加载')
            hd += f'（{load}）'
        resolution = self.get(video, 'InternalResolution')
        if resolution.isdigit():
            resolution = resolution + '×' if int(resolution) else '自动'
        names = self.names('OnFrame')
        version = next((n.split(' - ')[0][1:] for n in names if n.endswith(' - Runtime dispatcher')), '')
        return (f'\n苍炎之轨迹 · GFEJ01   {version}\n'
                f'当前游戏配置\n'
                f'  图形后端    {backend}     内部分辨率 {resolution}\n'
                f'  CPU 模式    {cpu}     GPU 同步 {flag("Core", "SyncGPU")}\n'
                f'  高清纹理    {hd}\n'
                f'  垂直同步    {flag("Video_Hardware", "VSync")}       显示帧率 {flag(video, "ShowFPS")}\n'
                f'  OnFrame     已启用 {len(self.names(ENABLED))} / {len(names)} 组')


def snapshot_path(ini):
    return ini.with_suffix('.OnFrame关闭前.bak')


def previous(ini):
    path = snapshot_path(ini)
    if not path.exists():
        # Read the former desktop launcher's most recent selection, if compatible.
        root = Path.home() / 'Desktop/fe09/runtime/config-backups'
        reports = list(root.glob('onframe-before-all-off-*/**/OnFrame开关记录.md'))
        if not reports:
            raise ValueError('尚无关闭前的 OnFrame 记录。')
        path = max(reports, key=lambda p: p.stat().st_mtime_ns).with_name('GFEJ01.ini')
    return Profile(path.read_bytes())


def atomic_write(path, data, mode, check=None):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.GFEJ01-', delete=False) as out:
        pending = Path(out.name)
        try:
            out.write(data)
            os.fchmod(out.fileno(), mode)
            out.close()
            if check:
                check()
            os.replace(pending, path)
        finally:
            pending.unlink(missing_ok=True)


def save(ini, before, after, disabling=False):
    if before == after:
        return False
    with ini.open('rb') as source:
        fcntl.flock(source, fcntl.LOCK_EX)
        info = os.fstat(source.fileno())

        def unchanged():
            if not os.path.samestat(info, ini.lstat()) or ini.read_bytes() != before:
                raise ValueError('配置已被其他程序修改，请重新选择。')

        unchanged()
        backup = snapshot_path(ini) if disabling else ini.with_suffix('.切换配置前.bak')
        atomic_write(backup, before, 0o600)
        atomic_write(ini, after, stat.S_IMODE(info.st_mode), unchanged)
        if ini.read_bytes() != after:
            raise ValueError(f'写入后校验失败，请查看 {backup}。')
    return True


def menu(ini):
    while True:
        if ini.is_symlink() or not ini.is_file():
            raise ValueError(f'找不到可用的游戏配置 {ini}')
        current = Profile(ini.read_bytes())
        print(current.summary())
        print('\n  1  Metal             2  OpenGL\n'
              '  3  单核              4  双核＋GPU 同步\n'
              '  5  开启高清纹理      6  关闭高清纹理\n'
              '  7  全关 OnFrame      8  恢复上次全关前的开关\n')
        choice = input('输入编号修改，直接回车或 0 退出 > ').strip()
        if choice in ('', '0'):
            return
        if choice in PRESETS:
            changed = current.preset(choice)
        elif choice == '7':
            changed = current.disable()
            if changed != current.data:
                print('将停用宽屏和玩法补丁。使用改版角色或物品的存档请勿在全关时加载。')
                if input('确认全关请输入 7，回车取消 > ').strip() != '7':
                    continue
        elif choice == '8':
            try:
                changed = current.restore(previous(ini))
            except ValueError as error:
                print(error)
                continue
        else:
            print('请输入 1 到 8 的编号。')
            continue
        if save(ini, current.data, changed, disabling=choice == '7'):
            print('已保存并校验。重新启动游戏后生效。')
        else:
            print('已是当前设置，未写入。')


if __name__ == '__main__':
    try:
        menu(Path.home() / 'Library/Application Support/Dolphin/GameSettings/GFEJ01.ini')
    except (EOFError, KeyboardInterrupt):
        print()
    except (OSError, ValueError) as error:
        print(f'操作停止。{error}')
        try:
            input('按回车关闭……')
        except (EOFError, KeyboardInterrupt):
            pass
        raise SystemExit(1)
