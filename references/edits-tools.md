# Edits (BaselMac) MCP tools

Read this before driving the Edits app through its MCP server (`edits`). Found on 2026-11-25
against schema `2026.10.19-1` by calling the tools, not from documentation. Re-check with
`getCapabilities` (its `schemaVersion`) and `appState` (its `availableActions`) if anything
below fails: the tool set and its wording change between app builds.

## Connection and screens

- Server `edits` connects directly over HTTP (no bridge). If its tools are missing, check the
  session's connectors before anything else.
- **The tool set follows the app's screen.** On **home**, 32 MCP tools: projects, catalogs,
  import. On **editor** (a project open), about 280. Opening a project does not add the editor
  tools to a running session: reconnect `edits` or start a new session after it opens.
- `appState` returns `screen` (`home` / `editor` / `loading`) and every action for that screen
  with its category and description. It is the fastest full inventory.
- Home-only tools (gone in the editor): `duplicateProject`, `duplicateViaMcomp`, `exportMcomp`,
  `importMcomp`.
- In `appState` but **not exposed as MCP tools**: the input actions (`tap`, `double-click`,
  `right-click`, `drag`, `synthDrag`, `synthTap`, `keystroke`, `scroll`, `magnify`) and
  `stream/config`, `stream/stop`.
- Named in tool descriptions but **not present** in this build: `transcriptJumpCut`,
  `createVersion`.

## Conventions (`getCapabilities`)

| Item | Rule |
|---|---|
| Time | Seconds on the composition timeline. `*SourceSeconds` = source-asset seconds, `*Ms` = ms |
| Canvas | Normalized 0–1, origin top-left, +y down; x/y is the element's **centre** |
| Rotation | Degrees clockwise |
| Colour | `#RRGGBB` or `#RRGGBBAA` |
| Volume | Linear gain 0–10 (1 = unity / 0 dB, 10 = +20 dB). `setSound` takes dB instead |
| Ids | Element, track and alias ids are UUIDs: get them from `clips`, `elements`, `tracks`, `mediaBin` |

Built-in recipes: animated title = `addText` → `applyTextPreset` → `setTextAnimation`;
graded clip = `listCatalog` → `applyFilter`; beat-synced cut = `beatMarkers` → `splitClip`/`splitAt`.

## Catalogs

Discover with `listCatalogKinds`, `listCatalog {kind, query?, category?, limit?, cursor?}`,
`getCatalogItem`. Apply with the tool and parameter shown.

| Kind | Count | Apply with | Applies to |
|---|---|---|---|
| transition | 52 | `addTransition.filterId` (`normal` removes) | video boundary |
| videoEffect | 147 | `applyEffect.effect` (`none` clears) | video |
| filter | 81 | `applyFilter.filter` (`normal` clears) | video |
| lut | 16 | `applyLUT.table` | video, adjustment layer |
| textAnimation | 77 | `setTextAnimation.animation` | text |
| textPreset | 36 | `applyTextPreset.name` | text |
| captionStyle | 39 | `setCaptionStyle.style` | captions |
| speedCurvePreset | 8 | `setSpeedCurve.preset` | video |
| font | 371 | `setTextFont.family` | text |
| emphasisStyle | 5 | `setEmphasis.style` (e.g. `backgroundPill`) | text |
| maskShape | 5 | `setMask.shape` | element |

Remove or re-weight one applied item without undoing other work: `removeCatalogItem`,
`updateCatalogItem` (intensity), by instance id from `getElement`.

