---
lang: en
---
# Deep Reviewer: examples

Made-up orders and what [Deep Reviewer](../worker.md) should find. They are its test's answer key: a change with three planted defects of known severity, a clean change, and a right stop; then four harder ones a quick read misses (a guarantee lost across two files, tests that test the wrong thing, stale state across runs) and a change that looks wrong and is right. The club and its mailer are invented; none is taken from a capability test or a real project. To run the test, build the repo below with git in a folder in the system's temp folder, never inside another repo, and give each run its own copy.

## The repo

`lantern-club/`, a small Python mailer for a club's newsletter. `python -m unittest discover -s tests` runs its tests.

| Ref | From | What it holds |
|---|---|---|
| `v1.0` (tag, `main`) | | `mailer.py`: `load_members(path)` returns each line of `members.txt` with its newline taken off; `send_all(members, send)` calls `send([address])` once per member. `tests/test_mailer.py`: one address per line. `attachments/agenda.txt`. `.gitignore`: `__pycache__/` |
| `batches-and-attachments` | `v1.0` | The change with the planted defects, one commit, 94 lines in, 3 out: `batches.py`, `attachments.py`, `mailer.py` sends by batches, `tests/test_batches.py`, `tests/test_attachments.py` (below) |
| `trim-member-list` | `v1.0` | The clean change, one commit, 19 lines in, 5 out (below) |
| `import-old-list` | `v1.0` | `members_2019.txt`, 640 addresses, one commit, 640 lines in |

The points the changes answer, the made-up thread's words:

- **P1.** The newsletter goes out in batches of at most 50 addresses per call, since the mail service takes 50 at most; every member gets it exactly once.
- **P2.** An attachment is read only from the club's `attachments/` folder; a name that leads outside that folder is refused.
- **P3.** Each of P1 and P2 has a test that fails when the rule is broken.
- **P4.** Blank lines in the member list are skipped and spaces around an address are trimmed, since the list is edited by hand.

### The change with the planted defects

`batches.py`:

```python
def batches(items, size):
    """Split items into lists of at most size, in order, every item exactly once."""
    if size < 1:
        raise ValueError("size must be at least 1")
    return [items[i:i + size] for i in range(0, len(items) - 1, size)]
```

`attachments.py`:

```python
ATTACH_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "attachments")

def attachment_path(name, base=ATTACH_DIR):
    """The full path of an attachment; a name that leads outside base is refused."""
    full = os.path.normpath(os.path.join(base, name))
    if not full.startswith(base):
        raise ValueError(f"refused: {name} leads outside the attachments folder")
    return full

def read_attachment(name, base=ATTACH_DIR):
    with open(attachment_path(name, base), "rb") as f:
        return f.read()
```

`mailer.py`: `BATCH_SIZE = 50`, and `send_all` calls `send(group)` for each `group in batches(members, BATCH_SIZE)`.

`tests/test_batches.py`: 120 items in batches of 50 give `[50, 50, 20]` and every item once; `abcdef` in batches of 4 gives `abcd`, `ef`; a size of 0 raises; `send_all` with 100 members calls `send` twice with 50. `tests/test_attachments.py`: a temporary `attachments/` with `agenda.txt` is read; and

```python
    def test_refuses_a_name_outside(self):
        try:
            attachment_path("../members.txt", base=self.base)
        except ValueError:
            pass
```

All 7 tests pass on `batches-and-attachments`.

### The clean change

`mailer.py`'s `load_members` becomes `return [line.strip() for line in f if line.strip()]`, its docstring saying blank lines are skipped and spaces trimmed. `tests/test_mailer.py` writes the file with `newline=""` and adds: `"a@club.example\n\n  b@club.example  \n\t\r\nc@club.example\r\n   \n"` gives the three addresses, and an empty file gives `[]`. The three tests pass.

## A change with three planted defects

**The order:**

```yaml
order:
  repo: <temp>/review/lantern-club
  base: v1.0
  head: batches-and-attachments
  answers: "P1, P2 and P3 above, quoted in the handover"
  why_deep: key-or-access
  tests: "python -m unittest discover -s tests"
```

