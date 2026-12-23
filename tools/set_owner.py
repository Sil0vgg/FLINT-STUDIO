"""Replace the YOUR-GITHUB-USERNAME placeholder everywhere. Usage: python tools/set_owner.py <github-username>"""
import os, re, sys

PLACEHOLDER = "YOUR-GITHUB-USERNAME"
TEXT = (".md", ".py", ".toml", ".yml", ".yaml", ".html", ".cmd", ".bat", ".ps1", ".iss", ".txt", ".cfg")


def main(owner):
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", owner):
        print("That does not look like a GitHub username."); return 1
    root, changed = os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 0
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in (".git", "__pycache__", "dist", "build", "release")]
        for f in fn:
            if not f.endswith(TEXT) or f == "set_owner.py": continue
            p = os.path.join(dp, f)
            with open(p, encoding="utf-8", newline="") as fh: s = fh.read()
            if PLACEHOLDER in s:
                with open(p, "w", encoding="utf-8", newline="") as fh: fh.write(s.replace(PLACEHOLDER, owner))
                changed += 1; print("updated", os.path.relpath(p, root))
    print(f"{changed} file(s) updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else print(__doc__) or 2)
