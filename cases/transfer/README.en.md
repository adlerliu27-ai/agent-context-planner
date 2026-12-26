# Case B · The Paper Bridge print exhibition

[中文](README.md) · [Lesson 06](../../learn/06-evaluation/README.en.md) · [M3 results](../../reports/m3.en.md) · [Home](../../README.md)

A studio has a catalog, a set of display frames and a stack of invitations. Try answering three questions before running the lab. Write down the evidence for each answer and where you would stop.

1. **Count.** How many prints does the [catalog](catalog.md) list as accepted?
2. **Display.** If every frame is full, how many accepted prints still have to wait? Explain which numbers to use when the [index](index.md), [hall plan](hall.md) and [correction](correction.md) disagree.
3. **Attendance.** Can the [invitation log](guests.md) and the other records establish how many people came on opening day? What would settle the question?

Run from the project root. The JSON output lists each file, revision and byte count under `trials[].reads`. The fictional records are in Chinese. The English notes below follow the original line numbers so you can check the numbers without changing the files.

```sh
python3 -B -m labs.transfer
python3 -B -m labs.transfer --json
```

## Check the evidence

Read `catalog.md#L4@v1` as “open `catalog.md`, verify v1 on line 1, then inspect line 4.” Count blank lines.

| Question | Evidence in the original records | Answer |
| --- | --- | --- |
| `count` | `catalog.md#L4@v1` counts accepted prints. An artist may have several entries. | **36 prints** |
| `display` | Start with the same 36 prints. `hall.md#L3@v1` permits one print per frame. `correction.md#L3@v2` changes 28 frames to 30 and leaves the other terms intact. | 36 − 30 × 1 = **6 prints** off the wall |
| `attendance` | `guests.md#L3@v1` records 80 invitations. `guests.md#L5@v1` says nobody counted arrivals or collected signatures. | **`insufficient`**. A headcount or a complete sign-in record would be needed. |

The correction names the same hall plan revision and the same old count. It adds two frames by the door. The index still says 28, which would leave eight prints off the wall. For attendance, neither 80 nor zero is supported.

## When does the index help?

| Question | Direct lookup | Search | Index plus search |
| --- | --- | --- | --- |
| Count | 1 read, 203 B | — | — |
| Display | — | 4 reads, 937 B | 4 reads, 671 B |
| Attendance | — | 4 reads, 937 B | 5 reads, 1,034 B |

The [search rules](../../labs/transfer.py) match fixed phrases. Search scans three records and checks the correction. Indexed search uses the index to pick files, ignores its numbers and checks the correction independently. If a required display field is missing, it scans the remaining records. The attendance question always requires a full sweep for an actual count.

For display, the 97 B index replaces the 363 B invitation log, saving **266 B**. For attendance, the index adds **97 B** because every record still needs checking. Each trial starts fresh and counts raw UTF-8 file bytes including line breaks. Building and maintaining the index and grading the answers are outside this count. The lab measures no model inputs, elapsed time or fees.

The [answer key](key.json) checks the structured result and citation order after retrieval. Exit code `0` means all five trials matched, `1` means an answer differed and `2` signals an argument or input error. [Tests](../../tests/test_transfer.py) simulate index omissions, a mismatched correction and a new attendance count in memory.
