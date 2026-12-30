# Search with Google Lens

No AI provider, API key or third-party image host is involved.

## How it works

1. Spectacle returns the selected rectangle as PNG bytes.
2. `newton.desktop.lens.search(png_bytes, open_url)` writes a self-contained page, mode 0600,
   to `$XDG_RUNTIME_DIR/newton/`.
3. The default browser opens it. The page puts the picture in a file input (`DataTransfer`)
   and submits a multipart form to `https://lens.google.com/v3/upload?ep=ccm&s=&st=<ms>` with
   the fields `encoded_image` and `processed_image_dimensions`.
4. The page is deleted after 60 seconds. Leftovers are removed on the next search and on exit.

The browser must do the upload. Tested: a results URL obtained by a Python upload and opened
in another client showed no picture and no results.

Fallback: if the page cannot be written or opened, the picture is copied to the clipboard,
`https://www.google.com/?olud` is opened, and `search` returns `PASTE_NEEDED`. The caller
should show that message so the user knows to press Ctrl+V. If the browser opens the page but
it cannot submit, the page itself shows "Try again" and copy-and-paste instructions.

## Verified (2026-12-30)

In headless QtWebEngine 6.140 (Chromium 140), off-the-record profile, synthetic pictures only:

- Handoff page to Lens results with the picture attached and a correct AI Overview, both with
  no cookies and with existing anonymous Google cookies.
- Pasting a picture from the clipboard into `google.com/?olud` starts the search.
- Unit tests: `.venv/bin/python -m unittest tests.test_lens`.

The test profile had to allow `file://` pages to navigate to `https://`
(`LocalContentCanAccessRemoteUrls`), which ordinary browsers do by default.

## Not verified

- Brave or Firefox themselves. On this machine `xdg-settings` reports **Firefox** as default.
- Flatpak or Snap browsers, which may be unable to read the page.
- A signed-in Google account, and regions that show a Google cookie consent screen first
  (the upload may be lost there).
- The clipboard fallback on Wayland, where Newton may need keyboard focus to set the clipboard.

## Privacy

The selection goes from this computer to Google as soon as the search starts, and to nobody
else. It may be linked to the Google account signed in to the browser and appear in the
browser history. Do not select anything private.

## Limits

The upload form is not a documented Google API and can change without notice. Google decides
what the results page contains, including whether an AI Overview appears, and answers can be
wrong. Pictures over 20 MB are refused.
