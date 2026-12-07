# Release gate 4: known limits (text for the wizard and download page)

Status: **draft.** Not yet shown anywhere. Update it to match the exact version being released. English only. Shown with the notice in `1-privacy-notice.md`.

---

## Before you use KinGate
**KinGate is an unfinished test version. Do not rely on it as your only protection for a child. Keep using other parental controls and supervision.**

**It may not stop your child**
- It works through the KinGate extension in Chrome. Other browsers and other apps are not blocked.
- It can be bypassed, for example by turning off or removing the extension, using another browser, or stopping the app. Someone using your Windows account may be able to delete its files.
- If the extension is off or removed, KinGate does not start and does not block.
- The list of blocked websites is only a sample. Many harmful sites are not blocked.
- A photo or video of you may fool it. In tests, one of its photo checks often accepted a phone photo. An earlier version let a video through. The newer head-turn check has had only small tests.
- Masks and computer-faked video have not been addressed.
- It has not been tested with children, brothers or sisters, or people who look alike.

**It may not let you in**
- In our test in a dim room, the head-turn check failed all 20 times. With a lamp on the face it passed only 7 of 20. Use good, even light.
- It has been measured mainly with one person and one webcam. Your results may differ.
- If you cannot turn your head, this version cannot unlock for you.
- After a failed check you need your PIN. There is no tested way to recover a forgotten PIN.

**Your camera and information**
- While KinGate is running it uses your camera, and it sees anyone in front of it.
- It is designed to keep no photos or video. It stores a set of numbers describing each added face, protected for your Windows account, on this computer.
- Get agreement from the people you add. A parent or guardian decides for a child.
- No lawyer has reviewed this project.

**Installing**
- If you leave the box ticked, the installer turns off Incognito, Guest windows and adding profiles in Chrome for everyone on this PC, and Chrome may say it is managed. Chrome profiles that already exist are not blocked.
- The installer is not signed, so Windows is likely to warn you. Download it only from the official KinGate page.

---

## Notes for the developer (do not show to users)
- Sources for the test statements: PRD section 6. Bypasses: PRD section 7.
- The Installing and "designed to keep no photos" lines must be checked against the built installer (test plan rows 1 and 18).
- A warning does not replace legal duties.
