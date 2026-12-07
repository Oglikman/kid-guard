# Release gate 1: privacy-law review pack

Status: **deferred by the owner (2026-11-30); not a release condition for now. Review not done.** This is preparation for a qualified privacy lawyer. It is not legal advice and makes no compliance claim.
Prepared 2026-11-30.

## The product
A Windows app and a Chrome extension for parents. The webcam is used to recognise enrolled adults; anyone else, including nobody, gets strict
website blocking. Intended as a free public download (business model undecided). Unfinished test software. Planned installer: PRD F16-F21.

## Data handled (from the current prototype code)
| Data | Where | Notes |
|---|---|---|
| Camera frames | Memory only | The code reviewed writes no images or video. Frames include whoever is in view, including children and guests who did not consent. |
| Face templates (numbers), name, role | `templates.bin` | Encrypted with Windows DPAPI for the current Windows user. A child can be enrolled. Deleted by `delete_templates.py`. |
| Faces of people not enrolled | Memory only | A template is computed for every detected face to compare it, then not saved. |
| Current label and time | `state.json` | adult / child / unknown / none. |
| Debug log | `host.log` | Times, labels, allow/block and reason; no URLs by design. Trimmed when large. |
| PIN hash, lockout state | `security.bin` | Encrypted; the PIN itself is not stored. |
| Web addresses | Extension to local app | Checked locally. A blocked page's address bar carries the original address, so it can appear in browser history. |
| Measurement files | `*_scores.json` | Developer tool only: similarity, liveness and head-position numbers, notes and (for some) a person's name. Must not ship. |
| Parent logs and alerts (planned, F10, F11) | Not built | Would record domains visited or blocked. |

## Network use
- Today: model files are downloaded from GitHub during setup. The Python app and extension code reviewed contain no other upload or request code.
  Third-party libraries and the browser were not audited, and no network traffic was captured.
- Planned: model download during installation, and (proposed) a check for new versions. GitHub would receive the usual connection details, such as the IP address.
- The developer runs no server and receives no user data. A user who sends an error report or screenshot would be sharing what is in it.

## Safeguards and known gaps
On-device processing, encrypted templates, consent prompt, camera indicator, strict on failure.
Gaps: the consent prompt does not verify who is typing; enrollment does not yet require the PIN (planned F18); a user of the same Windows
account can delete files or stop the app; no retention period, privacy notice or terms exist.

## Questions for the reviewer
1. Which countries' laws apply to a free public download from GitHub, and should the download be limited to some countries?
2. If all processing stays on the family's PC, is the developer a controller, database owner, possessor or none of these? Does the answer change with the update check or with error reports?
3. **Israel:** how do the Privacy Protection Law and Amendment 13 treat biometric templates here: notice, consent, database and security duties?
   A law-firm summary: [Goldfarb Gross Seligman](https://www.goldfarb.com/amendment-13-to-the-israeli-privacy-protection-law/).
4. **EU/UK:** do the rules for biometric data (GDPR Article 9) and the household exemption (Article 2(2)(c)) apply to the parent, the developer or both? Our search did not resolve this.
5. **US, children:** does COPPA apply to an app that makes face templates of children on the parent's device? The [amended rule](https://www.ftc.gov/system/files/ftc_gov/pdf/coppa_sbp_1.16_0.pdf) addresses biometric identifiers.
6. **US, Illinois and other states:** does BIPA or a similar law apply? A [secondhand report](https://www.mondaq.com/unitedstates/privacy-protection/1833724/seventh-circuit-holds-that-bipa-does-not-reach-biometric-data-that-remains-on-a-users-device) says a Seventh Circuit ruling found no BIPA reach where data stays on the device; the opinion has not been read.
7. What consent is needed from the parent, a second adult, an older child, and guests the camera sees?
8. What privacy notice, terms, warnings and liability wording must the download and wizard show? How should deletion and retention work?
9. Does monitoring the websites a child or another adult visits (planned logs) add duties?
10. Does a private test with one family need the same steps as a public download?
11. What does publishing under a pseudonymous project name allow, and where must a real contact be given?

The legal links above come from a web search; none has been checked by a lawyer, and most were not read in full.

## To give the reviewer
This file, `PRD.md`, `4-known-limits.md` and `2-model-licences.md`.

## Done when
The reviewer's written answers are received, required changes are in the PRD and built, and the owner records the decision.
