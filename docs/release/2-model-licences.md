# Release gate 2: model and tool licences

Status: **not cleared.** Pages read 2026-11-30 through an automated page-reading tool. Not legal advice.

## Models
| Model | What the source states | Status |
|---|---|---|
| YuNet (face detection) | "All files in this directory are licensed under MIT License" ([OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)). | Licence stated. Include the copyright and licence notice. |
| SFace (face recognition) | "All files in this directory are licensed under Apache 2.0 License" ([OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface)). | Licence stated. Include the licence and keep notices. |
| MiniFASNetV2 and V1SE (liveness), from [yakhyo](https://github.com/yakhyo/face-anti-spoofing) | Repository [code licence is Apache-2.0](https://github.com/yakhyo/face-anti-spoofing/blob/main/LICENSE); no licence stated for the weights. The README also has an MIT badge, which may refer to another project. It says the work is based on Minivision's. | **Not cleared.** |
| Original [Minivision project](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing) | [Repository licence is Apache-2.0](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing/blob/master/LICENSE); the README says nothing about a separate weights licence or training data. Questions about exactly this ([#146](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing/issues/146), [#147](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing/issues/147)) were open with no maintainer reply shown. | **Not cleared.** |

Training data: none of the pages read names the training data of any of the four models (YuNet's page names a dataset for evaluation only).
The upstream training repositories for YuNet and SFace were not checked. Ask the legal reviewer whether this matters.

## Does downloading during installation avoid the problem?
It means the installer does not itself contain the files, but the app would still use them. Do not treat it as clearing the licence.

## Options for the liveness models (owner's decision)
1. **Ask the authors** for written permission covering these weights. No reply is guaranteed. Nothing is sent without the owner's approval.
2. **Leave them out of the public version.** They accepted 76% of phone-photo frames in our test (PRD section 6), so they are a weak first gate.
   The head-turn challenge and PIN would remain, but **photo and video resistance without these models is untested**, and F13 would need to change.
3. **Replace them** with a model whose weights have a clear licence. Needs the owner's approval of a new model and new measurements.

## Tools and libraries
| Item | Finding |
|---|---|
| PyInstaller | [Its licence page](https://pyinstaller.org/en/stable/license.html) says bundled apps may use any licence that complies with their dependencies' licences. |
| Inno Setup | [Licence](https://jrsoftware.org/files/is/license.txt) permits commercial use and redistribution with conditions. The authors [ask commercial users to buy a licence](https://jrsoftware.org/isorder.php) and say it is not strictly required. |
| Python, OpenCV (`opencv-python` and the libraries packed with it), NumPy, Tcl/Tk | **Not yet checked.** Needed because the installer would redistribute them. |
| Blocklists | Current lists are placeholders; a real list needs its own licence check. |
| KinGate itself | No licence file in the repository. The owner needs to decide how others may use the code. |

## Done when
Every shipped or downloaded item has a stated licence that allows this use, the required notices are in the installer, and the liveness decision is recorded in the PRD.
