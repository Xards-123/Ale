"""Generate this week's bilingual video scripts with the Claude API.

Usage:
  python pipeline/generate_scripts.py --out content/2026-W50 [--count 3] [--offline]

Needs env ANTHROPIC_API_KEY (unless --offline). Optional env CLAUDE_MODEL.
Picks the next unused topics from content/topics.yml, records them in content/used_topics.txt.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TOPICS = ROOT / "content" / "topics.yml"
USED = ROOT / "content" / "used_topics.txt"
PROMPT = ROOT / "prompts" / "weekly_scripts.md"
SAMPLE = ROOT / "pipeline" / "sample_scripts.json"
API_URL = "https://api.anthropic.com/v1/messages"


def next_topics(count):
    topics = yaml.safe_load(TOPICS.read_text(encoding="utf-8"))
    used = set(USED.read_text(encoding="utf-8").split()) if USED.exists() else set()
    fresh = [t for t in topics if t["id"] not in used]
    if len(fresh) < count:
        sys.exit(f"Only {len(fresh)} unused topics left in {TOPICS}. Add more.")
    return fresh[:count]


def call_claude(system, user, max_tokens=6000):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        sys.exit("ANTHROPIC_API_KEY is not set.")
    body = json.dumps({
        "model": os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5"),
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }).encode()
    req = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Claude API error {e.code}: {e.read().decode()[:500]}")
    return "".join(b.get("text", "") for b in data["content"] if b["type"] == "text")


def validate(doc, topic_ids):
    vids = doc.get("videos")
    if not isinstance(vids, list) or len(vids) != len(topic_ids):
        raise ValueError(f"expected {len(topic_ids)} videos")
    for v in vids:
        segs = v.get("segments", [])
        roles = [s.get("role") for s in segs]
        if not 5 <= len(segs) <= 7:
            raise ValueError(f"{v.get('topic_id')}: {len(segs)} segments")
        if roles[0] != "hook" or roles[-1] != "cta":
            raise ValueError(f"{v.get('topic_id')}: must start with hook and end with cta")
        if roles.count("prompt") != 1 or roles.count("tip") != 1 or "step" not in roles:
            raise ValueError(f"{v.get('topic_id')}: roles {roles}")
        for s in segs:
            if not s.get("en", "").strip() or not s.get("ne", "").strip():
                raise ValueError(f"{v.get('topic_id')}: empty line in {s.get('role')}")
    return doc


def parse_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--count", type=int, default=3)
    ap.add_argument("--offline", action="store_true", help="use sample_scripts.json, no API call")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if args.offline:
        doc = json.loads(SAMPLE.read_text(encoding="utf-8"))
        doc["videos"] = doc["videos"][: args.count]
        validate(doc, [v["topic_id"] for v in doc["videos"]])
    else:
        topics = next_topics(args.count)
        ids = [t["id"] for t in topics]
        user = "Write one video for each topic:\n" + "\n".join(f"- id: {t['id']} | topic: {t['en']}" for t in topics)
        system = PROMPT.read_text(encoding="utf-8")
        last_err = None
        for attempt in range(2):  # one retry if the JSON is malformed
            try:
                doc = validate(parse_json(call_claude(system, user)), ids)
                break
            except (ValueError, json.JSONDecodeError) as e:
                last_err = e
                user += f"\n\nYour previous answer was invalid ({e}). Return only the JSON."
        else:
            sys.exit(f"Claude returned invalid scripts twice: {last_err}")
        with USED.open("a", encoding="utf-8") as f:
            f.write("\n".join(ids) + "\n")

    (out / "scripts.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(doc['videos'])} scripts to {out / 'scripts.json'}")


if __name__ == "__main__":
    main()
