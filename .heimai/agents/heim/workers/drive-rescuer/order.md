---
lang: en
worker: drive-rescuer
fields:
  # The shape: tools/worker-scaffold/tool.md, "The order form". Each limit has its source and date.
  about:
    what: "What the material is fetched for, in one line: the client, the work and the Heim it is for"
    required: true
  folders:
    what: "The shared Google Drive folders to fetch, as their ids or links, one per item; each becomes a source folder under work"
    required: true
  skip_rule:
    what: "What to leave out and what to keep, in the person's own words, translated into English and quoted, with who said it and when"
    required: true
  work:
    what: "The local work folder, outside every git repo, as its path; each Drive folder gets <work>/<source>/ with files/, md/ and inventory.json"
    required: true
  own_drive_folder:
    what: "A folder in the person's own Drive, as its id, where files the connector will not download are copied; empty: they are only listed"
    required: false
  shared_drive_folder:
    what: "A folder in the Heim's shared drive, as its id, where each copy in own_drive_folder is then moved, file by file; empty: the copies stay in own_drive_folder"
    required: false
  convert:
    what: "Whether to convert what was downloaded into markdown with docs-to-md after every download is done; empty: yes"
    required: false
    one_of: ["yes", "no"]
    source: "the Drive rescue of 2026-12-15: access vanished mid-run, so everything is downloaded first and converted after; Mårten, translated: \"Transcribe no video right now, right now we only take the smaller documents\""
    date: 2026-12-15
---
# Drive Rescuer: the order form

The fields [Drive Rescuer](worker.md) can handle, and nothing else. Viska or Saga, or any agent a person gives shared Drive folders to read, fills it while the access lasts: the owner may take it back at any moment. It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  about: "The lighthouse society's archive for the coast guide's knowledge base; Heim coast-guide"
  folders:
    - https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz012345
    - 1ZyXwVuTsRqPoNmLkJiHgFeDcBa543210
  skip_rule: "Ines, 2026-12-15: \"Take everything about the lighthouses and the coast; leave the society's own business and anything about members.\""
  work: C:/tmp/coast-guide-rescue
  own_drive_folder: 1OwnDriveFolderForLargeFiles000000
  shared_drive_folder: 1SharedDriveIncomingFolder0000000
  convert: "yes"
```

Before the worker starts, `worker.py check drive-rescuer <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit.

- **The connector's limits** (found on 2026-12-15, the source of every rule here): it will not download a file over 10 MB, nor a Google Doc or Slides whose export is over 10 MB; `copy_file` into the person's own Drive has no such limit (tried on a 26.7 MB file and on videos of several GB); a whole folder cannot be moved into a shared drive ("caller does not have permission"), a file at a time can. So fill `own_drive_folder` when the material may hold large files, or they are only listed.
- **The skip rule is the person's, word for word.** When they widen it during the run ("add everything that is new; we choose later what is public"), order again with the new words: the worker resumes from its inventory and fetches what the old rule skipped.
- **`work` lies outside every git repo** (`C:/tmp/<job>` on Windows): what is fetched may hold personal data, and nothing goes into the Heim before the person has seen the placement proposal ([material-sorter](../material-sorter/worker.md)).
- **What comes back:** per source, `files/` with the originals, `md/` with the markdown, `inventory.json` with every item, what was done with it and why; in the report, the counts per folder and whether every kept file has a copy. Next: [material-dedupe](../../tools/material-dedupe/tool.md) against what the Heim has, then [material-sorter](../material-sorter/worker.md).