**Built-in LUTs** (all log → Rec.709; pass the `protoName` as `table`, case-insensitive):
`APPLE_LOG_TO_REC709`, `APPLE_LOG_2_TO_REC709`, `CANON_CLOG_TO_REC709`, `CANON_CLOG2_TO_REC709`,
`CANON_CLOG3_TO_REC709`, `DJI_DLOG_TO_REC709`, `DJI_DLOGM_TO_REC709`, `FUJI_FLOG_TO_REC709`,
`FUJI_FLOG2_TO_REC709`, `PANASONIC_VLOG_TO_REC709`, `PANASONIC_VLOGL_TO_REC709`,
`SONY_SLOG2_SGAMUT_TO_REC709`, `SONY_SLOG2_SGAMUT3_TO_REC709`, `SONY_SLOG2_SGAMUT3CINE_TO_REC709`,
`SONY_SLOG3_SGAMUT3_TO_REC709`, `SONY_SLOG3_SGAMUT3CINE_TO_REC709`.
There is **no Samsung Log or Insta360 I-Log LUT**: use `importLUT` with a `.cube` from `~/Movies`,
or convert in the ffmpeg pipeline before import.

**Speed curve presets**: `MONTAGE`, `HERO`, `BULLET`, `JUMP_CUT`, `FLASH_IN`, `FLASH_OUT`, `RAMP`,
`STROBE` (exact case).

## Gotchas

- **Sandbox paths.** `importMedia`, `importToMediaPanel`, `importLUT` (and in practice any import)
  only reach bundled assets, files the user picked in the app, or `~/Movies`. Stage files under
  `~/Movies/…` first; failures name the cause.
- **Export.** `setExportSettings`: the first call must set all five of `resolutionType`
  (`720p`/`HD`=1080/`2K`=1440/`4K`=2160, short edge), `aspectRatio` (`nineBySixteen`…), `quality`
  (`Low`/`Med`/`High`, bitrate tier), `dynamicRange` (`SDR`/`HDR`) and `frameRate` (24/30/60),
  or it fails and changes nothing. `frameRate` there only changes bitrate; the file keeps the
  project rate (`setCanvas` changes that). **HDR export is HLG only**: no HDR10 or Dolby Vision.
  Then `export {path}` and poll `exportStatus` (`cancelExport` to stop).
- **Placement.** `addMedia` puts video at the cut nearest the playhead and moves the playhead.
  For exact placement: `importToMediaBin {path}` → alias id → `addMediaPanelItemsToTimeline`
  with `atEnd`, or `startTime` (new overlay/audio track), `sourceIn`/`sourceOut` (one alias only).
  Main-track clips of another shape are zoomed to fill unless `fill:false`; a landscape clip in a
  9:16 frame stays whole and returns `fillsCanvas:false` with the `fillScale` it needs.
- **Ripple.** The main video track is `magnetic`; trims and speed changes shift later clips.
  Edits return `shifted` / `alsoChanged`: read them. `rippleState`/`setRippleTiers` control this.
- **Deprecated, refused (crashed the app):** `dragSpeedPanelCurve`, `selectSpeedPanelPreset`.
  Use `setSpeedCurve {id, preset}`.
- **"(was stub)" descriptions** (music library, sound-effect edits, voiceover, `cropClip`,
  `applyAdjust`, `trimClip`, …) say they are now real; they were not exercised here. Prefer the
  canonical tools (`setCrop`, `setColorGrade`, `trim`) and verify results with `getElement` or a
  frame render.
- `seek` takes `seconds`, not `time`.
- `relinkMedia` cannot be undone.
- Long jobs (`reverseClip`, `generateCaptions`, `transcribeClip`, `processAudio`) can outlive the
  request: poll with `jobStatus`, `operationEntries`, or `previewVideoStatus` for renders.

## Tools by task (editor screen)

### Inspect the project
`state` (time, duration, clip boundaries, selection), `getCanvas` (px, aspect, fps),
`projectDynamicRange`, `tracks`, `clips`, `elements` (filtered, paged), `getElement`,
`transitions`, `mediaBin` (assets with codec and dynamic range), `mediaStatus`, `title`.

### Look at frames (look, don't guess)
- `frameSheet {id?, times?, columns?, cellWidth?}`: labelled contact sheet, inline + PNG. No id =
  the rendered edit; one or several clip/library ids; times in timeline or source seconds.
