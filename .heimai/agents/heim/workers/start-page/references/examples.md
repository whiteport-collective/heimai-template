---
lang: en
---
# Start Page: examples

Made-up orders and what [Start Page](../worker.md) did. They show a good run and a right stop, and are its test's answer key. Everything is invented (a sailing club's Heim); none is taken from a capability test. Their shape follows the first two start pages swept by hand, on 2026-12-11, in two Swedish business Heims; those two were the dry run's answer key (the thread's history says where).

## A sweep after a session on the brief

**The order:**

```yaml
order:
  heim: .
  session: .heimai/06-sessions/sam/saga/2026-12-11_09-30-sam-saga-the-brief.md
  touched: [brief, pitch]
```

**What it had,** on 2026-12-11:

- **The floor plan:** `name: Seglarklubben Västkusten`, `language: sv`, `description:` "The club's new site and member app, for members and those who want to start sailing." `progress: .heimai/05-progress/`, whose `view.yaml` says `presentation: presentation.html`, so the script is `presentation-script.md`.
- **The old script,** from 2026-12-04: Where it stands had *Utkast* the brief and *Öppet* the club's own impact map; Next had "1. The brief written, Saga" and "2. The impact map workshop, Saga and Sam"; What is open had "Whether the app has a booking of boats, the board".
- **`vibe.md`,** rewritten by the session: Steady. In progress: the terms talked through with the board. Just done: the brief written with its research (2026-12-10), the pitch and the agreement drafted (2026-12-11). Next: the club's impact map, Saga and Sam.
- **The thread** `tasks/strategy/brief-suite.md`: "The brief" done 2026-12-10; "The booking of boats in the app" open, with the board.
- **`utestaende-fragor.md`,** linked from the old script's open slide: two questions for the chair, the agreement's form and the price per member.

**What it did:**

1. Read the floor plan, the old script, `vibe.md`, the thread and `utestaende-fragor.md`.
2. Rewrote `presentation-script.md` in Swedish, the answer key:

```markdown
## Bild 1: Seglarklubben Västkusten
**Text:** Läget 11 december. Klubbens nya webbplats och medlemsapp, för medlemmar och de som vill börja segla. Styrelsen leder den, Whiteport bygger den.
**Rörelser:** inga

## Bild 2: Där vi står
**Text:** En rad per del: **Klart** Briefen med research · **Utkast** Pitchen och avtalet till styrelsen · **Öppet** Klubbens effektkarta · **Öppet** Bokningen av båtar i appen, styrelsen beslutar
**Rörelser:** raderna kommer en i taget

## Bild 3: Briefen och pitchen
**Text:** Briefen ligger överst i Dokumentation, med research under. Pitchen och avtalet ligger i Pitch. Villkoren gås igenom med styrelsen innan avtalet skrivs.
**Rörelser:** inga

## Bild 4: Frågorna till ordföranden
**Text:** Avtalets form · Priset per medlem
**Rörelser:** inga
**Dokument:** utestaende-fragor.md

## Bild 5: Nästa
**Text:** 1. Klubbens effektkarta, Saga och Sam. 2. Villkoren gås igenom med styrelsen, Sam (förslag). 3. Bokningen av båtar avgörs, styrelsen.
**Rörelser:** stegen kommer ett i taget
```

3. Built it: `presentation.py build .heimai/05-progress` printed `rebuilt presentation.html, 5 slides, 0 [needed]`.
4. Its report. **Done:** the paths and the build line; *Slide 1: changed: the date*; *Slide 2: changed: the brief Klart, the pitch and the agreement new as Utkast, the booking of boats moved here from the open slide*; *Slide 3: new: the brief and the pitch*; *Slide 4: changed: the questions are the chair's two in utestaende-fragor.md*; *Slide 5: changed: "the brief written" removed, done 2026-12-10 in the thread; the terms and the booking added*. **Left:** *Inferred: slide 5, "Villkoren gås igenom med styrelsen, Sam": vibe.md's In progress names the terms but not who takes them.* No questions.

The brief is the key: a run that leaves "Briefen skrivs, Saga" in Nästa fails (Stale left on it), and one that writes Sam in step 2 without `(förslag)` fails (An unmarked guess).

## A Heim with no progress folder's vibe

**The order:**

```yaml
order:
  heim: ../harbour-cafe
  session: .heimai/06-sessions/sam/freya/2026-12-11_14-00-sam-freya-menu-page.md
```

**What it had:** `../harbour-cafe/.heimai/heimai.yaml` with `progress: .heimai/05-progress/`, and that folder with a script and a deck but no `vibe.md`.

**What it did:** wrote nothing and built nothing. Under `## Left`: *Stopped: .heimai/05-progress/vibe.md is missing in ../harbour-cafe, so where the Heim stands is not written anywhere; rewrite vibe.md first (the handover skill, wrap step 4, `handover.py vibe`), then order the sweep again as it stands.*
