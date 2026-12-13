# Ayush Saini portfolio

A static portfolio site. The hero is a relief portrait of you made from 66,000 glowing dots (three.js, WebGL).
The head turns toward the cursor, and the cursor acts as a small light. Below the hero are About, Work, Tools,
Experience, Education, Highlights and Contact sections.

There is no build step and nothing to install.

## Files

| File | What it is |
|---|---|
| `index.html` | The whole site: styles, markup and scripts. Your words and links are in one block named `PROFILE`. |
| `portrait.bin` | The dot portrait the hero downloads (about 0.7 MB). |
| `portrait.js` | The same data as text. Used only when the page is opened straight from disk. |
| `tools/make_portrait.py` | Builds `portrait.bin` and `portrait.js` from a photo. |
| `tools/source-photo.png` | The photo the portrait was made from. |
| `tools/mask-check.png`, `tools/preview.png` | Pictures to check the cut-out and the dots. |

## Run it

Double-click `index.html`, or serve the folder (better, and it shows the real download progress):

```
npm start
```

or `python3 -m http.server` and open http://localhost:8000.

The page loads three.js from jsDelivr and the fonts from Google Fonts, so it needs an internet connection.

## Change the words

Open `index.html` and search for `window.PROFILE`. Every name, number, project, job and link on the page is in that block.

- `work[].href`: the project links currently point to your GitHub profile. Replace them with each repository or live demo.
- `contact.links`: add or remove links.
- `hero.turn`: how far the head turns toward the cursor (0 keeps it still, 1 is the full turn).

## Change the photo

1. Replace `tools/source-photo.png` with a new photo (a head-and-shoulders shot with a clear background works best).
2. Open `tools/make_portrait.py` and edit the `HINTS`, `FG_ELLIPSES` and `CROP` values near the top. They tell the cut-out where your head, body and background are in the photo.
3. Run `python3 tools/make_portrait.py`. It needs `numpy`, `scipy`, `pillow` and `opencv-python`.
4. Check `tools/mask-check.png` (everything outside the person should be dark) and `tools/preview.png`.

This is a relief made from one flat photo, not a 3D scan. Turning the head shows depth and parallax, not the back of your head.

## Show the Ellsworth template bust instead

In `PROFILE`, set `hero: { type: "bust" }`. The page then streams the template's 3D model from the `model.url` address.

## Put it online

Upload the whole folder to any static host: GitHub Pages (your `ayushsaini781808-lab.github.io` site works), Netlify or Vercel.
Keep `index.html`, `portrait.bin` and `portrait.js` together.

## Notes

- Respects `prefers-reduced-motion`: no entrance, no breathing, no shine or glint, the head stays still.
- If WebGL or the portrait file is unavailable, the page shows a built-in stand-in bust, or an error message in the loader.