- `captureFrame`: exact composited frame at the playhead (export pipeline).
- `previewVideo {startSeconds, durationSeconds ≤10, frameCount ≤12, maxWidth, includeClip, aliasId?}`
  → `resultId`; poll `previewVideoStatus`, fetch `previewVideoFrames`.
- `sampleFrames`, `captureSourceFrames`: raw source frames, no transform or effects.

### Media and metadata
`importToMediaBin`, `addMediaPanelItemsToTimeline`, `addMedia`, `importMedia`, `addLibraryMedia`,
`addOverlay` (PiP), `addGif`, `replaceElementMedia`, `relinkMedia`, `searchMedia`,
`getMediaPanelItems`, `openMediaManager`, `probeMedia` (duration, streams, fps),
`clipMetadata {id}` (date/time shot, **GPS**, camera and lens, resolution, fps, codec, HDR, audio).

### Analysis (AI and signal)
- Shots: `detectShots` (exact cut times, dissolves), `detectCuts` (cuts grouped by angle).
- Subjects: `detectSubjects` (faces/people boxes, per-shot track ids), `trackObject {prompt}` (SAM 3),
  `describeClip` (captions, topics, vibes, aesthetic score).
- Speech: `transcribeClip` (word timings, no captions added), `findPauses`, `quietPoint`.
- Audio: `audioLevels`, `loudness` (LUFS, peaks), `audioSpectrum` (hum/whine), `audioOnsets`
  (hits + tempo), `audioChords`, `beatMarkers`, `addBeatMarker`, `removeBeatMarker`, `setBeatDensity`.

### Cut and arrange
`split`, `splitAt {id, times}` (many cuts, one undo), `splitClip` (midpoint), `trim {id, side, deltaSeconds}`,
`trimStart`, `trimEnd`, `trimClip`, `slipClip`, `move`, `reorderClip`, `moveToLayer`, `duplicate`,
`delete`, `copy`/`cut`/`paste`, `select`, `selectById`, `selectAll`, `selectTimeRange`,
`clearSelection`, `convertToOverlay`, `convertToMain`, `setLayerVisibility`, `undo`, `redo`, `saveProject`.

### Framing (9:16)
- `autoReframe {ids?, subject: largestFace|largestPerson|center|heading|{trackId}, motion: static|follow, wideShotPolicy: crop|stack2, follow, lookAhead}`.
  `heading` keeps the trail ahead in view for POV footage (rides, walks).
- `setTransform`, `setTransforms` (batch), `getTransform`, `setTransformKeyframes {id, keyframes: JSON [{time, x, y, scale, rotationDegrees}]}`
  (clip-relative times), `setTransformKeyframe`, `removeTransformKeyframe`, `getTransformKeyframes`,
  `setKeyframeEasing`, `setCrop` (normalized rect), `clearCrop`, `setMask`, `setFlip`, `splitScreen`.
- Project: `setCanvas {aspect: 9:16|16:9|1:1|4:5, frameRate: 24|30|60}`, `setAspectRatio`, `setFrameRate`.

### Colour
- `applyLUT {table, id?}`, `importLUT {path, id?}`, `addAdjustmentLayer`.
- `setColorGrade {id, exposure ±2, contrast, highlights, shadows, whites, blacks, brightness, clarity, vibrance ±1, saturation 0–2, temperature/tint ±100}` (merges).
- `setColorWheel`, `setHSL`, `setCurve`, `getColor`, `applyFilter`, `applyEffect`.
- `setProjectDynamicRange {range}` (SDR/HDR) and confirm with `projectDynamicRange`.

### Speed and time
`setSpeed`, `setSpeedCurve {id, preset}`, `setReversed`, `reverseClip`, `cancelReverse`.

### Transitions
`addTransition {fromId?, toId?, filterId, durationSeconds}`: omit `fromId` for a start fade,
`toId` for an end fade. `listTransitionsCatalog` for ids.

