"""
Eval harness (roadmap step 3): measure quality with numbers so regressions get
caught before a user notices.

For each case:
  * retrieval accuracy  — does the answer cite the expected source doc?
  * honesty             — do off-topic questions come back ungrounded?
  * (optional) LLM judge — Claude grades groundedness 1-5, if ANTHROPIC_API_KEY is set.

    python -m eval.run_eval

Exits non-zero if retrieval accuracy or honesty falls below threshold, so CI can
gate on it.
"""
from __future__ import annotations

import os
import re
import sys

from appsec_rag import answer, build_index, retrieve

from eval.dataset import CASES

RETRIEVAL_THRESHOLD = 0.80
HONESTY_THRESHOLD = 1.0  # every off-topic case must refuse

CORPUS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "corpus")


def llm_judge(client, question, ans_text, citations):
    prompt = (
        "You are grading a security assistant's answer. Score 1-5 how well the answer is "
        "GROUNDED in and consistent with its cited sources and actually addresses the question "
        "(5 = fully grounded and on point, 1 = ungrounded or wrong). Reply with ONLY the digit.\n\n"
        f"Question: {question}\nCitations: {citations}\nAnswer: {ans_text}"
    )
    msg = client.messages.create(model=os.getenv("ANALYSIS_MODEL", "claude-sonnet-4-6"),
                                 max_tokens=5, messages=[{"role": "user", "content": prompt}])
    text = "".join(b.text for b in msg.content if getattr(b, "type", None) == "text")
    m = re.search(r"[1-5]", text)
    return int(m.group(0)) if m else None


def main() -> int:
    build_index(CORPUS)
    client = None
    if os.getenv("ANTHROPIC_API_KEY"):
        import anthropic
        client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    ret_total = ret_hit = 0
    hon_total = hon_ok = 0
    judge_scores = []

    for c in CASES:
        results = retrieve(c["q"], k=4)
        sources = [r.source for r in results]
        if c["expect"] is None:
            hon_total += 1
            ok = len(results) == 0
            hon_ok += ok
            print(f"  [{'ok ' if ok else 'MISS'}] honesty: {c['q'][:48]!r} -> {sources or 'refused'}")
        else:
            ret_total += 1
            hit = c["expect"] in sources
            ret_hit += hit
            print(f"  [{'ok ' if hit else 'MISS'}] retrieval: {c['q'][:48]!r} -> want {c['expect']}, got {sources[:2]}")
            if client and hit:
                ans = answer(c["q"])
                score = llm_judge(client, c["q"], ans.text, ans.citations)
                if score:
                    judge_scores.append(score)

    ret_acc = ret_hit / ret_total if ret_total else 0
    hon_acc = hon_ok / hon_total if hon_total else 1
    print("\n=== eval report ===")
    print(f"retrieval accuracy : {ret_acc:.0%}  ({ret_hit}/{ret_total})   threshold {RETRIEVAL_THRESHOLD:.0%}")
    print(f"honesty (refusals) : {hon_acc:.0%}  ({hon_ok}/{hon_total})   threshold {HONESTY_THRESHOLD:.0%}")
    if judge_scores:
        print(f"LLM-judge grounded : {sum(judge_scores)/len(judge_scores):.2f} / 5  (n={len(judge_scores)})")
    else:
        print("LLM-judge grounded : skipped (set ANTHROPIC_API_KEY to enable)")

    ok = ret_acc >= RETRIEVAL_THRESHOLD and hon_acc >= HONESTY_THRESHOLD
    print("\n" + ("PASS" if ok else "FAIL — quality below threshold"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
