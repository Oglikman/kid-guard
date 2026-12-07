# Release gate 3: clean-PC test plan (PRD F16-F23)

Status: **not run. The installer and wizard are not built.**

## Setup
- A Windows 11 PC or virtual machine with no Python and no developer tools, restored to a clean state before each full run. Camera tests need a real webcam that works there.
- Chrome installed. Record Windows, Chrome and installer versions.
- One run under a Windows username with Hebrew letters and spaces.
- One run by a person who did not build the app, with no help.
- Use only test faces of consenting adults.

Record each row as pass, fail or not run, with date, installer version and notes.

| # | PRD | Test | Expected |
|---|---|---|---|
| 1 | F16 | Install by clicking only | Reaches the wizard; no commands or other installs; test-version notice shown |
| 2 | F16 | Install under the Hebrew username | Installs; models load; browser connects |
| 3 | F16 | Install with no internet, and with the connection cut partway | Plain error, retry works, nothing half-working is reported as ready |
| 4 | F17 | Decline consent; close the wizard at each step | No face data saved without consent; browser stays strict |
| 5 | F17 | No camera, camera in use, no face, small face, two faces, dim room | Plain reason shown; retry works; time limit works |
| 6 | F17 | Damaged face-data file | Reported before the camera turns on |
| 7 | F17 | Unaided user completes setup | Completes; time recorded (target under 10 minutes) |
| 8 | F18 | Add, replace, delete, change role, change PIN: with wrong PIN and no PIN | All refused; lockout works, also after restart |
| 9 | F19 | Restart Windows, leave Chrome closed | No KinGate camera app; camera off |
| 10 | F19 | Open Chrome | App starts by itself; camera indicator shown; adult can unlock |
| 11 | F19 | Close Chrome; also with background apps on; also end Chrome from Task Manager | App stops and camera turns off within the agreed time (to be set) |
| 12 | F19 | Two Chrome windows and two profiles; close one | One camera app; stays on while a connection remains |
| 13 | F19 | End the KinGate app while Chrome is open | Browser strict; behaviour on restart recorded |
| 14 | F20 | Load the extension following the wizard; also skip it | Success and missing extension both detected; Incognito checked |
| 15 | F21 | Uninstall with wrong, then correct PIN | Wrong refused; afterwards no KinGate files, face data or registry entries (manually loaded extension removed by hand) |
| 16 | F21 | Install a newer version over an older one | PIN required; face data and PIN kept; extension reload need recorded |
| 17 | F5, F13-F15 | Adult unlock, child or stranger, covered camera, wrong turn then PIN | Same behaviour as the PRD |
| 18 | Privacy | Capture network traffic during setup and use | Only the documented downloads and version check |
| 19 | F22 | Open Chrome with a newer test release, with none, and offline; ignore the notice | Subtle notice only when newer; never forced; browsing and protection unaffected |
| 20 | F23 | Read the wizard and download page | Work-in-progress and data notice shown before consent, matching the build |

Edge: claim support only if rows 9-17 are also run in Edge.

## Done when
All rows pass on the same installer file that would be sent, or each failure is accepted in writing by the owner and shown in the known limits.
Rows 8 and 4 have no accepted-failure option.
