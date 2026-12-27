#!/usr/bin/env python3
"""Online translation add-on for LangPlayer (plugin type "translate").

LangPlayer sends one JSON request on stdin and reads one JSON reply on
stdout, then this program exits -- nothing stays running and no memory is
used while you watch:

    {"action": "setup"}
    {"action": "translate", "text": "Hello", "source": "en", "target": "bn"}

Reply: {"ok": true, "text": "..."} or, on failure,
{"error": "translate", "message": "<plain-language text>"}.

The word or line is sent online over HTTPS to a free translation provider
(Google's free endpoint first, then MyMemory) and nothing else is sent.
Provider code lives here, not in LangPlayer, so a provider change is fixed
by updating this add-on alone. A provider's warning/quota text is never
returned as if it were the translation.
"""

import json
import sys
import urllib.error
import urllib.parse
import urllib.request

TIMEOUT_SECONDS = 10
USER_AGENT = "LangPlayer translate add-on (https://github.com/profile-palash/langplayer-plugin-translate)"

# MyMemory answers quota/limit problems with warning text in the
# translatedText field itself; that text must never reach the user as a
# "translation".
MYMEMORY_WARNING_MARKERS = (
    "MYMEMORY WARNING",
    "YOU USED ALL AVAILABLE FREE TRANSLATIONS",
    "QUERY LENGTH LIMIT EXCEEDED",
    "INVALID LANGUAGE PAIR",
    "INVALID EMAIL",
    "NO QUERY SPECIFIED",
)


def provider_code(code):
    """Language code as the free providers expect it."""
    code = (code or "").strip()
    if not code:
        return code
    base = code.replace("_", "-").split("-")[0].lower()
    if base == "zh":
        return "zh-CN"
    if "-" in code:
        # Keep region variants the providers know (pt-BR, zh-TW, ...).
        lang, _, region = code.partition("-")
        return lang.lower() + "-" + region.upper()
    return base


def fetch_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        body = response.read(1024 * 1024)
    # A block/consent page is HTML, not JSON: json.loads raises, and the
    # caller treats that provider as failed.
    return json.loads(body.decode("utf-8"))


def translate_google(text, source, target):
    query = urllib.parse.urlencode(
        {"client": "gtx", "sl": source, "tl": target, "dt": "t", "q": text}
    )
    data = fetch_json("https://translate.googleapis.com/translate_a/single?" + query)
    segments = data[0]
    translated = "".join(segment[0] for segment in segments if segment and segment[0])
    return translated.strip()


def translate_mymemory(text, source, target):
    query = urllib.parse.urlencode({"q": text, "langpair": source + "|" + target})
    data = fetch_json("https://api.mymemory.translated.net/get?" + query)
    translated = (
        (data.get("responseData") or {}).get("translatedText") or ""
    ).strip()
    upper = translated.upper()
    if any(marker in upper for marker in MYMEMORY_WARNING_MARKERS):
        raise ValueError("provider quota/limit warning, not a translation")
    status = str(data.get("responseStatus") or "")
    if status and status != "200":
        raise ValueError("provider status " + status)
    return translated


PROVIDERS = (translate_google, translate_mymemory)


def translate(text, source, target):
    source = provider_code(source)
    target = provider_code(target)
    if source.split("-")[0] == target.split("-")[0]:
        return text
    last_error = None
    for provider in PROVIDERS:
        try:
            translated = provider(text, source, target)
        except Exception as exc:  # network, HTTP, bad JSON, quota text...
            last_error = exc
            continue
        if translated:
            return translated
        last_error = ValueError("provider returned nothing")
    raise RuntimeError(str(last_error) if last_error else "no provider answered")


def main():
    try:
        request = json.load(sys.stdin)
    except Exception:
        print(json.dumps({"error": "translate", "message": "Could not translate right now."}))
        return
    action = request.get("action")
    if action == "setup":
        # Nothing to prepare: providers are asked per word/line.
        print(json.dumps({"ok": True}))
        return
    if action != "translate":
        print(json.dumps({"error": "translate", "message": "Could not translate right now."}))
        return
    text = (request.get("text") or "").strip()
    source = (request.get("source") or "").strip()
    target = (request.get("target") or "").strip()
    if not text or not source or not target:
        print(json.dumps({"error": "translate", "message": "Could not translate right now."}))
        return
    try:
        translated = translate(text, source, target)
    except Exception:
        # Plain words only; provider details stay out of the reply.
        print(json.dumps({"error": "translate", "message": "Could not translate right now. Check your internet and try again."}))
        return
    print(json.dumps({"ok": True, "text": translated}, ensure_ascii=False))


if __name__ == "__main__":
    main()
