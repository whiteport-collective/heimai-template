---
tool: proof-film
used_by: [mimir, idun]
needs: Python 3.10+, ffmpeg and ffprobe in PATH, a browser driver for the builder (Playwright with the installed Edge or Chrome, or by hand); narration needs Windows
packages:
  mac: [brew:ffmpeg-full!link]
  windows: [winget:Gyan.FFmpeg]
version: 0.3.0
---

# proof-film

A step is done when it is proven on film and another agent has watched it (decision 58, Mårten, 2026-12-07). This tool records the screen while the builder tries the change as a person would, keeps a screenshot per claimed step, lets the reviewer see each step and narrate the film, and puts the film in Google Drive and in front of the person. The film lives in Drive, never in git.

Script: `proof_film.py` in this folder. Standard library only.


**When a film, and when screenshots** (Mårten, 2026-12-07, translated: "Use the video when bugs are of such a character that they cannot be seen without frame by frame, or bugs that have to do with payments or business-critical interaction"; the films cost credits, and testing by hand worked very well): a film only for a change whose behaviour lies in motion or time (a jump, a flicker, an animation, an order of events) or that touches a payment or other business-critical interaction. Everything else is proven with screenshots taken by the reviewer, who uses the merged work herself as a person would, on localhost in the example Heim, and holds what she sees to the acceptance criteria; the builder tries it by hand first and lists the steps, with no screenshots (Mårten, 2026-12-07: the reviewer uses the product as a person would). No narration and no film to Telegram for a screenshot proof.

## The roles

