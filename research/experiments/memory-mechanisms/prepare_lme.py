"""Keep LongMemEval-M's knowledge-update questions, reading the 2.7 GB file in pieces.

    python prepare_lme.py longmemeval_m_cleaned.json knowledge_update.jsonl
"""

import json
import sys

src, out = sys.argv[1:]
decoder = json.JSONDecoder()
seen = kept = 0
text = ""
with open(src, encoding="utf-8") as f, open(out, "w", encoding="utf-8") as o:
    f.read(1)  # the opening bracket
    while chunk := f.read(8_000_000):
        text += chunk
        while True:
            text = text.lstrip(" ,\n\r\t")
            try:
                x, end = decoder.raw_decode(text)
            except ValueError:  # the question continues in the next piece, or the list ended
                break
            text = text[end:]
            seen += 1
            if x["question_type"] != "knowledge-update" or x["question_id"].endswith("_abs"):
                continue
            x["haystack_sessions"] = [
                [t for t in session if t["role"] == "user"] for session in x["haystack_sessions"]
            ]
            o.write(json.dumps(x) + "\n")
            kept += 1
print(seen, "questions read,", kept, "kept")
