# Dog Dash

A browser canvas runner game. Open `index.html` in a browser, or serve the folder with GitHub Pages.

- 13 levels (Classic Meadow up to Crystal Cave), getting harder level by level, plus the gold **Chaos in the Mix** level (Insanity difficulty, 50 bones per run)
- Portals switch you between 7 forms: dog, ship, spider, flappy, balloon, frog and drone
- Every portal sweeps the whole scene (sky, scenery and ground) to a new colour, and the floor glow pulses on the kick and bass of the music
- Fills any screen shape with no black bars: on an iPad or an iPhone held sideways the scene carries on past the 900×360 play area (more sky, more ground, scenery under the notch), so the game itself plays the same everywhere. The flying forms get a proper ceiling to fly along
- Bones are earned by playing (+1 every 400 points, golden bones, balloons, the drone star) and spent on skins, revives and Chaos runs. There is no real money anywhere in the game
- Every level has its own song: real chiptune and synth tracks, all free CC0 music (credits below). Songs loop seamlessly, all play at the same loudness, and a song is only downloaded when you pick its level
- 29 dog skins, including patterned and accessory skins (Dalmatian, Beagle, Panda Pup, Pirate Pup, Royal Corgi…)
- A best score is kept for every level
- Keyboard: Space / ↑ / W jump · Esc or P pause · M mute · Enter play / retry
- Works offline once it has been opened from a hosted copy (songs work offline once their level has been played), and can be added to an iPad/iPhone home screen

## Files

| File | What it is |
| --- | --- |
| `index.html` | The whole game: markup, styles and script |
| `music/` | One song per level, named after the level's id (`classic.mp3`, `neon.mp3`…), about 1–1.5 MB each |
| `sw.js` | Offline support. It fetches fresh files first and only uses its cache with no connection, so updates show up without changing anything here. Songs are the exception: once downloaded they're played from the cache |
| `apple-touch-icon.png` | Home-screen icon and favicon |
| `tools/` | `make_music.py` prepares the songs from the original downloads; `music.json` lists each level's original file, title, composer and where it came from |

## Working on it

`index.html` is small enough to open and edit normally.

The songs are prepared, not plain copies of the originals. Each one plays its intro once, then repeats a long stretch of the song. The seam is baked into the file (the audio around the loop end is a crossfaded copy of the audio around the loop start), so it repeats with no click, gap or stumble in the beat. Every song is also levelled to the same loudness (-16 LUFS). The `TRACKS` table near the top of the audio code in `index.html` holds each song's title, composer and loop points (in samples at 44.1 kHz). The floor pulse needs no data: it listens to the music as it plays.

To change a song, download the original into a folder, point that level's entry in `tools/music.json` at it, and run `python3 tools/make_music.py tools/music.json <folder> <level id>` (it needs ffmpeg and `pip install numpy librosa soundfile`). It writes `music/<level id>.mp3` and prints the level's new `TRACKS` line to paste into `index.html`. Then raise `MUSIC_VERSION` by one, so players get the new file instead of their cached copy.

Saved progress lives in `localStorage` under keys starting with `dogdash_` (bones, skins, per-level bests, selected level, mute).

## Music credits

Every song is released under [CC0](https://creativecommons.org/publicdomain/zero/1.0/) (public domain) on [OpenGameArt.org](https://opengameart.org), so no credit is required, but here it is anyway. Thank you to these composers.

| Level | Song | By |
| --- | --- | --- |
| Classic Meadow | Level 1 (5 Chiptunes – Action) | Juhani Junkala |
| Gravity Break | Mercury (NES Shooter Music) | SketchyLogic |
| Mix in the Gears | Simulation Unknown (T&T Free Cyberpunk Pack) | tricksntraps |
| Chaos in the Mix | Boss Fight (Chiptune Adventures) | Juhani Junkala |
| Candy Land | Talking Cute | Pro Sensory |
| Deep Ocean | Underwater Theme | Cleyton Kauffman |
| Desert Dunes | Caravan (desert theme) | yd |
| Arctic Ice | Snowfall | Kistol |
| Volcano | Level 3 (5 Chiptunes – Action) | Juhani Junkala |
| Haunted Night | The 9th Circle | Joth |
| Jungle | Enchanted Tiki 86 | cynicmusic |
| Neon City | Cyberpunk Moonlight Sonata | Joth |
| Cloud Kingdom | Stage 2 (Chiptune Adventures) | Juhani Junkala |
| Crystal Cave | Level 2 (5 Chiptunes – Action) | Juhani Junkala |
