# Changelog

## 1.1.1 - 2027-01-01

- Manifest-only update for LangPlayer's pluggable add-on core: this
  add-on now declares its category, capabilities, languages/hosts,
  sign-in needs, setup and settings schema version 2 in `plugin.json`.
  No behaviour change; it still works with LangPlayer 0.1.16.

## [1.1.0] - 2026-12-31

### Added

- Batch translation: up to 10 subtitle lines can be translated together
  in one Google request, so the transcript fills in sooner. The result
  is used only when it splits back into exactly the same number of lines
  in order; otherwise LangPlayer falls back to asking one line at a
  time. Single words and lines still use Google first, then MyMemory.

## [1.0.0] - 2026-12-28

### Added

- Online translation add-on for LangPlayer. The word or line is sent
  online over HTTPS to a free translation provider; nothing else is sent.
