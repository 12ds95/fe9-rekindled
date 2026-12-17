import contextlib
import io
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import fe09_settings as ui


BASE = (b'[Core]\nGFXBackend = Metal\nCPUThread = True\nSyncGPU = True\n'
        b'[Video_Settings]\n HiresTextures=True  ; keep\nCacheHiresTextures = False\n'
        b'InternalResolution = 3\n[OnFrame]\n$A\n0x1:byte:0x00\n$B\n0x2:byte:0x00\n'
        b'[OnFrame_Enabled]\n$B\n[Other]\nHiresTextures = True\n')


class DesktopSettings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.ini = self.home / 'GFEJ01.ini'
        self.ini.write_bytes(BASE)
        self.ini.chmod(0o640)

    def interact(self, keys):
        output = io.StringIO()
        with patch.object(Path, 'home', return_value=self.home), \
                patch('sys.stdin', io.StringIO(keys)), contextlib.redirect_stdout(output):
            ui.menu(self.ini)
        return output.getvalue()

    def test_display_before_choice_and_cancel(self):
        inode = self.ini.stat().st_ino
        output = self.interact('q\n7\n\n5\n\n')
        for text in ('Metal', '双核', '3×', '按需加载', '1 / 2'):
            self.assertLess(output.index(text), output.index('输入编号'))
        self.assertEqual(self.ini.stat().st_ino, inode)
        self.assertEqual(list(self.home.iterdir()), [self.ini])

    def test_hd_only_and_crlf(self):
        original = BASE.replace(b'\n', b'\r\n')
        self.ini.write_bytes(original)
        output = self.interact('6\n0\n')
        self.assertIn('高清纹理    关', output)
        self.assertEqual(self.ini.read_bytes(), original.replace(b'=True', b'=False'))
        self.assertEqual(stat.S_IMODE(self.ini.stat().st_mode), 0o640)
        self.assertEqual(next(self.home.glob('*.bak')).read_bytes(), original)
        self.interact('5\n\n')
        self.assertEqual(self.ini.read_bytes(), original)

    def test_presets(self):
        self.interact('2\n3\n\n')
        self.assertEqual(self.ini.read_bytes(), BASE.replace(b'Metal', b'OGL')
                         .replace(b'CPUThread = True', b'CPUThread = False')
                         .replace(b'SyncGPU = True', b'SyncGPU = False'))
        self.interact('1\n4\n\n')
        self.assertEqual(self.ini.read_bytes(), BASE)

    def test_restore_selective_and_repeat_off(self):
        self.interact('7\n7\n7\n6\n\n')
        disabled = ui.Profile(self.ini.read_bytes())
        self.assertEqual(disabled.names(ui.ENABLED), [])
        self.assertEqual(disabled.names(ui.DISABLED), ['$A', '$B'])
        self.assertEqual(ui.snapshot_path(self.ini).read_bytes(), BASE)
        self.interact('8\n\n')
        self.assertEqual(self.ini.read_bytes(), BASE.replace(b'=True', b'=False'))

    def test_old_record_and_changed_definitions(self):
        folder = self.home / 'Desktop/fe09/runtime/config-backups/onframe-before-all-off-test/后续自检/01'
        folder.mkdir(parents=True)
        (folder / 'OnFrame开关记录.md').touch()
        original = BASE + b'[OnFrame_Disabled]\n$A\n'
        (folder / 'GFEJ01.ini').write_bytes(original)
        self.ini.write_bytes(ui.Profile(original).disable())
        self.interact('8\n\n')
        self.assertEqual(self.ini.read_bytes(), original)
        modified = original.replace(b'0x00', b'0x01')
        self.ini.write_bytes(modified)
        self.assertIn('补丁定义与当前版本不同', self.interact('8\n\n'))
        self.assertEqual(self.ini.read_bytes(), modified)

    def test_missing_settings_and_invalid_data(self):
        minimal = ui.Profile(b'[Core]\nCPUThread=False')
        self.assertIn('跟随全局', minimal.summary())
        self.assertEqual(minimal.preset('6'), minimal.data + b'\n[Video_Settings]\nHiresTextures = False\n')
        with self.assertRaises(ValueError):
            ui.Profile(BASE + b'[core]\n')
        with self.assertRaises(ValueError):
            ui.Profile(BASE.replace(b' HiresTextures', b'hirestextures=True\n HiresTextures')).preset('6')
        with self.assertRaises(ValueError):
            ui.Profile(BASE + b'[OnFrame_Disabled]\n$unknown\n').disable()

    def test_external_edit_not_overwritten(self):
        self.ini.write_bytes(BASE + b'# external')
        with self.assertRaises(ValueError):
            ui.save(self.ini, BASE, ui.Profile(BASE).preset('6'))
        self.assertEqual(self.ini.read_bytes(), BASE + b'# external')
        self.assertEqual(list(self.home.iterdir()), [self.ini])


if __name__ == '__main__':
    unittest.main()
