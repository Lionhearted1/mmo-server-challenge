Your own meme images for emotes and pop-ups.

1. Drop PNG, JPG or GIF files in this folder (any size; each is fitted into 26 x 26, colours kept). A see-through PNG
   gets an outline that follows its shape; a solid picture gets a thin frame.
2. Optional: add list.json to set ids, moods, captions and which ones go on the emote bar:
   [{ "file": "doge.png", "id": "doge", "moods": ["cheer", "win"], "caption": "SUCH WOW", "bar": true }]
   Moods: cheer gasp win lose ahead behind neutral (the pitch crowd, duels and memeFor pick from these).
   Without list.json every image is used with its file name as id and caption, mood "custom", not on the bar.
3. Run: python3 tools/build_memes.py   (from web/assets). It rebuilds memes.png / memes.json and render/memes_custom.js.
The emote bar holds up to 10 (keys 1-9 and 0); your "bar" memes come first.
