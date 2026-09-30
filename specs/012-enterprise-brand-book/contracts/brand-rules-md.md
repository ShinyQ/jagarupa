# brand-rules.md grammar (012)

The rules file is Markdown, UTF-8, at most 200 KB. The parser (`services/api/app/brandbook/rules_md.py`) accepts:

```text
# <title>                                  optional, first line
## <Section title> [topic: <topic>]        topic in logo|palette|typography|tone|photography|disclaimers|channel|product|cobrand|other
- **<RULE-ID>** <Bahasa Indonesia text>    one rule per list item, text 3 to 600 chars
  EN: <English text>                        optional, indented continuation line
  Ref: <PACK-RULE-ID>[, <PACK-RULE-ID>]     optional, pack rule ids this brand rule restates
```

- `<RULE-ID>`: brand rules `BRD-<AREA>-NN` (`AREA` 2 to 10 of `A-Z0-9`, `NN` two digits), or an existing pack rule id (`REG-OJK-01`, `LF-01`, ...) when the item restates a pack rule verbatim.
- Ids are unique in the file. A `BRD-*` id MUST NOT equal any 008 rule id.
- Unknown `Ref:` ids produce the warning `BRANDBOOK_PACK_REF_UNKNOWN`.
- Every item is indexed as part of the file; citations resolve rule ids by regex in the retrieved chunk (research R5), so each item keeps its id on the same line as its text.

Example (seed excerpt):

```markdown
## Logo [topic: logo]
- **BRD-LOGO-01** Gunakan hanya lockup resmi L1, L2 atau L3 dalam versi warna yang disetujui.
  EN: Use only the approved L1, L2 or L3 lockups in approved color versions.
  Ref: REG-OJK-04
- **BRD-LOGO-02** Clear space minimal 1X (tinggi huruf N pada wordmark) di semua sisi logo.
  EN: Keep at least 1X clear space (cap height of N) on all sides.
```
