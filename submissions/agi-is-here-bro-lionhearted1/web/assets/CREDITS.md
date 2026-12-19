# Asset credits

Every asset: source, author, licence. Third-party items keep their own licences; anything marked "not MIT" is excluded from the MIT licence in `LICENSE`.

| Asset | Source | Author | Licence |
|---|---|---|---|
| Ground tiles, roads (re-coloured curbs/dashes), sidewalks, houses, shops, characters, lamp, bin, icons in `atlas.png` | Kenney **Tiny City** 1.0, https://kenney.nl/assets/tiny-city (licence in `licenses/kenney-tiny-city.txt`) | Kenney (www.kenney.nl) | CC0 1.0 |
| Grass, trees, bushes, houses, coin/target/sign icons in `atlas.png` | Kenney **Tiny Town**, https://kenney.nl/assets/tiny-town (licence in `licenses/kenney-tiny-town.txt`) | Kenney (www.kenney.nl) | CC0 1.0 |
| People in all scenes (`p0`-`p3` frames in `atlas.png`): Boy, Villager3, Woman, Villager4 walk/jump sheets, clothes recoloured into the 5 rank outfits and snapped to the Kenney palette | Ninja Adventure asset pack, https://pixel-boy.itch.io/ninja-adventure-asset-pack (character sheets only; licence in `licenses/ninja-adventure.txt`) | Pixel-Boy and AAA | CC0 1.0 |
| Player looks (`people.png`, built by `tools/build_looks.py`): 21 character sheets and their Faceset portraits (Boy, Villager-Villager5, Village6, Woman, OldMan, OldWoman, Princess, Hunter, Cavegirl, Cavegirl2, Master, Eskimo, Monk, FighterRed, FighterWhite, Vampire, SorcererBlack), clothes recoloured into the rank outfits, skin and hair recoloured at load time, snapped to the Kenney palette | Ninja Adventure asset pack (Actor/Character; licence in `licenses/ninja-adventure.txt`) | Pixel-Boy and AAA | CC0 1.0 |
| Vehicles (`vehicles.png`, built by `tools/build_vehicles.py`): cars (incl. sports and gold supercar, door-open frames), taxi, robotaxi, van, food truck, bus, limo, scooter in 4 directions; aircraft (drone, prop plane, helicopter, bizjet, blimp) in 8 headings with shadows; drawn in code in the Kenney palette | this project | this project | MIT (ours) |
| Pixel fonts `fonts/pixel.*`, `fonts/mini.*` (baked to bitmap fonts by `tools/build_fonts.py`) and the TTFs | Kenney Fonts, https://kenney.nl/assets/kenney-fonts (licence in `licenses/kenney-fonts.txt`) | Kenney (www.kenney.nl) | CC0 1.0 |
| HUD icons, emote bubbles, HQ turf cards, tablet bezel (`ui/`, built by `tools/build_ui.py`): Ninja Adventure items and emote bubbles snapped to the Kenney palette, Kenney tiles, plus shapes drawn in that palette (desk, padlock, badges, arrows, ticker marks, GPU LEDs, turf interiors) | Ninja Adventure (Items, Ui), Kenney Tiny Town/City; drawn parts ours | Pixel-Boy and AAA; Kenney; this project | CC0 1.0 / MIT (ours) |
| Code-drawn textures (shadow, puff, glow, colour grade), Pitch and Poach scene sets, Demo Day venue placeholder | `render/*.js` | this project | MIT (ours) |
| UI sounds (`sfx/ui/*.wav`, listed in `sfx/ui/sounds.json`): 33 blips, chimes and transition stings synthesized in code (pulse, stepped wave and noise channels), no samples, our own tunes | `tools/build_sfx.py` | this project | MIT (ours) |
| City music (`music/city/*.mp3`, 11 tracks) and vehicle sounds (`sfx/vehicles/*.wav`) | synthesized in code from note scripts (`tools/build_music.py`, `tools/build_vehicle_sfx.py`), no samples | this project | MIT (ours) |
| Poach mini-game music (`music/poach/funny-game.mp3`): "Funny Bouncy Cartoon Mischief" | Pixabay, https://pixabay.com/music/cartoons-funny-bouncy-cartoon-mischief-578469/ | the track's Pixabay author | Pixabay Content License (not MIT) |
| Crowd reactions (`sfx/crowd/clap.mp3`, `yeah.mp3`, `happy_ohh.mp3`, `ohoh.mp3`) | cut from a crowd sound-effect video, https://www.youtube.com/watch?v=Vw9MCNbFggI | the video's owner | theirs (not MIT); removed on request |
| Crowd gasp (`sfx/crowd/shocked.mp3`) | cut from a crowd gasp sound-effect video, https://www.youtube.com/watch?v=SP6T_RjPBZg | the video's owner | theirs (not MIT); removed on request |
| Meme emotes (`memes_custom/*-crude.png`, packed into `memes.png`) | hand-drawn for this project as parodies of well-known meme formats | drawings ours; the formats and any likenesses belong to their owners | not MIT: parody and commentary, removed on request |
| Game library `lib/phaser.min.js` (Phaser 3.90.0) | https://phaser.io (licence in `lib/PHASER-LICENSE.txt`) | Richard Davey, Phaser Studio Inc. | MIT |
| Chart library `lib/lightweight-charts.standalone.production.js` | Lightweight Charts, https://github.com/tradingview/lightweight-charts (licence in `lib/LIGHTWEIGHT-CHARTS-LICENSE.txt`) | TradingView, Inc. (https://www.tradingview.com; the in-chart logo is turned off, so this is the attribution) | Apache-2.0 |

`atlas.png`, `atlas.json` and `catalog.json` are produced by `tools/build_atlas.py` from the original packs (kept on the art branch under `web/assets/sources/`):
buildings are composed from pack tiles into whole footprints; glass, stone and dark facades, warm plaza paving and
darker tree crowns are palette recolours of pack tiles (only the packs' own colours are used). The fountain, statue,
tents, booths, stage, solar panels, chillers and barriers are drawn by that script in the same palette (ours, MIT).
Ground details (curbs, lane dashes, crosswalks, water, bridges) are painted in code from the same colours.
Characters are single-frame; walking is a code hop (no frames). Rank outfits are not drawn yet.
