"""KinGate setup wizard: the on-screen setup for parents (PRD F17, F18, F20, F23). Development build: run with py wizard.py"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk

import cv2

from kingate import config
from kingate.camera import draw_camera_indicator, open_camera
from kingate.engine import FaceEngine
from kingate.enrollment import EnrollmentSession
from kingate.lifecycle import InstanceLock
from kingate.liveness import LivenessModel
from kingate.setup_flow import DAMAGED_FACES, STEPS, SetupFlow, missing_model_files

NOTICE_DIR = config.RESOURCE_DIR / "docs" / "release"
NOTICE_FILES = ("1-privacy-notice.md", "4-known-limits.md")
DEV_BANNER = ("Test build: the update check described below is not built, and uninstalling deletes the saved faces and PIN without "
              "asking for the PIN.")
CAMERA_IN_USE = "KinGate is already using the camera. Close all Chrome windows (or the KinGate window), then try again."
TITLES = {"welcome": "Before you start", "pin": "Parent PIN", "face": "Add your family",
          "browser": "Connect to Chrome", "done": "Final check"}
CONSENT_TEXT = (
    "To tell who is at the computer, KinGate uses the camera and makes a set of numbers that describes each face you add.\n\n"
    "  •  No photos or video are saved.\n"
    "  •  The numbers are encrypted for this Windows account and saved only on this computer.\n"
    "  •  Face data is not sent anywhere.\n"
    "  •  The camera also sees anyone else who is in front of it.\n"
    "  •  A parent or guardian decides for a child.")
CAMERA_MESSAGES = {
    "starting": "Starting the camera...",
    "capturing": "Good. Look at the camera and turn your head a little.",
    "no_face": "No face found. Look at the camera and move into the middle of the picture.",
    "too_dark": "The picture is too dark. Add light in front of your face. Also check the camera is not covered or used by another program.",
    "many_faces": "More than one face. Only the person being added should be in the picture.",
    "too_small": "Move closer to the camera.",
    "camera_wait": "Waiting for the camera...",
}
CAMERA_FAILURES = {
    "camera_failed": "The camera stopped working. Close other programs that use it, then try again. Nothing was saved.",
    "timeout": "Time ran out, so nothing was saved. {hint} Then try again.",
}
BROWSER_STEPS = (
    "1. Open Chrome, type  chrome://extensions  in the address bar and press Enter.\n"
    "2. Turn on 'Developer mode' (top right).\n"
    "3. Press 'Load unpacked', paste (Ctrl+V) into the box that opens, press Enter, then choose 'Select Folder'.\n"
    "    (If KinGate is already in the list, press its reload button instead.)\n"
    "\n"
    "Keep Chrome open. Setup moves on by itself when Chrome is connected. If it does not, close Chrome and open it again.")
EXTENSION_DIR = config.RESOURCE_DIR / "extension"


INCOGNITO_STEP = "4. On the KinGate card press 'Details', then turn on 'Allow in Incognito'."


def window_height(screen_height: int) -> int:
    """Returns a window height that leaves room for the title bar and taskbar, so Back and Next stay visible."""
    return max(560, min(720, screen_height - 100))


def unwrap(markdown: str) -> list:
    """Joins source lines that only wrap a sentence, keeping headings, list items and blank lines separate."""
    lines: list = []
    for line in markdown.split("\n"):
        starts_new = not line.strip() or line.lstrip().startswith(("- ", "#", "**"))
        if lines and not starts_new and lines[-1].strip() and not lines[-1].startswith(("#", "**")):
            lines[-1] += " " + line.strip()
        else:
            lines.append(line)
    return lines


def read_notices(folder=NOTICE_DIR) -> str:
    """Returns the user-facing part of the notice and known-limits files (between the first two divider lines) as plain text."""
    parts = []
    for name in NOTICE_FILES:
        sections = (folder / name).read_text(encoding="utf-8").replace("\r\n", "\n").split("\n---\n")
        lines = [line.replace("**", "").replace("`", "") for line in unwrap(sections[1].strip())]
        lines = [line[3:].upper() if line.startswith("## ") else line for line in lines]
        parts.append("\n".join(lines).replace("\n- ", "\n  • ").replace("\n  - ", "\n      - "))
    return "\n\n".join(parts)


def default_register() -> None:
    """Registers the browser connection for the current Windows user."""
    import install_host
    install_host.register()


class Wizard:
    """The wizard window: one page per step, with the camera released whenever capture ends or the page is left."""

    def __init__(self, root: tk.Tk, flow: SetupFlow, engine_factory=FaceEngine, camera_factory=open_camera,
                 register=default_register, notices=read_notices, lock_path=None) -> None:
        """Builds the window and shows the first step; the camera, engine and browser registration are replaceable for tests."""
        self.root, self.flow = root, flow
        self.engine_factory, self.camera_factory, self.register, self.notices = engine_factory, camera_factory, register, notices
        self.engine = self.camera = self.session = self.permit = None
        self.camera_lock = InstanceLock(lock_path or config.LIFECYCLE_DIR / "app.lock")
        self.pending = None            # (name, role) being captured
        self.confirm_replace = None    # name the parent has been warned about replacing
        self.timer = None
        self.step = None
        self.advanced = False          # the browser page moves on by itself only once
        root.title("KinGate setup")
        height = window_height(root.winfo_screenheight())
        root.geometry(f"760x{height}")
        root.minsize(700, min(600, height))
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.heading = ttk.Label(root, font=("Segoe UI", 16, "bold"))
        self.heading.pack(anchor="w", padx=20, pady=(16, 4))
        footer = ttk.Frame(root)
        footer.pack(side="bottom", fill="x", padx=20, pady=12)
        self.back_button = ttk.Button(footer, text="Back", command=self.back)
        self.back_button.pack(side="left")
        self.next_button = ttk.Button(footer, text="Next", command=self.next)
        self.next_button.pack(side="right")
        self.message = ttk.Label(root, foreground="#b00020", wraplength=700, justify="left")
        self.message.pack(side="bottom", fill="x", padx=20)
        self.body = ttk.Frame(root)
        self.body.pack(fill="both", expand=True, padx=20, pady=4)
        self.show("welcome")

    # ---- general ----

    def show(self, step: str) -> None:
        """Replaces the page with the given step, first stopping the camera and any timer."""
        self.stop_camera()
        self._cancel_timer()
        self.step, self.confirm_replace = step, None
        for child in self.body.winfo_children():
            child.destroy()
        self.heading.config(text=f"{STEPS.index(step) + 1} of {len(STEPS)}:  {TITLES[step]}")
        self.say("")
        self.back_button.config(state="disabled" if step == "welcome" else "normal")
        self.next_button.config(text="Close" if step == "done" else "Next", state="normal")
        getattr(self, f"page_{step}")()

    def say(self, text: str) -> None:
        """Shows a message to the user."""
        self.message.config(text=text)

    def text(self, content: str, parent=None) -> ttk.Label:
        """Adds a wrapped paragraph to the page."""
        label = ttk.Label(parent or self.body, text=content, wraplength=700, justify="left")
        label.pack(anchor="w", pady=4)
        return label

    def entry(self, label: str, secret: bool = False) -> ttk.Entry:
        """Adds a labelled input box, hiding the typing for PINs."""
        row = ttk.Frame(self.body)
        row.pack(anchor="w", pady=3)
        ttk.Label(row, text=label, width=24).pack(side="left")
        box = ttk.Entry(row, width=28, show="•" if secret else "")
        box.pack(side="left")
        return box

    def back(self) -> None:
        """Goes to the previous step."""
        self.show(self.neighbour(-1))

    def next(self) -> None:
        """Goes to the next step if this one allows it, or closes at the end."""
        if self.step == "done":
            self.close()
            return
        if str(self.next_button["state"]) == "disabled":
            return
        if self.step == "pin" and self.flow.pin_state() != "exists":
            self.say("Create the parent PIN first.")
            return
        if self.step == "face" and not self.flow.has_adult():
            self.say("Add at least one adult before going on.")
            return
        self.show(self.neighbour(1))

    def neighbour(self, direction: int) -> str:
        """Returns the step before (-1) or after (1) this one, passing over the PIN step when a PIN already exists."""
        index = max(0, STEPS.index(self.step) + direction)
        if STEPS[index] == "pin" and self.flow.pin_state() == "exists":
            index += direction
        return STEPS[index]

    def close(self) -> None:
        """Releases the camera and closes the window; unfinished captures are not saved."""
        self.stop_camera()
        self._cancel_timer()
        self.root.destroy()

    def _cancel_timer(self) -> None:
        """Stops the pending timed update, if any."""
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None

    # ---- pages ----

    def page_welcome(self) -> None:
        """Shows the consent text and the work-in-progress, privacy and limits notices, agreed with one tick."""
        self.text(DEV_BANNER)
        self.text(CONSENT_TEXT)
        self.agreed = tk.BooleanVar(value=False)
        agree = ttk.Checkbutton(self.body, variable=self.agreed,
                                text="I am the parent or guardian. I have read this, know it is an unfinished test version, and agree",
                                command=lambda: self.next_button.config(state="normal" if self.agreed.get() else "disabled"))
        agree.pack(side="bottom", anchor="w", pady=8)   # packed before the notices so a short window cannot push it off
        self.agree_box = agree
        self.next_button.config(state="disabled")
        frame = ttk.Frame(self.body)
        frame.pack(fill="both", expand=True)
        box = tk.Text(frame, wrap="word", height=5, font=("Segoe UI", 10), padx=10, pady=8)
        bar = ttk.Scrollbar(frame, command=box.yview)
        box.config(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        box.pack(side="left", fill="both", expand=True)
        try:
            box.insert("1.0", self.notices())
        except (OSError, IndexError):
            self.say("The KinGate notices could not be read, so setup cannot continue.")
            agree.config(state="disabled")
            box.config(state="disabled")
            return
        box.config(state="disabled")

    def page_pin(self) -> None:
        """Creates the parent PIN, or explains why that is not needed or not possible."""
        state = self.flow.pin_state()
        if state == "exists":
            self.text("A parent PIN already exists. You will be asked for it when you add or replace a person.")
        elif state == "broken":
            self.text("The PIN file is damaged or cannot be read, so nothing can be changed. KinGate stays strict.")
            self.next_button.config(state="disabled")
        elif state == "faces_without_pin":
            self.text("Faces are saved but there is no parent PIN. For safety, a new PIN cannot be created over them.\n"
                      "You can delete all saved faces and start again.")
            self.delete_check = tk.BooleanVar(value=False)
            ttk.Checkbutton(self.body, text="Yes, delete ALL saved faces", variable=self.delete_check).pack(anchor="w", pady=8)
            ttk.Button(self.body, text="Delete all saved faces", command=self.delete_orphan_faces).pack(anchor="w")
            self.next_button.config(state="disabled")
        else:
            self.text(f"Choose a {config.PIN_DIGITS}-digit PIN. Whoever sets this PIN controls KinGate, so the parent should do this "
                      "alone. Do not share it with children. There is no tested way to recover a forgotten PIN.")
            self.pin_new = self.entry(f"New {config.PIN_DIGITS}-digit PIN", secret=True)
            self.pin_again = self.entry("Type it again", secret=True)
            ttk.Button(self.body, text="Create PIN", command=self.create_pin).pack(anchor="w", pady=8)
            self.pin_again.bind("<Return>", lambda _: self.create_pin())
            self.next_button.config(state="disabled")

    def create_pin(self) -> None:
        """Creates the PIN from the two boxes and clears them."""
        problem = self.flow.create_pin(self.pin_new.get(), self.pin_again.get())
        self.pin_new.delete(0, "end")
        self.pin_again.delete(0, "end")
        if problem:
            self.say(problem)
            return
        self.show("face")
        self.say("PIN created. Now add yourself.")

    def delete_orphan_faces(self) -> None:
        """Deletes all faces when none can be kept because there is no PIN."""
        if not self.delete_check.get():
            self.say("Tick the box first.")
            return
        problem = self.flow.delete_all_faces("")
        if problem:
            self.say(problem)
            return
        self.show("pin")
        self.say("All saved faces were deleted. Now create the PIN.")

    def page_face(self) -> None:
        """Shows who is saved and the form and camera for adding a person."""
        saved = self.flow.people()
        if saved is None:
            self.text(DAMAGED_FACES)
            self.delete_pin = self.entry("Parent PIN", secret=True)
            ttk.Button(self.body, text="Delete all saved faces", command=self.delete_damaged_faces).pack(anchor="w", pady=8)
            self.next_button.config(state="disabled")
            return
        listed = ", ".join(f"{n} ({r})" for n, r in saved.items()) or "nobody yet"
        self.text(f"Saved now: {listed}.  Add at least one adult. Children can be added too.")
        self.name_box = self.entry("Name")
        row = ttk.Frame(self.body)
        row.pack(anchor="w", pady=3)
        ttk.Label(row, text="This person is", width=24).pack(side="left")
        self.role = tk.StringVar(value="" if "adult" in saved.values() else "adult")   # the first person must be an adult
        ttk.Radiobutton(row, text="An adult", variable=self.role, value="adult").pack(side="left")
        ttk.Radiobutton(row, text="A child", variable=self.role, value="child").pack(side="left", padx=12)
        self.person_agrees = tk.BooleanVar(value=False)
        ttk.Checkbutton(self.body, text="This person agrees (for a child: the parent or guardian agrees)",
                        variable=self.person_agrees).pack(anchor="w", pady=3)
        self.person_pin = self.entry("Parent PIN", secret=True)
        buttons = ttk.Frame(self.body)
        buttons.pack(anchor="w", pady=6)
        self.start_button = ttk.Button(buttons, text="Start camera", command=self.start_capture)
        self.start_button.pack(side="left")
        self.cancel_button = ttk.Button(buttons, text="Cancel", command=self.cancel_capture, state="disabled")
        self.cancel_button.pack(side="left", padx=8)
        self.progress = ttk.Progressbar(buttons, length=220, maximum=config.ENROLL_SAMPLES)
        self.progress.pack(side="left", padx=8)
        self.preview = tk.Label(self.body)
        self.preview.pack()

    def delete_damaged_faces(self) -> None:
        """Deletes unreadable face data after the PIN."""
        problem = self.flow.delete_all_faces(self.delete_pin.get())
        self.delete_pin.delete(0, "end")
        if problem:
            self.say(problem)
            return
        self.show("face")
        self.say("The damaged face data was deleted.")

    def start_capture(self) -> None:
        """Checks the details and PIN, and only then turns on the camera."""
        if self.session is not None:
            return
        name, role, agreed = self.name_box.get().strip(), self.role.get(), self.person_agrees.get()
        problem = self.flow.check_details(name, role, agreed)
        if problem:
            self.say(problem)
            return
        if self.flow.has_name(name) and self.confirm_replace != name:
            self.confirm_replace = name
            self.say(f"{name} is already saved. Press 'Start camera' again to replace them.")
            return
        pin = self.person_pin.get()
        self.person_pin.delete(0, "end")
        permit, problem = self.flow.start_person(name, role, agreed, pin)
        if permit is None:
            self.say(problem)
            return
        if not self.camera_lock.acquire():
            self.say(CAMERA_IN_USE)
            return
        try:
            if self.engine is None:
                self.engine = self.engine_factory()
            self.camera = self.camera_factory()
        except FileNotFoundError:
            self.camera_lock.release()
            self.say("Face recognition files are missing. Check your internet connection, close this window and open KinGate Setup again.")
            return
        except Exception as e:      # show any start-up problem instead of freezing the window
            self.camera_lock.release()
            self.say(f"The camera could not be started. Close other programs that use it and try again. ({e})")
            return
        self.permit, self.pending = permit, (name, role)
        self.session = EnrollmentSession(self.engine)
        self.last_problem = "starting"
        self.progress["value"] = 0
        self.start_button.config(state="disabled")
        self.cancel_button.config(state="normal")
        self.back_button.config(state="disabled")
        self.next_button.config(state="disabled")
        self.say(CAMERA_MESSAGES["starting"])
        self.timer = self.root.after(10, self.tick)

    def tick(self) -> None:
        """Reads one camera picture, updates the preview and message, and finishes when the session ends."""
        self.timer = None
        if self.session is None:
            return
        try:
            ok, frame = self.camera.read()
            status = self.session.feed(ok, frame)
            if ok:
                self.draw_preview(frame)
        except Exception as e:      # any failure ends the capture without saving
            self.end_capture(f"Something went wrong with the camera, so nothing was saved. ({e})")
            return
        self.progress["value"] = len(self.session.samples)
        if status == "done":
            self.finish_capture()
        elif status in CAMERA_FAILURES:
            hint = CAMERA_MESSAGES.get(self.last_problem, "")
            self.end_capture(CAMERA_FAILURES[status].format(hint="" if self.last_problem in ("starting", "capturing") else hint))
        else:
            if status != "camera_wait":
                self.last_problem = status
            self.say(CAMERA_MESSAGES[status])
            self.timer = self.root.after(30 if ok else 100, self.tick)

    def draw_preview(self, frame) -> None:
        """Shows the camera picture, mirrored like a mirror, with the camera-on mark."""
        small = cv2.flip(cv2.resize(frame, (320, 240)), 1)
        draw_camera_indicator(small)
        ok, data = cv2.imencode(".ppm", small)
        if ok:
            self.photo = tk.PhotoImage(data=data.tobytes(), format="PPM")
            self.preview.config(image=self.photo)

    def finish_capture(self) -> None:
        """Saves the captured person and refreshes the page."""
        name, role = self.pending
        try:
            self.flow.save_person(self.permit, name, role, self.session.samples)
        except Exception as e:      # report a failed save instead of claiming success
            self.end_capture(f"The face could not be saved. ({e})")
            return
        self.show("face")
        self.say(f"{name} was saved as {'an adult' if role == 'adult' else 'a child'}.")

    def cancel_capture(self) -> None:
        """Stops capturing at the user's request."""
        self.end_capture("Cancelled. Nothing was saved.")

    def end_capture(self, message: str) -> None:
        """Ends a capture without saving and restores the page's buttons."""
        self._cancel_timer()
        self.stop_camera()
        self.preview.config(image="")
        self.progress["value"] = 0
        self.start_button.config(state="normal")
        self.cancel_button.config(state="disabled")
        self.back_button.config(state="normal")
        self.next_button.config(state="normal")
        self.say(message)

    def stop_camera(self) -> None:
        """Releases the camera and forgets the permit and any unsaved samples."""
        if self.camera is not None:
            self.camera.release()
        self.camera_lock.release()
        self.camera = self.session = self.permit = self.pending = None

    def page_browser(self) -> None:
        """Connects Chrome, copies the extension folder path, guides loading the extension and shows whether it has connected."""
        self.text(BROWSER_STEPS if self.flow.incognito_off() else BROWSER_STEPS.replace("\n\n", f"\n{INCOGNITO_STEP}\n\n"))
        row = ttk.Frame(self.body)
        row.pack(anchor="w", pady=8)
        ttk.Button(row, text="Copy folder path again", command=self.copy_extension_path).pack(side="left")
        self.text(f"Extension folder: {EXTENSION_DIR}")
        self.link_status = ttk.Label(self.body, font=("Segoe UI", 11, "bold"), wraplength=700)
        self.link_status.pack(anchor="w", pady=12)
        self.copy_extension_path()
        self.connect_browser()
        self.poll_browser()

    def connect_browser(self) -> None:
        """Registers the browser connection and reports the result."""
        try:
            self.register()
        except Exception as e:      # registry or file errors are shown to the user
            self.say(f"KinGate could not set up the connection. Press Back, then Next, to try again. ({e})")
            return
        self.say("The folder path is copied. Follow the steps above.")

    def copy_extension_path(self) -> None:
        """Copies the extension folder path to the clipboard."""
        self.root.clipboard_clear()
        self.root.clipboard_append(str(EXTENSION_DIR))
        self.say("Folder path copied.")

    def poll_browser(self) -> None:
        """Refreshes the connection status once a second; Next says 'Skip for now' until everything is confirmed."""
        connected, incognito = self.flow.browser_status()
        if connected and incognito and not self.advanced:
            self.advanced = True
            self.timer = None
            self.show("done")
            return
        if connected and incognito:
            status, color = "Chrome extension connected, and Incognito is covered.", "#1b5e20"
        elif connected:
            status, color = "Connected, but 'Allow in Incognito' is still off (step 4).", "#8a5300"
        else:
            status, color = "Not connected yet. Waiting for Chrome...", "#8a5300"
        self.link_status.config(text=status, foreground=color)
        self.next_button.config(text="Next" if connected and incognito else "Skip for now")
        self.timer = self.root.after(1000, self.poll_browser)

    def page_done(self) -> None:
        """Shows each final check and says plainly whether setup finished and what is not built yet."""
        checks = self.flow.final_checks()
        passed = all(c.ok for c in checks)
        self.text("Setup is finished." if passed else "Setup is NOT finished. Use Back to fix the items marked 'Not done'.")
        for check in checks:
            ttk.Label(self.body, text=f"{'✓  Done' if check.ok else '✗  Not done'}:   {check.text}",
                      foreground="#1b5e20" if check.ok else "#b00020", font=("Segoe UI", 11)).pack(anchor="w", pady=3)
        self.text("\nNow close all Chrome windows and open Chrome again: KinGate starts with it and shows a camera window. "
                  "Until it recognises an adult, the strict rules apply. This does not mean the computer is protected: this is an "
                  "unfinished test version, other browsers are not "
                  "blocked, and the list of blocked websites is only a sample.")


def download_models() -> bool:
    """Downloads any missing face recognition files, returning False instead of raising if it cannot."""
    import fetch_models
    try:
        return fetch_models.main() == 0
    except OSError:
        return False


def self_check() -> bool:
    """Loads the face models, notices and extension files without using the camera; True only if all work."""
    try:
        FaceEngine()
        LivenessModel()
        read_notices()
        return (EXTENSION_DIR / "manifest.json").exists()
    except Exception:      # any failure at all means the installation is incomplete
        return False


def main(argv: list | None = None) -> int:
    """Opens the setup wizard; the installer calls it with --fetch-models to download the face files first."""
    argv = sys.argv[1:] if argv is None else argv
    if "--self-check" in argv:
        return 0 if self_check() else 1
    if "--fetch-models" in argv:
        return 0 if download_models() else 1
    if config.FROZEN and missing_model_files():
        download_models()   # retried here if the download during installation failed
    root = tk.Tk()
    Wizard(root, SetupFlow())
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
