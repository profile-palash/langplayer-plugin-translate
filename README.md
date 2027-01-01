# Online translation — LangPlayer add-on

Translate a clicked word or a subtitle line in
[LangPlayer](https://github.com/profile-palash/langplayer-desktop), in many
languages, without waiting for a LangPlayer update when a translation
provider changes.

Install it in LangPlayer under **Settings → Add-ons → Translation**.
Translation is add-on only; there is no built-in translator. Offline
dictionary packs and translations already shown keep working if this
add-on is removed or switched off.

**Privacy, in plain words:** this is an *online* add-on. The word or
lines being translated are sent over HTTPS to a free translation
provider — up to 10 subtitle lines together in one Google request, or a
single word/line to Google first and then MyMemory. Nothing else is sent: not your library, saved words, or
account data. If you do not want words or lines sent online, do not install
this add-on; use offline dictionary packs instead.

## How LangPlayer talks to it

One JSON request on stdin, one JSON reply on stdout, then the add-on exits —
nothing stays running and no memory is used while you watch.

```json
{"action": "setup"}
{"action": "translate", "text": "Hello, how are you?", "source": "en", "target": "bn"}
{"action": "translateMany", "texts": ["Hello", "Good night"], "source": "en", "target": "bn"}
```

Reply: `{"ok": true, "text": "..."}` for one line, or
`{"ok": true, "texts": ["...", "..."]}` for a batch. Batch translation
uses one Google request with a marker between lines and is accepted only
when it splits back into exactly the same count in order. On failure
(no internet, provider down, over its free limit, or a batch mismatch)
it replies `{"error": "translate", "message": "<plain-language text>"}`
and LangPlayer falls back to asking one line at a time. A provider's warning/quota text is never returned as if it were
the translation.

## Development

```sh
python3 -m unittest test_plugin -v   # mocked providers, no network
echo '{"action":"translate","text":"hello","source":"en","target":"es"}' | python3 main.py
python3 make_release.py              # release zip + latest.json
```

## Licence

MIT — see `LICENSE`. The translation providers are third-party services;
their terms apply to the requests this add-on makes.

## Add-on contract

`plugin.json` declares this add-on's category, capabilities,
languages/hosts, sign-in needs, setup and settings schema version 2
for LangPlayer's pluggable add-on core. The older fields stay, so
LangPlayer 0.1.16 keeps working with it.
