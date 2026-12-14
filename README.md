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
| `tools/source-photo.jpg` | The photo the portrait was made from. |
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

The portrait is made from `tools/source-photo.jpg` by `tools/make_portrait.py`.

1. Replace `tools/source-photo.jpg` with a new photo (a front-facing head-and-shoulders shot works best).
2. Open `tools/make_portrait.py`. Near the top, set `HAIR_TOP`, `CHIN` and `HEAD_CX` to where the top of your hair, your chin and the middle of your head are in the photo, in pixels. Then adjust the rough outlines `HEAD` and `BODY` so they roughly trace your head, neck, shoulders and arms. They do not need to be exact.
3. Run `python3 tools/make_portrait.py`. It needs `numpy`, `scipy`, `pillow` and `opencv-python`.
4. Open `tools/mask-check.png`: everything outside you should be dark. `tools/preview.png` is a flat preview of the dots.

This is a relief made from one flat photo, not a 3D scan. Turning the head shows depth and parallax, not the back of your head.

## Show the Ellsworth template bust instead

In `PROFILE`, set `hero: { type: "bust" }`. The page then streams the template's 3D model from the `model.url` address.

## Put it online

This is a plain static site, so it works on GitHub Pages as it is. Put these files in the root of the repository (`index.html`, `portrait.bin`, `portrait.js`, `.nojekyll`), delete the old `script.js` and `styles.css`, commit and push.
The site updates at https://ayushsaini781808-lab.github.io/PORTFOLIO/ about a minute later. Netlify and Vercel also work.
Keep `index.html`, `portrait.bin` and `portrait.js` together.

## Notes

- Respects `prefers-reduced-motion`: no entrance, no breathing, no shine or glint, the head stays still.
- If WebGL or the portrait file is unavailable, the page shows a built-in stand-in bust, or an error message in the loader.
