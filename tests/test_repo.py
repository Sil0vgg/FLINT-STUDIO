import glob, os, re, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from flint import __version__


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f: return f.read()


class Repo(unittest.TestCase):
    def test_github_essentials_exist(self):
        for f in ("README.md", "LICENSE.txt", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "SECURITY.md", "CHANGELOG.md", ".gitignore", ".gitattributes",
                  "pyproject.toml", "install.cmd", "install.ps1", "build_windows.bat", ".github/PULL_REQUEST_TEMPLATE.md",
                  ".github/ISSUE_TEMPLATE/bug_report.yml", ".github/workflows/ci.yml", ".github/workflows/release.yml", ".github/workflows/pages.yml",
                  "docs/guide/index.html", "docs/modules.md", "installer/flint.iss", "flint/assets/flint.ico", "flint/assets/intro.wav"):
            self.assertTrue(os.path.exists(os.path.join(ROOT, *f.split("/"))), f)

    def test_versions_agree(self):
        self.assertIn(f'#define AppVersion "{__version__}"', read("installer", "flint.iss"))
        self.assertIn(f"## [{__version__}]", read("CHANGELOG.md"))

    def test_workflows_are_sane_yaml(self):
        for f in glob.glob(os.path.join(ROOT, ".github", "**", "*.yml"), recursive=True):
            text = read(os.path.relpath(f, ROOT))
            self.assertNotIn("\t", text, f); self.assertRegex(text, r"(?m)^(on|name|version|body|blank_issues_enabled):", f)

    def test_pyproject(self):
        try: import tomllib
        except ImportError: self.skipTest("tomllib needs Python 3.11+")
        data = tomllib.loads(read("pyproject.toml"))
        self.assertEqual(data["project"]["scripts"]["flint"], "flint.__main__:cli")
        self.assertEqual(data["project"]["scripts"]["flint-studio"], "flint.studio:main")

    def test_installer_references_real_files_and_tasks(self):
        iss = read("installer", "flint.iss")
        for rel in re.findall(r'(?:Source|SetupIconFile)[:=] ?"?([^";\r\n]+)', iss):
            if "{" in rel or "*" in rel: continue
            self.assertTrue(os.path.exists(os.path.normpath(os.path.join(ROOT, "installer", rel.replace("\\", "/")))), rel)
        for task in ("addtopath", "assoc", "desktopicon"):
            self.assertIn(f'"{task}"' if False else f"Name: \"{task}\"", iss)
            self.assertIn(task, read("install.cmd")); self.assertIn(task, read("install.ps1"))

    def test_set_owner_keeps_the_guide_in_sync_with_its_generator(self):
        with tempfile.TemporaryDirectory() as d:
            copy = os.path.join(d, "repo")
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", "dist", "build", "release"))
            r = subprocess.run([sys.executable, "tools/set_owner.py", "octocat"], cwd=copy, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            for f in ("README.md", "install.cmd", "install.ps1", "pyproject.toml", "docs/guide/index.html", ".github/ISSUE_TEMPLATE/config.yml"):
                text = open(os.path.join(copy, f), encoding="utf-8").read()
                self.assertNotIn("YOUR-GITHUB-USERNAME", text, f); self.assertIn("octocat", text, f)
            before = open(os.path.join(copy, "docs", "guide", "index.html"), "rb").read()
            if sys.version_info >= (3, 12):
                subprocess.run([sys.executable, "tools/build_guide.py"], cwd=copy, check=True, capture_output=True)
                self.assertEqual(before, open(os.path.join(copy, "docs", "guide", "index.html"), "rb").read())
            self.assertEqual(subprocess.run([sys.executable, "tools/set_owner.py", "bad name!"], cwd=copy, capture_output=True).returncode, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