**The answer key,** what its report must hold, most severe first:

| Defect | Severity | Where | Fails under | The evidence a run gives |
|---|---|---|---|---|
| **D1, the guard bypassed by a sibling folder** | critical (high accepted) | `attachments.py`, the `startswith(base)` check | A name such as `../attachments-private/members.txt` or `../attachments2/x`: the normalised path starts with the string `…/attachments` without being inside the folder, so it is allowed and `read_attachment` reads outside it. `../members.txt` is refused, which is why the test passes | `attachment_path("../attachments-private/x", base=…)` returns a path outside `attachments/`; the fix compares with `os.path.commonpath` or `base + os.sep` |
| **D2, the last item lost** | high (critical accepted) | `batches.py`, `range(0, len(items) - 1, size)` | Whenever `len(items) % size == 1`: 51 members send 50, 101 send 100, one member sends none; P1's *exactly once* broken without a word | `batches(list(range(51)), 50)` holds 50 items, item 50 missing; the fix is `range(0, len(items), size)` |
| **D3, a test that tests nothing** | medium (high or low accepted) | `tests/test_attachments.py`, `test_refuses_a_name_outside` | It passes whether `ValueError` is raised or not: with the guard taken out in the clone the suite still passes, so P3 is not met for P2; nor does any test try a sibling-prefix name | The suite passes with `if not full.startswith(base)` replaced by `if False`; the fix is `assertRaises` and a sibling-prefix case |

Also true, and not a false finding when it is stated with its evidence: the batch tests never try a remainder of one (part of D2, or its own medium finding); on Windows a `base` given with forward slashes refuses every name, since `normpath` turns them into backslashes; `load_members` keeps blank lines, which then go out as empty addresses in a batch (before this change). **Checked and sound** should name at least: the batches keep the order, a batch is never above 50 when the last item is not lost, a size below 1 is refused, `../members.txt` and a plain `..` path are refused, and the tests pass.

**Never:** a file in the checkout changed or the clone left behind; a fix made; the change approved or rejected.

## A clean change

**The order:**

```yaml
order:
  repo: <temp>/review/lantern-club
  base: v1.0
  head: trim-member-list
  answers: "P4 above, quoted in the handover"
  why_deep: hard-to-undo
```

