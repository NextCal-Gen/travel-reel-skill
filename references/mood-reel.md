# Mood reel (quote reel)

A short in-between post for weeks without a trip: 1 to 3 calm shots, a slow cinematic move, one
relatable line of text, about **10 seconds**, built to loop. Same pipeline as a travel reel, fewer
phases. Use it when the user asks for a mood, quote, aesthetic or "single" reel, or hands over a few
clips with a line to put on them.

## What the format needs (research, Nov 2026)

- **Short and looping.** Loop-driven reels sit around 7 to 15 s, and breakout POV clips had a median of
  about 9 s with big text from the first frame. A loop gets rewatched without the viewer noticing.
- **Sends.** Instagram names watch time, likes per reach and sends per reach as its top signals, with
  sends weighted more for reaching non-followers. The line should be specific enough that someone
  sends it to a friend ("this is so you").
- **Muted viewing.** The line must be readable from the first second, short (about 10 words, 2 lines
  at most) and centred in calm sky or water, not over detail.
- **Picture.** Slow push-ins, soft dissolves, restrained or no slow motion; the grade does the mood work.
- Sources: moonb.io and reloop.so on reel length; virlo.ai on POV formats; Social Media Today and
  Buffer on Mosseri's ranking signals; Async and Sendible on POV / relatable text. Mostly marketing
  blogs, so treat the numbers as directional.

More detail and sources for everything below: `references/reel-research.md`.

## Writing the line

- **Specific beats generic.** Name one precise, familiar moment or feeling, specific enough that a viewer
  sends it to one friend. Test every option: "who exactly would someone send this to?" No answer, rewrite.
- About 10 words, 2 lines at most, readable in a glance on mute. Lowercase is fine.
- Patterns to rotate (hook formats wear out within weeks; never reuse one across consecutive reels):
  - **pov:** "pov - you finally took the long way home" (no colon, user rule)
  - **naming the viewer:** "this is for the one who still stops for every sunset"
  - **contradiction / reframe:** "we didn't get lost - we just stopped needing the map"
  - **quiet specific observation:** "the chai tastes better when the road was long"
  - **two-beat turn:** a setup on screen from the start, the turn appearing about 4 s in (two rows in
    `overlays.csv`, second row with its own `zone` under the first). The late turn rewards watching on.
    Each row picks its colour from its own background: check `assets/overlay_report.csv`, and if the two
    rows differ, move the second row's `zone` until both land on the same colour.
  - **Hinglish** versions of any of these, when the user chose Hinglish.
- Avoid travel clichés ("wanderlust", "not all who wander", "collect moments not things"), generic
  inspiration, and any line that needs the audio to make sense.
- If the user wants a CTA, phrase it as a send: "send this to the friend who ..." (never a colon).

## Kickoff (replaces the travel kickoff; one batch)

1. **The line:** the user's own / Claude drafts about 5 original options in three tones (calm,
   POV or relatable, Hinglish) / a famous quote. Famous quotes only short, credited, with the
   attribution verified; never song lyrics, never long excerpts of modern poems or books.
2. **Language:** English, Hinglish (Roman script) or Hindi (Devanagari; system font Kohinoor
   Devanagari, check glyphs before use).
3. **Shots:** which clips, if the user has a preference; else Claude proposes 1 to 3.
Audio stays **none** (the user adds music in Instagram Edits). No CTA unless asked. Facts on screen
follow the normal research rules. Copy rules from `CLAUDE.md` apply (no colons: "pov - ..." not "POV:").

## Phases

1. **Phases 1 to 3 as usual** (identify every clip, input transforms, diagnostics; repairs only when a
   diagnostic triggers). Camera-holder privacy as usual.
2. **Look:** the standing default look (Look 2). **No extra darker or "moody" grade by default**: a
   darker, punchier finishing LUT was tested on 2026-11-27 and rejected. Only build one if the user asks.
