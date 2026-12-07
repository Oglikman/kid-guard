"""Deletes chosen enrolled people (not everyone) after the parent PIN and a confirmation (PRD F18)."""
import getpass
import sys

from kingate import config, people
from kingate.pin import PinGate
from kingate.store import load_templates


def main(open_gate=PinGate, ask_pin=getpass.getpass, ask=input, faces_path=config.TEMPLATES_PATH) -> int:
    """Lists the enrolled people, asks which numbers to delete, checks the parent PIN and a confirmation, then deletes only those."""
    try:
        templates = load_templates(faces_path)
    except Exception:
        print("The saved face data cannot be read. Nothing was changed.")
        return 1
    names = list(templates)
    if not names:
        print("Nobody is enrolled.")
        return 1
    for number, name in enumerate(names, 1):
        print(f"  {number}. {name} ({templates[name]['role']}, {len(templates[name]['embeddings'])} samples)")
    chosen = {part for part in ask("Numbers to DELETE, separated by spaces (anything else cancels): ").split()}
    if not chosen or not all(c.isdigit() and 1 <= int(c) <= len(names) for c in chosen):
        print("Cancelled. Nothing deleted.")
        return 1
    doomed = [names[int(c) - 1] for c in sorted(chosen, key=int)]
    if len(doomed) == len(names):
        print("That would delete everyone. Use delete_templates.py for that. Nothing deleted.")
        return 1
    if ask(f"Delete {', '.join(doomed)}? Type 'yes' to confirm: ").strip().lower() != "yes":
        print("Cancelled. Nothing deleted.")
        return 1
    permit, result = people.authorize(lambda: ask_pin(f"Parent {config.PIN_DIGITS}-digit PIN (nothing shows as you type): "), open_gate)
    if permit is None:
        print(people.refusal_message(result, open_gate))
        return 1
    for name in doomed:
        people.delete_person(permit, name, faces_path)
    print(f"Deleted {len(doomed)} person(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
