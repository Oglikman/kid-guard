# KinGate face-match prototype (PRD milestone 1)

Webcam -> detect face -> match against enrolled family members -> adult / child / unknown / none -> normal or strict profile.
OpenCV YuNet (detect) + SFace (recognise). Everything runs on this PC; frames are never saved or uploaded.
Rebuilt from scratch against `../PRD.md` (the earlier version is in `../_archive/prototype_v0`).

## Setup wizard (development version, PRD F17)
```
py wizard.py                       # on-screen setup: notices, consent, PIN, faces, Chrome connection, final check
```
It uses the same PIN and face files as the command-line tools. Close `run.py` first (only one program can use the camera).
After this change, restart Chrome and reload the extension, or the connection check will not see it.

## Run (use `py`, not `python`, on this machine)
```
py -m pip install -r requirements.txt
py fetch_models.py                 # downloads + hash-checks the two ONNX models
py -m pytest -q                    # unit tests, no camera needed
py set_pin.py                      # FIRST: the parent creates the 6-digit PIN
py enroll.py Parent adult            # consent prompt, parent PIN, then 8 samples (q cancels)
py enroll.py Sam child             # adding or replacing anyone asks for the PIN
py run.py                          # live window; q quits
py delete_templates.py             # erase all enrolled faces (F12); asks for the PIN
```

## Measuring accuracy (milestone 1 acceptance)
```
py evaluate.py collect --kind genuine  --who Parent --note "daylight"    # you in front of the camera
py evaluate.py collect --kind genuine  --who Parent --note "lamp only"   # vary lighting/angle
py evaluate.py collect --kind impostor                                 # someone NOT enrolled in front
py evaluate.py report                                                  # FAR / FRR / child-as-adult, suggested threshold
py evaluate.py report --apply                                          # save the suggested threshold
py evaluate.py latency                                                 # ms per frame (PRD target < 100 ms)
```
Only scores are saved (`eval_scores.json`), never images or embeddings. Collect genuine data in a separate session from enrollment, otherwise scores look better than reality.

## Policy engine (PRD milestone 3)
```
py check_url.py http://adult-sample.test --label child     # BLOCK (strict profile)
py check_url.py http://adult-sample.test --label adult     # ALLOW (normal profile)
py check_url.py https://example.org --label unknown --time 23:30
```
- Inputs: face label (-> profile via the fail-safe rule), URL, time of day, parent overrides (`policy.json`), blocklists (`blocklists/<category>.txt`).
- Precedence: browser-internal pages allowed -> unparseable/non-web URL (blocked for strict) -> parent always-block -> strict curfew -> parent always-allow -> category rule -> allow.
- Default policy: strict blocks adult, gambling, drugs; normal allows everything. Unknown profile names are treated as strict.
- **The shipped blocklists contain placeholder `.test` domains only; they block no real site.** Add a vetted, licence-compatible list before real use (PRD open question 6).
- Not covered by the engine itself: IP-address URLs, DNS-over-HTTPS and other-browser bypasses (PRD section 7).

## Browser extension (PRD milestone 4)
See `../extension/README.md` for install steps. `run.py` publishes the current label to `state.json` (1 s heartbeat; "none" on exit);
`native_host.py` is what the browser launches; `fake_state.py child|adult` simulates the camera for testing.
**The host now starts the camera app itself** (PRD F19 step 2; not yet tried with real Chrome): the camera window opens when the browser connects and closes when it disconnects.
Its output goes to `run/app.log`. Only one copy runs, so to use `py run.py` or `fake_state.py` by hand, close the browser first (for `run.py`, start it before reopening the browser;
`fake_state.py` is overwritten by the camera app once the browser is open).
Stale (>5 s), missing or corrupt state is always treated as "nobody present" (strict).
`py run.py --seconds 600` runs the camera loop without a window for 10 minutes and then releases the camera (use this for browser tests;
a camera window left open makes other scripts get black frames). `host.log` records what the extension asked and the host answered (no URLs).

