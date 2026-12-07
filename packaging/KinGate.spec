# PyInstaller build of the three installed programs into one shared folder (PRD F16, test build).
from pathlib import Path

ROOT = Path(SPECPATH).parent
PROTOTYPE = ROOT / "prototype"
PROGRAMS = (  # (program name, start script, show a console)
    ("KinGateSetup", PROTOTYPE / "wizard.py", False),
    ("KinGateCamera", ROOT / "packaging" / "camera_main.py", False),
    ("KinGateHost", PROTOTYPE / "native_host.py", True),   # needs real stdin/stdout for the browser
)

parts = []
for name, script, console in PROGRAMS:
    a = Analysis([str(script)], pathex=[str(PROTOTYPE)], excludes=["pytest", "evaluate", "enroll", "set_pin", "delete_person"])
    exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name=name, console=console, upx=False)
    parts += [exe, a.binaries, a.datas]
COLLECT(*parts, name="KinGate", upx=False)
