"""Replace the GitHub username throughout the repository.

Usage:
    python tools/set_owner.py <github-username>
"""

import os
import re
import sys

PLACEHOLDERS = (
    "YOUR-GITHUB-USERNAME",
    "Sil0vgg",
)

TEXT_EXTENSIONS = (
    ".md",
    ".py",
    ".toml",
    ".yml",
    ".yaml",
    ".html",
    ".cmd",
    ".bat",
    ".ps1",
    ".iss",
    ".txt",
    ".cfg",
)


def main(owner):
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", owner):
        print("That does not look like a GitHub username.")
        return 1

    root = os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))
    )

    changed = 0

    for directory, folders, files in os.walk(root):
        folders[:] = [
            folder for folder in folders
            if folder not in (
                ".git",
                "__pycache__",
                "dist",
                "build",
                "release",
            )
        ]

        for filename in files:
            if not filename.endswith(TEXT_EXTENSIONS):
                continue

            if filename == "set_owner.py":
                continue

            path = os.path.join(directory, filename)

            try:
                with open(
                    path,
                    "r",
                    encoding="utf-8",
                    newline=""
                ) as file:
                    original = file.read()
            except (OSError, UnicodeError):
                continue

            updated = original

            for placeholder in PLACEHOLDERS:
                updated = updated.replace(placeholder, owner)

            if updated == original:
                continue

            with open(
                path,
                "w",
                encoding="utf-8",
                newline=""
            ) as file:
                file.write(updated)

            changed += 1

            print(
                "Updated:",
                os.path.relpath(path, root)
            )

    print(f"\n{changed} file(s) updated.")

    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)

    sys.exit(main(sys.argv[1]))
