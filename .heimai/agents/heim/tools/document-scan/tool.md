---
tool: document-scan
used_by: [viska, saga, freya, mimir, idun]
skills: [document-scan]
needs: Python 3.10+, Pillow and numpy; ffmpeg for a video
packages:
  mac: [brew:ffmpeg-full!link, pip:pillow, pip:numpy]
  windows: [winget:Gyan.FFmpeg, pip:pillow, pip:numpy]
version: 0.1.0
copied_from: northwind-kommunikation agents/northwind/tools/ffmpeg/scan_pages.py and tools/ffmpeg.md (2026-11-20); a tool of its own, English output, a guard on the out folder, the dropped pages reported
---

# document-scan

Picks the sharpest frame per page from a film or photos of something written (a book, a spread, a whiteboard, slides on a screen), so the agent reads one clean frame per page with its own vision instead of three blurred ones. It extracts frames with ffmpeg, groups the frames that show the same spread, and keeps the sharpest of each group (the variance of a Laplacian). The reading itself is the agent's; the skill [document-scan](../../skills/document-scan/SKILL.md) says how.

**Not for** text that already exists digitally: take the source.

## Command

```bash
S=agents/heim/tools/document-scan/scan_pages.py   # in HeimAI-Dev: heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/document-scan/scan_pages.py
python $S --video book.mov --out <work>/pages                    # extract and pick
python $S --frames <photos> --out <work>/pages                   # pick from photos or frames already made
python $S --video book.mov --out <work>/pages --fps 2 --change 28 --min-sharp 700
```

| Option | Default | |
|---|---|---|
| `--fps` | 2 | frames sampled per second from the video |
| `--width` | 1280 | width of the extracted frames; raise it for small print |
| `--change` | 10 | the mean grey difference (0 to 255) from the group's first frame that starts a new page. **Set per film:** a calm film needs about 10, a shaky one 25 to 40, since a moving background separates frames within one spread. Try a few values and count the pages |
| `--min-sharp` | 8 | the blur floor: a group whose sharpest frame is below it is dropped. A page turn sampled half way shows up as a page of its own with a much lower sharpness than the clean pages; set the floor to about half their value |

Photos, one per spread, are always sharpest and rarely need grouping: lower `--change` (2 to 4) when the pages look alike.

## Output

`<out>/page_NN.jpg` (or `.png` from photos), the sharpest frame of each group, and `<out>/manifest.json`: `{"source", "frames", "pages": [{"page", "source", "sharpness"}], "dropped_blurred": [{"source", "sharpness"}]}`. It prints one line per page and per dropped group.

## Exit codes

| Exit | Meaning |
|---|---|
| `0` | Done |
| `2` | No such video or folder, or no frames in it |
| `4` | Refused: the out folder is under `original/`, or already holds a `manifest.json` (pick a new folder) |

## Side effects and retries

- Reads the source only; the extracted frames go to a temporary folder that is removed. Writes only in `--out`.
- Safe to retry into a new folder. No network, no keys.
- Each page the agent reads costs context (about 1,300 tokens a frame), so read 8 to 12 pages a round; the limit is context, not time.

Tried on 2026-11-20 on a fixture made with ffmpeg (three spreads held two seconds each, with motion-blurred page turns between them): with the defaults the two turns came out as pages of their own at a quarter of the clean pages' sharpness; with `--min-sharp 700` exactly the three spreads came out, and the turns were listed as dropped. Three photos gave three pages with `--change 2`.
