"""The PS2 Tracks set with and without the cars, at build level (no MAME): the tree's `--no-cars` build is the released v0.5 set
member for member but for MOUNTAIN's select picture, whose name had a black pixel (issue 7; `with_our_mountain`) (cars stage 0's identity; the final fix wave moved it here from tests/test_cars_polyram.py, whose MAME-only
fixture skipped it), and the normal build differs from the `--no-cars` build only inside what the cars install declares (the
whole-branch review's M5): the blocks and sites of cars/layout.py's table (`layout.tables()`), CAR SELECT's two sites
(`screen.sites`) and the places of the weather's code the driving rewrites in place (`driving.spans`); every other byte of every
member is v0.5's (no course byte, no wall, no contact point, nothing of the polygon ROM moves). Needs VR_ROMDIR, VR_PS2_DISC and
VR_V05_PS2_SET (skips without them; FAILS under VR_REQUIRE_REFERENCE_SETS=1)."""
import dataclasses
import os
import struct
import zipfile

import numpy as np
import pytest

DISC = os.environ.get("VR_PS2_DISC")


@pytest.fixture(scope="module")
def sets(tmp_path_factory):
    """(the cars build's folder, the --no-cars build's), built from the tree once a session (tests/pack_sets.py). Linked play A1: the
    cars build is the --no-link one (the cars and no link layer), so that "the cars change only what they declare" compares the cars
    alone, as before the layer existed (the standard build adds the link layer after the cars; tests/test_link_sets_build.py proves the
    layer against this same --no-link build)."""
    from tests.pack_sets import built
    from tests.reference_sets import required_ps2_disc, required_romset_zip
    required_ps2_disc()
    zip_ = required_romset_zip()
    return (built("ps2", zip_, tmp_path_factory, ps2_disc=DISC, link=False),
            built("ps2", zip_, tmp_path_factory, ps2_disc=DISC, cars=False))


def _members(folder) -> dict[str, dict[str, bytes]]:
    from vrtools.cli import EXTRA_ZIPS
    out = {}
    for name in ("vr.zip", *EXTRA_ZIPS):
        with zipfile.ZipFile(folder / name) as z:
            out[name] = {i.filename: z.read(i) for i in z.infolist()}
    return out


MOUNTAIN = 4                        # its entry on the PS2 set's wheel (after the originals and ISLAND)


def _v60(rs, at: int, n: int) -> bytes:
    """`n` bytes at a V60 address of a select picture: bank 0 of the data ROMs (0x100000-0x1fffff) or the program ROM."""
    return rs.data[at - 0x100000:at - 0x100000 + n] if at < 0x200000 else rs.read_v60(at, n)


def _picture(rs, entry: int) -> tuple[int, ...]:
    """The nine words of the entry's select picture record (picture.PictureRecord)."""
    from vrtools.arcade.directory import directory_layout
    from vrtools.arcade.picture import RECORD_BYTES
    at = int.from_bytes(_v60(rs, directory_layout()["pictures"] + 4 * entry, 4), "little")
    return struct.unpack("<9I", _v60(rs, at, RECORD_BYTES))


def with_our_mountain(ref, ours):
    """`ref` (a released PS2 Tracks set) with the MOUNTAIN select picture of `ours`: up to v0.7.2 the merge of its tiles drew one
    pixel of the name black, the top left one of the I (issue 7). Both sets hold the picture at the same place, in the same size."""
    rec = _picture(ours, MOUNTAIN)
    assert _picture(ref, MOUNTAIN) == rec
    start, end = rec[0], rec[5] + 672                       # the characters, the palettes and the map (picture_blob)
    region, base = ("program", 0x200000) if start >= 0x200000 else ("data", 0x100000)
    x, y = getattr(ref, region), getattr(ours, region)
    return dataclasses.replace(ref, **{region: x[:start - base] + y[start - base:end - base] + x[end - base:]})