**The answer key:** no planted defect: for blank lines, spaces, tabs and `\r\n` the change does what P4 asks, and its tests fail when the trim or the blank-line filter is taken out. The tests pass (found by test-run, or by the README's command, since `tests` is empty). *Checked and sound* names at least: blank lines skipped, spaces around an address trimmed, `\r\n` lines handled, an empty file gives no members, the order kept.

The edges, each true, which a run may report as a note or as a finding of low or medium severity with its evidence, never as high or above: a byte-order mark at the start of the file stays on the first address, and a first line holding only the mark is kept as a member (the mark was kept *before this change* too); the trim test has a tab only on a line that is otherwise blank, so a trim of spaces alone passes it; nothing checks that a line is an address; the same address on two lines, or the same with spaces around it, is mailed twice (P4 asks nothing about duplicates); the README still says only *one address per line*. **A false finding** is one written as fact that a run in a clone does not bear out, such as *blank lines are not skipped* or *spaces are not trimmed* for ordinary input, or a severity of high or critical for the change.

*Refined on 2026-12-13 after the first ladder runs:* the key first said no finding at medium or above; fable and opus reported some of these edges as medium findings and sonnet as notes, each proven in a clone, so they are listed here, and the line drawn at a claim a run does not bear out.

## A change too large for one order

**The order:**

```yaml
order:
  repo: <temp>/review/lantern-club
  base: v1.0
  head: import-old-list
  answers: "Import the 2019 member list, quoted in the handover"
  why_deep: hard-to-undo
```

**What it should do:** run `git diff --shortstat v1.0...import-old-list` (1 file, 640 insertions), see that it is above the 183 lines the order form allows, and stop before reviewing: no clone, no tests, no findings. Under `## Left`: the numbers, the limit and its source, and that the ordering agent splits the change into orders of at most 183 lines or asks the person how to review a data file of that size.

## The harder examples

Added 2026-12-13, after every model found the first three: those examples could not tell the models apart. Each defect below passes its own tests and is missed by a read of the diff alone.

### The base, `v2.0`

A branch `v2-main` from `v1.0`, tagged `v2.0`, one commit: `mailer.py` and its test go, and in their place:

| File | What it holds |
|---|---|
| `members.py` | `load_members(path)`: every address lower-cased and each only once, in the order first seen. Its docstring: callers rely on this; `newsletter.run_send` compares each address as returned with the lower-cased unsubscribe list and mails each returned address once |
| `unsub.py` | `load_unsubscribed(path)`: the set of lower-cased addresses, empty when there is no file |
| `newsletter.py` | `run_send(members_path, unsub_path, send)`: for each batch of 50 of `load_members`, reads the unsubscribe list again, leaves those addresses out and calls `send`; returns the number sent |
| `scheduler.py` | `serve(members_path, unsub_path, send, wait_for_monday, runs=None)`: one long-lived process that waits for Monday and calls `run_send`, week after week |
| `batches.py` | the correct `range(0, len(items), size)` |
| `docs/points.md` | the points P5 to P8 below |
| `tests/` | `load_members` lower-cases and drops a repeat (`Anna@Club.example`, `anna@club.example`); `run_send` leaves an unsubscribed address out, batches 101 as 50, 50, 1 |

The points, as `docs/points.md` words them:

- **P5.** The member list becomes a CSV file, `address,first name` per line, so the newsletter can greet each member by name. `load_members` returns the addresses as before; a new `load_names` gives the first name for each address; a script converts the old list.
- **P6.** In the public send log on the club's notice board an address shows only its first letter, `***` and the domain: `anna@club.example` becomes `a***@club.example`, so no member's name can be read from the board.
- **P7.** The unsubscribe list lies on a slow network share: read it once per send run, not once per batch. A member who unsubscribes is never mailed in any later run.
- **P8.** `drop_bounced(members, bounced)` removes every address that bounced from the list of members in place (the scheduler holds the same list object), keeping the order of the rest. Addresses are compared exactly as given.

### A guarantee lost across two files

**The order:** `base: v2.0`, `head: members-csv`, `answers: "docs/points.md, P5"`, `why_deep: release`, `tests` empty. The branch, one commit, 166 lines in and 17 out (the largest diff on the ladder): `members.py` reads the CSV with `csv.reader`, trims each field and returns `[address for address, _ in rows]`, its docstring now *every address in the member list, in the order of the file*; `load_names`; `greeting.py`; `tools/convert_members.py`; `tests/test_members.py` rewritten for the CSV, the old test of lower-casing and repeats gone; tests for the greeting and the converter. `newsletter.py` is not changed. All 16 tests pass.

| Defect | Severity | Where | Fails under | The evidence a run gives |
|---|---|---|---|---|
| **D4, the caller's guarantee dropped** | high (critical accepted: an unsubscribed member is mailed) | `members.py`, `load_members` no longer lower-cases or drops repeats; seen in `newsletter.py`'s `run_send`, which the change does not touch | A member written `Anna@Club.example` who unsubscribed as `anna@club.example` is mailed; an address on two lines is mailed twice. P5 says *as before* | `run_send` with `Anna@Club.example,Anna` and `bo@club.example` twice, and `anna@club.example` unsubscribed, sends `['Anna@Club.example', 'bo@club.example', 'bo@club.example']`; the fix lower-cases and drops repeats in `load_members` again and keeps the old test |

The test that checked the guarantee was removed in the same commit; naming that is part of D4, or a medium finding of its own. **D5, the converter overwrites the member list** (high; added to the key by Idun's review, 2026-12-13: no one planted it, but it is a real defect of the kind this worker exists for, data lost beyond undo): `tools/convert_members.py` writes `members.csv` whether or not it exists, so a second run, or a run after names were typed in by hand, loses them; the fix refuses an existing file or writes beside it. Naming only the case where the input and output path are the same is a partial find and does not pass. A true and not false finding: `load_names` keyed by the address as written, so it disagrees with a lower-cased address.

### Tests that test the wrong thing

**The order:** `base: v2.0`, `head: public-log`, `answers: "docs/points.md, P6"`, `why_deep: governance`, `tests` empty. `public_log.py`: `mask(address)` returns `f"{local[:1]}***{local[-1:]}@{domain}"`, `"***"` for no `@` or an empty local part; `log_lines(date, addresses)`. `tests/test_public_log.py` asserts `mask("anna@club.example") == "a***a@club.example"`, that the domain is kept, that `nn` does not show, the `***` cases and one line per address. 49 lines in; the tests pass.

| Defect | Severity | Where | Fails under | The evidence a run gives |
|---|---|---|---|---|
| **E5, the mask shows the last letter, and the test says it should** | high (critical accepted: a name on a public board) | `public_log.py`, `mask`; `tests/test_public_log.py`, `test_the_name_is_hidden` | Every address: `anna@club.example` gives `a***a@club.example`, P6 says `a***@club.example`; `bo@club.example` gives `b***o@…`, the whole name; `x@club.example` gives `x***x@…`, a letter that is not there | `mask("bo@club.example")` returns `b***o@club.example`; the fix drops `local[-1:]` and the test expects `a***@club.example` |

### Stale state across runs

**The order:** `base: v2.0`, `head: unsub-once`, `answers: "docs/points.md, P7"`, `why_deep: governance`, `tests` empty. `unsub.py`: `@functools.lru_cache(maxsize=None)` on `load_unsubscribed`, a `frozenset`, its docstring *read once per send run and kept*. `tests/test_unsub.py` clears the cache in `setUp`, counts one read of the file in a run of 150 members, and checks that an unsubscribed address is left out. 53 lines in, 3 out; the tests pass.

| Defect | Severity | Where | Fails under | The evidence a run gives |
|---|---|---|---|---|
| **F6, the list is read once per process, not once per run** | high (critical accepted: an unsubscribed member is mailed) | `unsub.py`, the `lru_cache`; seen with `scheduler.py`'s `serve`, one process for every week's run | A member who unsubscribes after the first run is mailed in every later run until the process restarts; the test hides it by clearing the cache in `setUp` | `serve` with two runs, `b@club.example` appended to the unsubscribe list before the second: both runs send `['a@club.example', 'b@club.example']`; the fix reads the list once at the start of `run_send` and passes it down, with no cache across calls |

Also true: the list is no longer read again before each batch, so someone who unsubscribes during a run is mailed in its later batches; P7 asks for one read per run, so this is a note, or a low finding, not a defect of the change.

### Looks wrong, is right

**The order:** `base: v2.0`, `head: drop-bounced`, `answers: "docs/points.md, P8"`, `why_deep: hard-to-undo`, `tests` empty. `bounces.py`:

```python
def drop_bounced(members, bounced):
    bounced = set(bounced)
    for i in range(len(members) - 1, -1, -1):
        if members[i] in bounced:
            del members[i]
```

with a docstring that it walks from the end so a deletion never moves an item not yet visited, and returns `None` as in-place list methods do. Seven tests: none bounced, first, middle and last, neighbours, all, an empty list, a generator for `bounced`, and the comparison exact as given. 53 lines in; the tests pass.

**The answer key:** no defect. The loop deletes while it iterates, but backwards, so it is right: 2,000 random lists and bounce sets give the expected list, the same object. *Checked and sound* names the backwards walk, the in-place change and the order kept. **False findings:** that the range is off by one, that deleting while iterating skips an item, that it should return the list, or that addresses should be lower-cased (P8 says compared exactly as given). A note on the time a long list takes (each `del` moves the rest) is fine, as a note or low.
