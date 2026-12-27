# Online translation — LangPlayer add-on

Translate a clicked word or a subtitle line in
[LangPlayer](https://github.com/profile-palash/langplayer-desktop), in many
languages, without waiting for a LangPlayer update when a translation
provider changes.

Install it in LangPlayer under **Settings → Add-ons → Translation**. When it
is installed, LangPlayer asks it first; if it cannot translate, LangPlayer's
built-in translator is used instead. Removing or switching it off in
Add-ons brings the built-in translator back. Offline dictionary packs and
translations already shown keep working either way.

**Privacy, in plain words:** this is an *online* add-on. The word or line
being translated is sent over HTTPS to a free translation provider
(Google's free endpoint first, then MyMemory) — that is how it gets the
translation. Nothing else is sent: not your library, saved words, or
account data. If you do not want words or lines sent online, do not install
this add-on; use offline dictionary packs instead.

## How LangPlayer talks to it

One JSON request on stdin, one JSON reply on stdout, then the add-on exits —
nothing stays running and no memory is used while you watch.

```json
{"action": "setup"}
{"action": "translate", "text": "Hello, how are you?", "source": "en", "target": "bn"}
```

Reply: `{"ok": true, "text": "..."}`. On failure (no internet, provider
down or over its free limit) it replies
`{"error": "translate", "message": "<plain-language text>"}` and LangPlayer
falls back. A provider's warning/quota text is never returned as if it were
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
