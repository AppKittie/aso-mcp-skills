"""Interactive Mac front end for the same local build used by maintainers."""

import subprocess
import sys

from . import build_chatgpt_plugin as plugin


PORTAL = "https://platform.openai.com/plugins"

# Pass all user text as arguments. The AppleScript source stays constant.
DIALOG = '''
on run argv
    set heading to "AppKittie · ChatGPT directory"
    set messageText to item 1 of argv
    set actionButton to item 2 of argv
    try
        if (count of argv) is 3 then
            set answer to display dialog messageText with title heading default answer (item 3 of argv) buttons {"Cancel", actionButton} default button actionButton cancel button "Cancel"
            return text returned of answer
        else if actionButton is "New version" then
            set answer to display dialog messageText with title heading buttons {"Cancel", "Current ZIP", "New version"} default button "New version" cancel button "Cancel"
        else
            set answer to display dialog messageText with title heading buttons {"Cancel", actionButton} default button actionButton cancel button "Cancel"
        end if
        return button returned of answer
    on error number -128
        return ""
    end try
end run
'''


def dialog(message, action, *default):
    result = subprocess.run(
        ["/usr/bin/osascript", "-", message, action, *default],
        input=DIALOG, capture_output=True, text=True, check=True,
    )
    return result.stdout.strip()


def prepare():
    current, _ = plugin.local_release(plugin.manifests()[0]["version"])
    version = plugin.new_version(current, "patch")
    choice = dialog(
        f"Current ZIP  {current}     New version  {version}\n\n"
        "Use Current ZIP for the first upload or an unpublished draft. "
        "New version selects the next patch automatically. "
        "Check the version against the publisher portal before uploading.\n\n"
        "Only changed hosted tools? Cancel and deploy the Worker. "
        "OpenAI scans published tools daily.",
        "New version",
    )
    if not choice:
        return None
    if choice == "Current ZIP":
        try:
            return plugin.build(version="current")
        except FileExistsError:
            if dialog(
                f"The saved {current} ZIP differs from the current files. "
                "Replace it only to correct an unpublished draft. For an update "
                "to a published listing, cancel and choose New version.",
                "Replace draft",
            ):
                return plugin.build(version="current", replace_draft=True)
            return None
    notes = dialog(
        f"What changed in {version}?\n\nThese notes go into the public package. "
        "Keep customer data, credentials and private links out.",
        "Continue", "",
    )
    if not notes:
        return None
    if dialog(
        f"Prepare AppKittie {version}?\n\n{notes}\n\n"
        "The ZIP and checksum stay in the local dist folder. "
        "Your source files stay unchanged.",
        "Build ZIP",
    ):
        return plugin.build(version=version, notes=notes)
    return None


def main():
    try:
        archive = prepare()
    except (ValueError, KeyError, OSError) as exc:
        dialog(f"Could not prepare the release.\n\n{exc}", "Close")
        return 1
    if archive:
        subprocess.run(["/usr/bin/open", "-R", str(archive)], check=True)
        if dialog(
            f"{archive.name} is ready in Finder.\n\n"
            "For an update, open the existing AppKittie listing and choose "
            "Upload plugin to make changes. Keep the current version live during review. "
            "Publish the replacement after approval.",
            "Open Plugins",
        ):
            subprocess.run(["/usr/bin/open", PORTAL], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