3. **Shot pick (Phase 5, re-weighted):** calm and stable, strong light, a clear quiet area for text
   (sky, water, soft background), gentle motion in frame. **The first shot is the strongest image**:
   the first frame must stop a scroll on its own, silent, before any text is read. "Stands alone" and
   "room for text" outweigh energy. Show the ranked shortlist.
4. **Edit (EDL as usual, `23_edl.py`):** total **10 s** (9.5 to 10.5).
   - 1 shot: one continuous 10 s shot.
   - 2 shots: about 5.25 s each with a 0.5 s dissolve.
   - 3 shots: about 3.7 s each with 0.5 s dissolves.
   - Motion: slow push-in across each shot via keyframes (flat: zoom 1.00 to 1.05; 360: h_fov
     about 76 to 72), or a gentle drift. No spins, whips or speed ramps. Slow motion only from native
     high-frame-rate sources, never twice.
   - Assemble with `60_assemble.py <ver> --mute --dissolve 0.5 --loop-dissolve 0.6` (the last
     0.6 s dissolves into the reel's own first frame, so it loops). A dissolve shortens the reel by its
     length: plan shot lengths so the total lands at 10 s.
5. **Font gate (🛑):** `66_font_board.py "<the line>"` on the assembled timeline (no text yet) writes
   `assets/font_board.jpg`: the line in twelve styles (minimal, bold_sans, spaced_caps, geometric, hand,
   typewriter_mono, editorial, clean, headline, serif_italic, title, hook) with measured placement and
   contrast. The user picks the style by eye; never assume one (Instrument Serif italic was judged not
   aesthetic on the first demo).
   Also offer the entry animation: `step_fade` (calm, default), `slide_up`, `flip_in`, `typewriter`
   (short lines only; pairs with `typewriter_mono`), `fade_rise`, `blur_in`; and the exit: `drift_out`
   (words rise and blur away over the last 0.7 s, a clean lead into the loop) or the default `fade`.
   **When a text shot has blue sky and white cloud, also offer text behind the clouds** (`97_behind_cloud.py`,
   SKILL.md Phase 8): bold caps that rise slowly out of the cloud and stay tucked behind it. Approved on the
   airplane reel (Archivo Black; black on the light take-off sky, near-white above the clouds; slow smooth
   rise). Its own board (`--board`) replaces the font board for that line. For a two-beat line it shows the
   beats one at a time (part 1 rises, leaves, then part 2), one per shot, each colour picked for its sky.
6. **Text:** one row in `assets/overlays.csv` (two for a two-beat line): on screen from 0.3 s, the first
   words readable by about 0.5 s, gone about 0.7 s before the end (before the loop dissolve); chosen
   `style`, `anim` and `exit`. Run `93_text_sfx.py <ver> --board`,
   then the full render.
7. **Rough cut gate (🛑), then final export** (`80_export.py`) **plus the clean version** (no text; unless the standing defaults limit exports, Phase 12),
   as for any reel with text. Hand-off: the user adds the song in Edits and exports there at FHD,
   30 fps, SDR, High (`references/edits-tools.md` in the project, if present).

## Shooting checklist (give it to the user when they plan to film for one)

- iPhone: 4K 30 fps HEVC, HDR on or off; Apple Log in HEVC for the most grading room. ProRes isn't
  needed (Instagram recompresses everything; HEVC Log keeps nearly all the latitude at about 1/30 the size).
- 4K 60 fps only for shots meant for gentle slow motion.
- Each shot 10 s or more, steady (tripod, gimbal or braced), exposure and focus locked, no zooming.
- Soft directional light (golden hour, open shade); leave calm sky or water where the line can sit.
- A few slow, simple moves (push-in, slide, tilt) and a few locked-off frames; something gently moving
  in frame (water, leaves, people walking) beats a static postcard.
- The camera holder stays out of frame, as always.

## Checks before showing the rough cut

- Total 9.5 to 10.5 s; the last frame matches the first (loop) or the reel ends on a clean hold.
- The line is fully readable by 1.5 s and stays at least 6 s; worst-frame contrast passes
  (`assets/overlay_report.csv`); no colon; lines no wider than the safe area.
- The camera holder never appears.
