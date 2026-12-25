# GFEJ01 native write checks v1

[简体中文](native-layout.md) · **English**

## Why zero does not prove an address is free

The dev178 Marcia blink patch checked each original word but used two all-zero 3D vectors for eyelash constants. The game loads the high half at 0x8018AA28 and forms 0x80272E44 at 0x8018AA3C. When camera shake ends, 0x8018AB34 and 0x8018AB38 read the recovery vector starting at 0x80272E38. Both paths exist in the original program. Checking for duplicate writes between patches misses the game’s reads.

## Build rules

- The [address inventory](../tools/native_writes.json) starts from dev180 Tactical, Vanilla+, Full and local rendering variants. Each group lists its native targets separately. A single address denotes an aligned 32-bit word. Ranges include the start and exclude the end. Only the runtime dispatcher normalizes version numbers. The inventory documents existing use without proving every historical choice safe.
- Prefer loader-reserved space for new code and constants. Check original instructions or data structures, readers, writers, access width and lifetime before adding native entries. Review the inventory diff separately. Never regenerate the inventory automatically from the candidate under test. For layout changes, check complete writable buffer lengths and the relative positions of tables and entry points.
- The [build check](../tools/native_layout.py) covers every group, including disabled options. Native target checks include ownership, word width, alignment and overlap between simultaneously enabled groups. Old save-state cleanup requires an exact combination of address, restoration value and prior value in the designated group. Shake vectors, active camera offsets and the SDK BSS termination length receive separate protection.
- Check loader reservations against actual reservation instructions, seed markers and upper bounds. Exclude the two map buffers in `[0x816B6000, 0x816C4000)` and the final boot marker. Parse both Vanilla+ verification and publication paths and Tactical’s item and behavior tables. For Full, combine shared code with each black dragon recruitment image (off and on) and check table boundaries and every published address.
- Tactical and Vanilla+ builds also scan registered originally zero DOL targets for aligned pointers and pairs of lis with addi, ori or memory access instructions no more than eight instructions apart in the same section. Review matches. A clean scan cannot prove an address is free. Running the command below checks only the INI without loading a ROM.

~~~sh
python3 tools/native_layout.py /path/to/GFEJ01.ini
~~~

## Verification

1. Read dev178 Tactical from historical commit 80962da. The entire profile was rejected at 0x802715C0. Individual negative tests rejected all 79 writes in the old ON group and retained the 79 exact OFF restorations. An independent native reference scan found both shake vectors. None of the 1,558 currently registered originally zero DOL words matched these reference patterns.
2. [Regression tests](../tests/test_native_layout.py) cover disabled groups, unregistered adjacent zero addresses, cross-group reuse, incorrect restoration conditions, inactive images, two deferred write batches, buffer boundaries, boot markers, table overflow and unparseable lines.
3. Reading actual dev180 profiles showed 74 published entry points in Vanilla+ and 347 in Tactical. Standard Full and daily configurations had 351 with recruitment disabled and 396 enabled. The map-only experiment had 347 and 374. Regenerated Tactical, Vanilla+ and standard Full INIs matched dev180 byte for byte. Only build checks changed. Dolphin was not started and the daily profile stayed untouched.

Static checks cannot enumerate every runtime pointer, indirect write in arbitrary PPC code, object reuse or animation timing. Keep instruction tests for critical paths such as the camera and perform live acceptance specific to each change.

The development repository passed 22 layout, camera, Vanilla+ and message tests plus 9 configuration tests. The standalone repository’s verify.py passed 88 tests.
