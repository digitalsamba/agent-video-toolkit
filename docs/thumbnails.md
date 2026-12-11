# Thumbnails: what is known, and how sure anybody is

Read this before `/thumbnail`. It sorts what is said about YouTube thumbnails by how good the evidence is,
checked on 2026-12-11. Most advice on the subject is folklore; the short list that is not is at the top.

## What YouTube itself says (strong)

- **The thumbnail and the title are one thing.** YouTube tests them together and its guidance treats them as a pair: a searchable title for viewers who arrive by search, an intriguing one for browse. Don't spend the
  thumbnail repeating the title. ([tips](https://support.google.com/youtube/answer/12340300))
- **The measure is watch time, not clicks.** Studio's Test & compare (its help page now calls it A/B testing titles and thumbnails) picks its winner on watch time share. A
  thumbnail that wins the click and loses the viewer in ten seconds loses the test, so it has to promise what the
  video delivers. ([Test & compare](https://support.google.com/youtube/answer/16391400))
- **Click-through rate only compares within one traffic source.** Search gives fewer impressions at a higher rate,
  Home the reverse, and the rate falls as a video reaches more people. Half of all channels and videos sit between
  2% and 10%, and a video under 100 views swings wider.
  ([impressions and CTR](https://support.google.com/youtube/answer/7628154))
- **A test on little traffic rarely concludes.** Test & compare runs up to two weeks and often ends "inconclusive"
  for want of impressions; variants that look alike take longer. Test large differences.

## What studies say (mixed: correlational, and mostly from vendors selling a tool)

- **Faces.** One study of 300,000 standout videos found a face made no difference below about 200,000 subscribers
  ([1of10, 2026](https://1of10.com/blog/what-actually-makes-a-youtube-video-go-viral-in-2025)); another found
  faces on 69% of 500 breakout thumbnails from larger channels and said itself that this is what they used, not
  what caused it ([vidIQ, 2026](https://vidiq.com/research/youtube-thumbnail-study/)). In that one study a
  small channel did no worse without one.
- **Words.** The first study found thumbnails with text got about a fifth fewer views and that none, or under ten
  characters, did best. The second found text on 72% of breakouts, five words at the median. Fewer is the safer
  reading; nothing supports a fixed number.
- **Light and dark.** Brighter did better across all of YouTube in the first study, while developer tutorials are
  nearly all on dark grounds. Unsettled.

## Folklore (no data found)

Shocked faces, arrows and circles, "three words at most", a click-through target to aim for, fixed colour rules,
and the claim that a thumbnail gets twice the title's attention. Use any of them if it suits the picture. Don't
cite them as rules.

## What a search page in a tutorial niche looks like

Looked at on 2026-12-11: the top 16 results for a search naming two developer tools. None was a card of type
alone. About 14 showed the tools' logos, large. About 12 showed a face. Words ran two to four. The channels
without a face all showed something concrete: the finished render with two words over it, a real screenshot with
an arrow at the one number that matters, a prompt beside the video it made. This is what viewers choose between,
not a measurement of what they click.

## What to do

1. **Show the result.** A frame of the finished video, the real screen, the picture the tool made. A card of type
   is the one thing nobody else on the page is showing, and in the one study above that measured text, thumbnails with
   more of it had fewer views (a correlation, not a cause).
2. **Name the tool in the picture** when the title names it: its logo, large, or its name as the two words. A
   viewer who searched for a tool is checking that this video is about it. Ideogram cannot draw a real logo, so
   lay the real one on afterwards (an SVG or PNG from the tool's own press kit, under its terms).
3. **Let the title carry the search and the thumbnail carry the outcome:** a number, a cost, a time, the thing
   made. Never the title again.
4. **Give a series one constant and change the rest.** One recurring figure or frame (a character, a layout) so a
   returning viewer knows the channel, and a picture and ground that differ from the last episode's so two
   videos side by side are not taken for one.
5. **Judge it small, among its neighbours.** Scale it to 320 pixels wide and set it beside the thumbnails that
   rank for the search you want. If it disappears on a dark page, change its lightness, not its hue.
6. **Read the numbers by source.** Search click-through and watch time per impression say whether the thumbnail
   and title match the search. The overall rate mixes sources and says little.

## Testing with little traffic

- The YouTube Analytics API has refused thumbnail impressions and click-through when asked
  (`youtube_stats.py` reports it when it does). Get them from Studio: Analytics, Advanced mode, Content, with
  impressions and click-through rate by traffic source, exported.
- Telling a 4% rate from a 6% rate takes about 1,900 impressions for each variant (at the usual 5% significance and 80% power). A video with a few hundred
  impressions cannot settle anything alone.
- Run Test & compare on the two or three videos with the most impressions, with two variants that differ a lot (a
  text card against the result with the tool's logo), and expect "inconclusive".
- Or change the whole back catalogue to the new style on one day and compare 28 days before with 28 days after,
  search click-through pooled across the videos.
- Or alternate two styles across new episodes for a month or two.
- Before any of it, the free check: both candidates on a mock of the search page, shown to a few people who would
  search for it, with one question: which would you click?