## Liveness (PRD milestone 2, F13)
Two MiniFASNet anti-spoofing models (downloaded by `fetch_models.py`) check that an adult's face is a real person. An adult who is not judged
live counts as **unknown** (strict). `run.py` requires this by default; `--no-liveness` is for development only.
```
py evaluate.py lcollect --kind live  --note "me, normal light"            # your real face
py evaluate.py lcollect --kind spoof --note "phone photo of me"           # a photo of an enrolled adult on a phone screen
py evaluate.py lcollect --kind spoof --note "video of me on phone"        # replay attack
py evaluate.py lreport                                                    # live/spoof score separation, suggested threshold
py evaluate.py lreport --apply                                            # save it (liveness_threshold in settings.json)
```
Limits: effectiveness on this webcam is unmeasured until you collect data; video replay and 3D masks are not covered by this kind of model;
the weights' licence is unconfirmed (see PRD section 7).

## Head-turn challenge (PRD F14)
The MiniFASNet liveness score proved unreliable against phone photos on this webcam (76% of photo frames accepted at 0.5; see PRD section 6), so an
adult must also make **3 head turns in a row**, each to a random side, facing the camera before each one (6 s per step). Yaw comes from YuNet's
landmarks (`kingate/challenge.py`). Turning to the wrong side, running out of time, or leaving / showing another face after the first turn is
requested fails the attempt. The pass drops when the adult is out of view for 3 s, when a child/stranger is in view, and after 30 minutes.
`run.py` shows the prompt in its window; `--no-challenge` is for development only.

**PIN (PRD F15, F18).** The parent sets it before anyone is enrolled with `py set_pin.py` (exactly 6 digits; close `run.py` before using it). Without a PIN the profile stays strict, and nobody can be enrolled. If faces are saved but no PIN exists, `set_pin.py` refuses until all faces are deleted.
After any failure, type the PIN in the camera window and press Enter, then do 3 new turns. Every 3 wrong PINs lock entry for 1, 5, 15, then
60 minutes. The salted PIN hash and lockout are in `security.bin` (encrypted for this Windows user, not committed). There is no safe
forgotten-PIN reset yet: deleting `security.bin` removes the PIN, and anyone using this Windows account could do that.
`ccollect` measures the turns only and never uses or changes the PIN.
```
py evaluate.py ccollect --kind live  --attempts 20 --who Parent --note "normal light"   # real turns (--who also records face-match during the turn)
py evaluate.py ccollect --kind photo --attempts 50 --note "phone photo, bright, tilted"
py evaluate.py ccollect --kind video --attempts 20 --note "video of me turning"
py evaluate.py creport                                                                # pass rates vs the PRD targets
```
Status: the 3-turn and PIN version is built and unit-tested; one live fail, PIN, pass run worked, and two looped-video tests each passed 0 of 10 (the first weak because the face was often not found; in the second, 4 attempts completed 2 of 3 turns), so **video resistance is not established**. Live turns passed 20 of 20 in normal light but **0 of 20 in dim light** and 7 of 20 in a dim room with a lamp on the face, in the test tool (one person, one session each; the face was often not detected during turns in both dim runs). Results for the earlier single-turn version are in PRD section 6
(it let a looped video through 7 of 10 times). Thresholds (`YAW_NEUTRAL`, `YAW_TURN`, ...) in `config.py` are untuned guesses.
If `left`/`right` come out mirrored, set `YAW_SIGN_USER_LEFT = -1.0` in `config.py`. Headless runs (`--seconds`) cannot unlock unless `--no-challenge` is given.

## Behaviour
- Fail-safe: no face, unknown face, camera error -> **strict**. Child with an adult -> strict.
- Unlock needs 5 consecutive adult frames; locking is immediate.
- Templates: embeddings only, DPAPI-encrypted for this Windows user in `templates.bin`.
- Threshold: `settings.json` if present, else SFace's documented 0.363 (unverified until you run `report`).

## PRD coverage
F1 enroll with consent, F2 classify, F3 fail-safe mapping, F4 child+adult, F5 lock fast/unlock slow, F8 camera indicator, F12 delete templates, plus the decision logic behind F6 (URL blocking by profile and category; the browser extension itself is not built).
Also built since: F6 extension, F7 native messaging, F13 liveness, F14 head-turn challenge, F15 PIN step-up. Not here yet: the rest of F9 (PIN to disable, change roles, delete or uninstall), F10 logs, F11 alerts.

## Honest limits
- No liveness: a photo or video of an enrolled adult can fool it.
- Accuracy depends on lighting, angle and distance; lookalikes (siblings, parent/child) may need a higher threshold.
- Prototype only: not a security product; no legal/privacy review done.
