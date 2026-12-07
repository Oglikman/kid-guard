# Release gate 1: work-in-progress and privacy notice

Status: **draft text.** Not yet shown in any wizard or download page. Describes the planned installed version (PRD F16-F23).

---

## KinGate is a work in progress
KinGate is an experimental project. It is unfinished, it can make mistakes, and it can be bypassed. Do not rely on it as your only protection
for a child. No lawyer has reviewed it.

## Your data stays on your computer
- KinGate does **not** send your camera pictures, face data, PIN, names, websites or activity records to the developer or to anyone else.
- It has no KinGate account and no KinGate server. The developer does not receive your data, and does not collect, share or sell it.
- It is designed not to save photos or video.
- **Anything KinGate saves is saved only on the computer where you installed it:**
  - a set of numbers describing each face you add, with the name and adult or child role, encrypted for your Windows account
  - your PIN in a scrambled, encrypted form (not the PIN itself) and the failed-PIN lockout
  - who the camera currently sees (adult, child, unknown or nobody) and the time
  - when the Chrome extension last connected, and whether it is allowed in Incognito
  - settings, and a small troubleshooting log of times and allow or block results, without website addresses
- When a site is blocked, the blocked page's address includes the site's address. Chrome may keep it in your browsing history, and Chrome's own sync settings apply to that history.
- If you copy or back up these files, or send a screenshot or error message to someone, you are sharing what is in them.

## When KinGate uses the internet
- **During installation** it downloads the files it needs to recognise faces, from GitHub.
- **When you open Chrome** it asks GitHub whether a newer KinGate version exists. Updating is your choice.

Neither sends your face, camera, browsing or activity data. As with any download, GitHub receives ordinary connection details such as your internet (IP) address.
Your websites still load over the internet as usual in Chrome.

## Camera and consent
While KinGate is running it uses your camera and sees anyone in front of it. Get agreement from the people you add. A parent or guardian decides for a child.

## Removing your data
Uninstalling KinGate (with your PIN) is designed to delete its saved face data and PIN. Browser history is managed in Chrome.

---

## Notes for the developer (do not show to users)
- These statements must be true of the released build. Before release, check test-plan rows 1, 15 and 18 (no extra downloads, deletion, captured network traffic).
  So far they rest on the design and a reading of the prototype code; third-party libraries have not been audited and no traffic has been captured.
- Today's prototype has no update check or uninstaller.
- Planned parent logs (F10) would record domains. Update this notice before adding them.
- Developer measurement files (`*_scores.json`) must not ship.
- This notice is not legal advice and does not show compliance with any law. `later-privacy-review-pack.md` is kept in case a review is wanted later.
