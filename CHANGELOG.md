# Changelog
All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/).

## [0.4.0]
### Added
- Modules for real programs: `graphics` (2D games), `ui` (styled desktop apps with themes, accent colours, frameless windows), `web` (HTTP server), `http` (client), `json`, `time`, `audio`.
- `global` declarations, an error with a fix hint when a function tries to change an outer variable, and an editor warning for accidental shadowing.
- Project templates (Console, Game, Website, Desktop App) and `flint new`, `flint studio`, `flint doctor`.
- Animated intro and outro with synthesized jingles, with on/off toggles.
- Interactive guide with quests (`docs/guide`), published to GitHub Pages.
- `pip install` support, GitHub Actions CI and release pipeline, one-line install scripts.
### Changed
- Source files use the `.FLINT` extension.

## [0.3.0]
### Added
- Redesigned FLINT Studio: custom dark title bar, activity bar, tabs, welcome screen.
- Language intelligence on background worker threads: context-aware completions, signature help, go-to-definition, unused variable and import warnings.
- The built-in `windows` module (OS, CPU, memory, processes, screen, environment, launching programs, native windows).
- Windows installer (Inno Setup) with PATH and file association, and branded icons.

## [0.2.0]
- First FLINT Studio: editor, explorer, run panel, live syntax errors.

## [0.1.0]
- Lexer, parser, interpreter, standard library core, CLI.