### Text and titles
`addText {text, atSeconds?, duration?, style?}`, `editText`, `setTextPosition`, `setTextStyle`
(size, bold, italic, colour, alignment, letter spacing, box width), `setTextFont`, `applyTextPreset`,
`setTextAnimation`, `setEmphasis`, `addShape` (box or scrim behind text), `addSticker`,
`createTextSticker`, `addStickerFromCutout`, `setOpacity`, `listFonts`, `importAccountFont`.

### Captions
`generateCaptions {source: video|voiceover|importedAudio|all, language?, style?, targetLanguage?}`,
`captions`, `editCaption`, `splitCaption`, `mergeCaptions`, `deleteCaptions`, `setCaptionStyle`,
`setCaptionHighlightColor`, `setCaptionHighlights`.

### Audio, music and sound effects
- Clip audio: `setVolume`, `getVolume`, `setSound`/`getSound` (dB + Voice Enhance), `setFade`,
  `setDucking`, `muteTrack`, `unmuteTrack`, `extractAudio`, `processAudio` (EQ, notches, voice
  isolation, loudness normalisation), `sampleOutputLevel`.
- Music: `listMusicTracks {query?, license: any|royaltyFree|licensed}`, `searchMusic`,
  `getMusicTrackDetails`, `previewMusicTrack`, `addMusicTrack`, `addSongToComposition`,
  `trimMusicClip`, `replaceAudio`, `removeMusicTrack`, `licensedMusicStatus`.
  Licensed tracks may not be usable on Instagram: check `license` before choosing.
- Sound effects: `searchSoundEffects`, `listSoundEffects`, `previewSoundEffect`,
  `addSoundEffect {effect}` (at the playhead), `dragSoundEffectTrack`, `splitSoundEffect`,
  `muteSoundEffect`, `replaceSoundEffect`, `deleteSoundEffect`.
- Voiceover / TTS: `listTTSVoices`, `applyTextToSpeech`, `startVoiceoverRecording`… (needs the mic;
  avoid in automated runs), teleprompter tools.

### Playback
`seek {seconds}`, `play`, `pause`, `togglePlayback`, `playFromStart`, `step`,
`jumpToNextClip`, `jumpToPreviousClip`, `getLoop`, `setLoop`.

### Export
`setExportSettings` → `export {path}` → `exportStatus` (see Gotchas).

### UI panels (rarely needed)
`tools`, `selectTool`, `dismissTool`, `scrollToTool`, `showAdjust`, `openVolumePanel`, `speedPanel`,
`valueFields`, `editValueField`, `getToast`, `dismissToast`, zoom (`getZoom`, `setZoom`).

## Where Edits fits the travel-reel pipeline

The ffmpeg/Python pipeline stays the master for colour management, 360 reframing, shot repair and
the final 10-bit-to-8-bit encode. Edits is useful for quick assembly and review:

| Skill phase | Edits tools |
|---|---|
| Catalogue (GPS, time, camera) | `clipMetadata`, `probeMedia` (cross-check exiftool) |
| Contact sheets / look | `frameSheet`, `captureFrame`, `previewVideo` |
| Shot selection | `detectShots`, `describeClip` (aesthetic score), `detectSubjects` |
| Reframe to 9:16 | `autoReframe` (`heading` for ride POV), `setTransformKeyframes` |
| Log to Rec.709 | `applyLUT` (Apple Log, DJI D-Log/D-Log M); Samsung and Insta360 need `importLUT` or the pipeline |
| Beat-synced cuts | `listMusicTracks` → `addMusicTrack` → `beatMarkers` → `splitAt` |
| Captions and titles | `addText` + `applyTextPreset` + `setTextAnimation`; `generateCaptions` for speech |
| Delivery | `setExportSettings` (`4K`/`HD`, `nineBySixteen`, `High`, `SDR`) → `export` |

Reference project seen during discovery: "Example project", 1440×2560 (9:16), 60 fps, SDR,
25.18 s, 12 main-track clips, 2 overlay tracks, 2 audio tracks. Nothing in it was changed.