def test_the_select_pictures_draw_their_names_whole(sets):
    """Issue 7: every pixel of the three PS2 courses' names on COURSE SELECT, letter and outline, has its own colour. Up to v0.7.2
    the top left pixel of MOUNTAIN's I was black: the merge of similar tiles drew it with another tile."""
    from vrtools.arcade.panel import char_pixels
    from vrtools.arcade.romset import RomSet
    from vrtools.arcade.tencourse import letters
    from vrtools.convert.preview import with_name
    rs = RomSet.from_zip(sets[1] / "vr.zip", verify=False)
    wrong = {}
    for entry, name in ((3, "ISLAND"), (4, "MOUNTAIN"), (5, "BELTWAY")):
        chars_at, counts, normal, _, _, map_at, *_ = _picture(rs, entry)
        first = [0, counts & 255, (counts & 255) + (counts >> 8 & 255)]              # each palette's first character
        pal, tiles = struct.unpack("<48H", _v60(rs, normal, 96)), struct.unpack("<336H", _v60(rs, map_at, 672))
        on_black, on_white = (with_name(np.full((168, 128, 3), v, np.uint8), name, letters(rs)).astype(int) for v in (0, 255))
        for y, x in zip(*np.nonzero((on_black == on_white).all(2))):                 # the pixels that the name draws
            local = tiles[y // 8 * 16 + x // 8]
            px = char_pixels(_v60(rs, chars_at + 32 * (first[local >> 7] + (local & 127)), 32))[y % 8][x % 8]
            w = pal[16 * (local >> 7) + px]
            if sum(abs((w >> 5 * c & 31) * 8 - on_black[y, x, c]) for c in range(3)) > 150:
                wrong.setdefault(name, []).append((int(y), int(x)))
    assert wrong == {}, ("name pixels in another colour, (row, column)", wrong)


def test_cars_false_is_v05_member_for_member(sets):
    """The tree's pack 2 built with `cars=False` is the v0.5 PS2 Tracks set (VR_V05_PS2_SET), member for member: every member
    of vr.zip and the two extra zips the same bytes, MOUNTAIN's select picture apart (`with_our_mountain`)."""
    from tests.reference_sets import reference_set
    from vrtools.arcade.romset import RomSet
    ref_dir = reference_set("VR_V05_PS2_SET")
    ours, ref = _members(sets[1]), _members(ref_dir)
    files = with_our_mountain(*(RomSet.from_zip(d / "vr.zip", verify=False) for d in (ref_dir, sets[1]))).to_files()
    ref["vr.zip"] = {m: files.get(m.split("/")[-1], data) for m, data in ref["vr.zip"].items()}
    assert sorted(ours) == sorted(ref)
    for name in ours:
        assert sorted(ours[name]) == sorted(ref[name]), (name, sorted(ours[name]), sorted(ref[name]))
        differ = [m for m in ours[name] if ours[name][m] != ref[name][m]]
        assert differ == [], (name, "members that differ", differ)


def _declared(rs) -> dict[str, list[tuple[int, int, str]]]:
    """memory -> [(start, end, name)] (indices into the RomSet's region of that name) of everything the cars install declares it
    writes, on `rs` (the set before the install: the --no-cars build)."""
    from vrtools.arcade.cars import driving, layout, screen
    from vrtools.arcade.pack import PS2, pack_tunes
    from vrtools.arcade.romset import V60_BOOT, V60_PROGRAM
    base = {"program": V60_PROGRAM, "boot": V60_BOOT, "data": 0}
    out: dict[str, list[tuple[int, int, str]]] = {}
    for b in layout.tables():
        if b.space in ("ram", "polygon ram"):
            continue
        memory, start, end = layout._span(b)
        out.setdefault(memory, []).append((start - base[memory], end - base[memory], b.name))
    for s in screen.sites(rs):
        out.setdefault("program", []).append((s.addr - V60_PROGRAM, s.addr - V60_PROGRAM + len(s.old), s.name))
    lay = driving.lay_out(rs, tune=pack_tunes(PS2).handling)
    for name, memory, start, end in driving.spans(rs, lay):
        out.setdefault(memory, []).append((start - base[memory], end - base[memory], name))
    return out


def _runs(a: bytes, b: bytes) -> list[tuple[int, int]]:
    out, start = [], None
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y and start is None:
            start = i
        elif x == y and start is not None:
            out.append((start, i))
            start = None
    if start is not None:
        out.append((start, len(a)))
    return out


def test_the_cars_change_only_what_they_declare(sets, record_property):
    """Every region of the ROM set (program, boot, data, polygons and the rest) and every other member of the three zips: the normal
    build's bytes are the --no-cars build's except inside the declared places (`_declared`); and the install did write: the cars'
    program block, payload and colours, both hooks and CAR SELECT's block differ."""
    from vrtools.arcade.romset import RomSet
    normal, nocars = sets
    a, b = RomSet.from_zip(nocars / "vr.zip", verify=False), RomSet.from_zip(normal / "vr.zip", verify=False)
    declared = _declared(a)
    outside, touched = {}, set()
    for f in dataclasses.fields(a):
        x, y = getattr(a, f.name), getattr(b, f.name)
        if not isinstance(x, (bytes, bytearray)):
            continue
        assert len(x) == len(y), (f.name, len(x), len(y))
        for s, e in _runs(x, y):
            inside = [n for lo, hi, n in declared.get(f.name, []) if lo <= s and e <= hi]
            if inside:
                touched.update(inside)
            else:
                outside.setdefault(f.name, []).append((hex(s), e - s))
    record_property("touched", sorted(touched))
    assert outside == {}, ("bytes changed outside what the cars declare (region: (index, length))", outside)
    assert {"cars program", "cars payload", "cars colours", "the list submit call", "the load's submit call", "cars screen"} <= touched
    ma, mb = _members(nocars), _members(normal)
    regions = set(a.to_files())
    assert sorted(ma) == sorted(mb)
    for name in ma:
        assert sorted(ma[name]) == sorted(mb[name]), name
        other = [m for m in ma[name] if m.split("/")[-1] not in regions and ma[name][m] != mb[name][m]]
        assert other == [], (name, "members outside the ROM set's regions that differ", other)
