# What makes a reel travel (research, Nov 2026)

Read before writing a hook, picking a font or a grade, or advising the user how to shoot. Most sources
are creator blogs and tool vendors with unclear methods: treat every number as directional, prefer
Instagram's own pages, and test on the user's own Insights.

## Distribution (what Instagram rewards)

- **Signals:** Mosseri names watch time, likes per reach and sends per reach as the top three; sends
  count more for reaching non-followers ([Social Media Today](https://www.socialmediatoday.com/news/instagram-shares-algorithm-2025/738034/),
  [Buffer](https://buffer.com/resources//instagram-algorithms/)).
- **Originality (official):** own footage, or others' material with meaningful additions such as
  overlaid text that adds context or narrative, counts as original; reposts, watermarks, borders or
  speed changes alone do not, and non-original reels may not be recommended to non-followers
  ([Instagram original content guidelines](https://creators.instagram.com/original-content-guidelines)).
  Our reels qualify: own footage, own grade, own text. Never burn in another app's watermark.
- **First seconds:** the opening must work as a standalone, silent image; no slow fades or logos at
  the start ([Hootsuite](https://blog.hootsuite.com/instagram-reels/), [Sprout](https://sproutsocial.com/insights/instagram-best-practices/)).
  One vendor report claims an unresolved *visual* hook beats a text-only hook for 3-second retention
  ([highstyle.ai](https://highstyle.ai/insights/viral-hook-frameworks)): lead with the strongest image,
  let the text support it.
- **Length:** loop-driven reels sit around 7 to 15 s; breakout POV clips had a median of about 9 s
  with big text from the first frame ([moonb](https://www.moonb.io/blog/instagram-reel-length),
  [Virlo](https://virlo.ai/tiktok-formats/pov)). Completion and rewatches matter more than length.
- **Hook formats wear out** in weeks; rotate wording instead of reusing one template
  ([highstyle.ai](https://highstyle.ai/insights/viral-hook-frameworks)).

## On-screen wording

- **Specific beats generic.** Name a precise, familiar feeling or moment; specific enough that a viewer
  sends it to one friend ([sociable.how](https://www.sociable.how/blog/viral-hooks-for-instagram-reels-2026),
  [captain-hook.ai](https://captain-hook.ai/article/viral-hooks-2026)).
- Patterns that recur: second-person POV ("pov - you ..."; no colon, user rule), "this is for the
  person who ...", a contradiction or reframe, and a two-beat line whose turn lands late ("wait for the
  last line" effect) ([socialmon](https://www.socialmon.ai/blog/60-viral-reels-hooks-with-examples-that-stop-the-scroll),
  [Async](https://async.com/blog/instagram-reels-formats/), [Sendible](https://www.sendible.com/insights/what-does-pov-mean-social-media-marketing)).
- Readable on mute in a glance: about 10 words, 2 lines at most.
- Quotes: short famous lines with credit are low risk; never lyrics or long excerpts of modern poems or
  books ([Ignite](https://www.ignitesocialmedia.com/content-creation/social-media-quotes-music-and-photo-copyrights/)).
  Default to original lines.

## Fonts

- No usage data exists; lists are opinion. Recurring picks: Instagram's own Modern / Classic /
  Typewriter (Typewriter is common in text-post and storytime reels), Montserrat Bold for captions,
  Didot for aesthetic quotes ([Kapwing](https://kapwing.com/resources/about-the-new-instagram-fonts),
  [Blitzcut](https://blitzcutai.com/blog/best-caption-fonts-reels-2026), [Octet](https://octet.design/journal/aesthetic-fonts-for-instagram)).
- Serif is an accent, used large and sparingly; avoid thin weights over moving footage
  ([madegooddesigns](https://madegooddesigns.com/?p=7192)).
- So the font is the user's pick from `66_font_board.py`, on their footage, every time.

## Editing and transitions

- Transitions should clarify a reveal or change, not decorate; overuse reads cheap
  ([CapCut](https://www.capcut.com/create/instagram-reel-transitions-viral-edit-tips)).
- Slow pacing works when deliberate; slow motion only from real high-frame-rate footage (slowed
  30 fps stutters); add text last, after the cut is locked ([Lilach Bullock](https://www.lilachbullock.com/instagram-reels-editing-steps/),
  [Getty VisualGPS](https://www.gettyimages.com/visualgps/creative-trends/wellness/capturing-slow-living-in-slow-motion)).
- Cinematic basics: slow push-ins, soft dissolves, the grade carrying the mood
  ([CapCut](https://www.capcut.com/resource/cinematic-video-editing)).

## Grading and LUTs

- Start from a neutral, camera-correct base, then a creative look at partial strength; protect skin
  in the red/orange range ([Filmora](https://filmora.wondershare.com/video-creative-tips/instagram-reels-travel-vlog-luts.html)).
  This is what the pipeline already does: measured camera-match base LUT, then the Look 2 LUT.
- Trends split three ways (bold, moody, realistic); film emulation and warm natural looks stay
  popular for travel; teal-orange is still common ([Beverly Boy](https://beverlyboy.com/film-technology/color-grading-trends-in-2025-bold-moody-and-realistic-looks/),
  [Presetpro](https://www.presetpro.com/best-free-luts-color-grading-2026/amp)). The user approved Look 2
  and rejected a darker "punchy" finishing grade (2026-11-27).
- Grain: coarse grain gets worse after Instagram's compression; keep any grain fine or skip it
  ([Lilach Bullock](https://www.lilachbullock.com/fix-instagram-reels-quality-dropping-after-upload/)).
  Smooth skies band: keep 10-bit until the final encode (pipeline rule).

## Shooting advice for the user (iPhone)

- **ProRes is not needed for reels.** HEVC Apple Log (10-bit 4:2:0) gives nearly all of Log's grading
  latitude at about 1/30 of ProRes Log's size (about 200 MB vs 6 GB per minute at 4K30); ProRes Log
  only pays for heavy grades or paid work ([presetcurator](https://presetcurator.com/apple-log-vs-apple-log-2/),
  [Sandmarc](https://www.sandmarc.com/blogs/iphone-filmmaking/prores-for-mobile-filmmaking-unlocking-the-full-potential-of-iphone-video)).
- Recommended: 4K 30 fps HEVC, HDR on or off (the pipeline handles both), or Apple Log in HEVC when the
  user wants the most grading room (the pipeline then applies Apple's official Log LUT, confirmed
  Log only). 4K 60 fps for shots meant for gentle slow motion.
- Hold each shot 10 s or more, steady (tripod, gimbal or braced), exposure locked; golden hour; leave
  calm space (sky, water) where text can sit.

## Delivery

- Pipeline export: 1080x1920, 30 fps, SDR BT.709. Third-party guides agree (1080, 30, SDR, "Upload at
  highest quality" on) ([Postflow](https://thepostflow.com/?p=8367), [KineMaster](https://kinemaster.com/blog/optimize-for-instagram-reels)).
- Meta's own Edits page suggests exporting 2K, HDR, 60 fps for best quality
  ([Instagram](https://creators.instagram.com/blog/best-camera-settings-instagram-reels)). Measured here
  (2026-11-25): from a 30 fps reel, Edits' 60 fps export repeats frames unevenly for almost no quality
  gain, so keep FHD 30 SDR High unless the source is real 60 fps. 2K and HDR exports are untested.
- Real HDR on Instagram needs HLG; PQ uploads play as flat SDR ([Postflow](https://thepostflow.com/?p=8367)).
