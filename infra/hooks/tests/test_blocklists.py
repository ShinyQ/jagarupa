from __future__ import annotations

from jrhooks import blocklists

SAMPLE = """
# comment
Barang  KW
barang kw
re:ori\\s+kw

"""


def test_parse_skips_comments_and_dedupes():
    items = blocklists.parse(SAMPLE)
    assert [(i.pattern, i.is_regex) for i in items] == [("barang kw", False), (r"ori\s+kw", True)]


def test_ids_are_stable_and_distinguish_regex():
    a = blocklists.item_id("barang kw", False)
    assert a == blocklists.item_id("Barang   KW", False)
    assert a.startswith("i-") and len(a) == 14
    assert a != blocklists.item_id("barang kw", True)


def test_diff_add_update_remove():
    items = blocklists.parse("one\ntwo")
    current = {items[0].item_id: ("one", False), "i-stale0000000": ("gone", False)}
    to_put, to_delete = blocklists.diff(items, current)
    assert [i.pattern for i in to_put] == ["two"]
    assert to_delete == ["i-stale0000000"]


def test_repo_files_parse():
    for name in blocklists.BLOCKLISTS:
        assert blocklists.load(name)
