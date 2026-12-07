"""Deletes all stored face templates after the parent PIN and a confirmation (PRD F12, F18)."""
import getpass
import sys

from kingate import config, people
from kingate.pin import PinGate


def main(open_gate=PinGate, ask_pin=getpass.getpass, confirm=input, faces_path=config.TEMPLATES_PATH) -> int:
    """Checks the parent PIN (not needed only if none is set), asks for confirmation, then deletes the templates file."""
    permit, result = people.authorize(lambda: ask_pin(f"Parent {config.PIN_DIGITS}-digit PIN (nothing shows as you type): "), open_gate)
    if result == "no_pin":
        print("No parent PIN is set, so the only change allowed is deleting ALL saved faces.")
    elif permit is None:
        print(people.refusal_message(result, open_gate))
        return 1
    if confirm("Delete ALL enrolled face templates? Type 'yes' to confirm: ").strip().lower() != "yes":
        print("Cancelled. Nothing deleted.")
        return 1
    try:
        removed = people.delete_everyone(permit, open_gate(), faces_path)
    except people.NotAllowed:
        print("A PIN was set while this was waiting. Run this again.")
        return 1
    print("Templates deleted." if removed else "No templates were stored.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