- **The builder** (Mimir, Develop Now, or Idun on a step of her own) runs the change on localhost, in the example Heim (`scripts/build-example.mjs --from <a test copy>`, or the glass's `/example`), never in a real Heim with real data. It records while doing what the story's acceptance criteria say a person does, and notes each step it claims. A step is claimed only when it was done on screen.
- **The reviewer** is another agent: Idun for Mimir's steps, a fresh agent (a subagent or Mimir) for Idun's own. It sees the film and the acceptance criteria in the person's words, never the builder's account first, and narrates what it sees.

## Commands

```bash
P=heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/proof-film/proof_film.py
python $P start  <dir>                 # records the whole screen with ffmpeg, in the background; the clock is 0
python $P step   <dir> "<claimed step>" # the time, a screenshot, the claim; call it after the step is on screen
python $P stop   <dir>                 # ends cleanly: film.mp4 and steps.json
python $P watch  <dir>                 # the reviewer: a frame a second after each claim, and watch.md
python $P narrate <dir> <lines.txt> [--voice "<Windows voice>"]   # narrated.mp4
python $P upload <dir> [--drive <folder>]
python $P send   <dir> --from Idun --text "<words>" [--link <url>] [--dry-run]
```

`<dir>` is a work folder outside the repo (the temp folder, or the task's scratch folder), named for the issue: `…/HEI-64`. It holds `raw.mkv`, `film.mp4`, `shots/NN.png`, `frames/NN.jpg`, `steps.json`, `watch.md` and `narrated.mp4`; none of it is committed.

## The choices (researched 2026-12-07)

| Part | Choice | Why, and what else was tried |
|---|---|---|
| Recording | ffmpeg: `gdigrab` on Windows, `avfoundation` on macOS, `x11grab` on Linux, 10 frames a second, H.264 | One tool for the film and the steps; ffmpeg is already a Heim tool. The browser's own recorders (Playwright video) film the page only and not a native window; they stay an option when a run is headless. `stop` ends ffmpeg with `q`, because killing it cuts the end off (tried: a 7-second run came out 4.8) |
| Driving the page | The builder's own: Playwright with `channel="msedge"` (the installed browser, no download), or by hand | [browser-check](../browser-check/tool.md) checks a page against a spec and takes no actions; it does not click. Playwright is `pip install playwright`, then no browser download with the installed Edge |
| The steps | `step` after each action: the time on the film's clock, a full-screen screenshot, the claim in words | The list of claimed steps is what the reviewer holds the film to |
| How the reviewer watches | **Frames** through ffmpeg: `watch` takes one frame a second after each claim, and the reviewer opens each with Read (images are shown). Judges the frame against the acceptance criteria, not the claim | Needs no key and no upload; costs a few images, not a film. **Not built:** sending the whole film to a model that watches video (`gemini-omni` and Gemini's video input; the key is in Bitwarden, see [video-omni](../video-omni/tool.md)). Take it when a step is about motion or timing that frames miss |
| The voice | The computer's: Windows' System.Speech (`narrate`, `--voice` names one; the installed ones here are David, Zira and Hazel, English). Each line is spoken and delayed to its second, then mixed onto the film | Works at once, offline, free. **Not built:** William Multilingual (story 4.11), until its Azure key is set on the glass's worker; then `narrate` takes the same lines through it, and Swedish and English read right in one film |
| One voice at a time | Only the reviewer's film has a voice; the builder's is silent. A line never starts before the one before it has ended: when the voice needs more time than the film gives, the picture holds on the moment the line is about (Mårten, 2026-12-07: two voices on top of each other) |
| Narration lines | A text file, one line per moment: `<seconds> \| <what the narrator says>`; the seconds come from `watch.md` | The reviewer writes them as an observer: what happens, whether it matches the criteria, at what second |
| The upload | `upload` copies the film into the Drive folder Drive for desktop mirrors (`--drive`, or `proof_films:` in `~/.heimai/me.md`, a folder per Heim such as `…/<heim>/proof-films`), under a folder named for the issue; Drive uploads it. The link is got from Drive (Share, or the Drive connector's `get_file_metadata`) | The [cloud-storage](../cloud-storage/tool.md) tool reads Drive's local state and writes nothing; copying into the mirrored folder is its way of keeping and sharing. A computer with no Drive for desktop cannot upload and says so |
| To the person | `send` calls [notify.py](../lighthouse/tool.md) with `--file` when the film is 50 MB or less, otherwise with the Drive `--link`. At 10 frames a second a minute of screen is 2 to 5 MB | Telegram's document limit is 50 MB |

## What goes where

- **A bug:** the narrated film, with the timestamps of what is wrong, goes to the builder in the issue's comment (the Drive link and the lines) and the issue goes back.
- **An approval:** the person gets the narrated film on Telegram as news of what was built, from the chain's greeting ([idun-chain.md](../../../../../../../../.heimai/paperclip/idun-chain.md)). The demo stays the person's: they go through it themselves, live.
- **No film:** a step without one is not approved, and a film that does not show the step is a bug.

## Private

A film shows the whole screen. Record only the localhost glass in the example Heim, with nothing else open: no real Heim, no chat, no mail. A film that caught something private is deleted, never uploaded.

## Tried

2026-12-07 (HEI-64): story 4.12's language button in the glass at `/example` on localhost (vite, port 5179), Edge driven by Playwright, three claimed steps, a 14-second film, narrated with the computer's voice (0.8 MB), uploaded to the Drive folder in `proof_films:` in `~/.heimai/me.md`, under `HEI-64-language-button/`, `send` dry-run through OpenClaw. Reviewer agents that had not built it found what the builder's own run did not:

- **Take 1:** the film showed the whole desktop with black console windows over the toolbar, so no step could be proven. Fixed: `start --region x,y,w,h` films one part of the screen and every subprocess runs without a window.
- **Take 2:** a region of 1280 x 800 cut the browser off, because Windows' display scaling makes the window larger in pixels than the size asked for. Fixed by filming a region larger than the window (`0,0,1920,1200`) with the browser at 1100 x 700 at the corner; check one frame before relying on a region.
- **Take 3:** steps 1 and 2 supported, with the menu showing English, Swedish and Add language...; step 3 only partly: the button reads SV after choosing Swedish, but the marked word is not shown in the frame. A real note for the story's AC2, which the builder's own run had passed on the label alone.
- **Left:** William Multilingual in `narrate` (after the Azure key), the whole film to a video model, the Drive link from the tool itself (today from Drive), and recording a headless run.
