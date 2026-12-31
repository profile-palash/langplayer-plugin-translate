#!/usr/bin/env python3
"""Online translation add-on for LangPlayer (plugin type "translate").

LangPlayer sends one JSON request on stdin and reads one JSON reply on
stdout, then this program exits -- nothing stays running and no memory is
used while you watch:

    {"action": "setup"}
    {"action": "translate", "text": "Hello", "source": "en", "target": "bn"}
    {"action": "translateMany", "texts": ["Hello", "Good night"],
     "source": "en", "target": "bn"}

Reply: {"ok": true, "text": "..."} for one line,
{"ok": true, "texts": ["...", "..."]} for a batch, or, on failure,
{"error": "translate", "message": "<plain-language text>"}.
Batch translation is Google-only: up to 10 lines are joined with a
marker and sent in one Google request, then split back in order. Any
mismatch is a failure reply, so LangPlayer can ask line by line.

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
BATCH_TIMEOUT_SECONDS = 20
MAX_BATCH_LINES = 10
MAX_BATCH_CHARS = 8000
BATCH_MARKER = "@@@LP@@@"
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


def fetch_json(url, timeout=TIMEOUT_SECONDS):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read(1024 * 1024)
    # A block/consent page is HTML, not JSON: json.loads raises, and the
    # caller treats that provider as failed.
    return json.loads(body.decode("utf-8"))


def translate_google(text, source, target, timeout=TIMEOUT_SECONDS):
    query = urllib.parse.urlencode(
        {"client": "gtx", "sl": source, "tl": target, "dt": "t", "q": text}
    )
    data = fetch_json(
        "https://translate.googleapis.com/translate_a/single?" + query, timeout=timeout
    )
    segments = data[0]
    translated = "".join(segment[0] for segment in segments if segment and segment[0])
    return translated.strip()


def translate_many_google(texts, source, target):
    """Translate up to 10 lines in one Google request.

    Lines are joined with a marker Google preserves. The reply must
    split into exactly the same count, in order, every part non-empty;
    anything else raises so LangPlayer falls back to one line at a time
    (where MyMemory remains the second provider). This marker method is
    only for Google's free endpoint.
    """
    if not isinstance(texts, list) or not 1 <= len(texts) <= MAX_BATCH_LINES:
        raise ValueError("batch must contain 1 to 10 lines")
    cleaned = []
    for text in texts:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("batch lines must be non-empty text")
        if BATCH_MARKER in text:
            raise ValueError("batch line contains the separator marker")
        cleaned.append(text.strip())
    if sum(len(text) for text in cleaned) > MAX_BATCH_CHARS:
        raise ValueError("batch is too long")
    source = provider_code(source)
    target = provider_code(target)
    if source.split("-")[0] == target.split("-")[0]:
        return cleaned
    joined = ("\n" + BATCH_MARKER + "\n").join(cleaned)
    translated = translate_google(
        joined, source, target, timeout=BATCH_TIMEOUT_SECONDS
    )
    parts = [part.strip() for part in translated.split(BATCH_MARKER)]
    if len(parts) != len(cleaned) or any(not part for part in parts):
        raise ValueError("batch reply did not split into the same lines")
    return parts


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
    source = (request.get("source") or "").strip()
    target = (request.get("target") or "").strip()
    if action == "translateMany":
        if not source or not target:
            print(json.dumps({"error": "translate", "message": "Could not translate right now."}))
            return
        try:
            translated = translate_many_google(request.get("texts"), source, target)
        except Exception:
            # Plain words only. LangPlayer falls back to asking one
            # line at a time, where MyMemory can still answer.
            print(json.dumps({"error": "translate", "message": "Could not translate that batch right now."}))
            return
        print(json.dumps({"ok": True, "texts": translated}, ensure_ascii=False))
        return
    if action != "translate":
        print(json.dumps({"error": "translate", "message": "Could not translate right now."}))
        return
    text = (request.get("text") or "").strip()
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
