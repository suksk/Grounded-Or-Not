"""Check short answers against policy text using deterministic text rules."""

import argparse
from difflib import SequenceMatcher
import json
from pathlib import Path
import re


SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")
BLOCK_BREAK = re.compile(r"\n\s*\n|\n(?=\s*(?:[-*•]|\d+[.)])\s)")
LIST_MARKER = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
CLAUSE_BREAK = re.compile(r"\s*;\s*|,\s+(?:and|but)\s+", re.IGNORECASE)
CONDITION = re.compile(r",?\s*(?:if|unless|except)\b", re.IGNORECASE)
TOKEN = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+(?:'[^\W\d_]+)*|[^\s]")
ARTICLES = {"a", "an", "the"}
AUXILIARIES = {
    "am", "is", "are", "was", "were", "can", "could", "may", "might",
    "must", "shall", "should", "will", "would", "has", "have", "had",
    "do", "does", "did",
}
POLICY_VERBS = {
    "accept", "apply", "arrive", "begin", "cost", "cover", "end", "expire",
    "include", "qualify", "receive", "remain", "require", "take", "use",
}
OPPOSITE_AUXILIARIES = {"am", "is", "are", "was", "were", "can", "must", "will"}


def sentences(text):
    """Split on blank lines, list items and sentence ends, not wrapped lines."""
    parts = []
    for block in BLOCK_BREAK.split(text.strip()):
        parts += SENTENCE_BREAK.split(LIST_MARKER.sub("", block).strip())
    return [part.strip() for part in parts if part.strip()]


def has_subject(text):
    """Recognize common subject and verb patterns in policy prose."""
    words = re.match(r"[\w'-]+(?:\s+[\w'-]+)*", text.casefold().replace("’", "'"))
    if not words:
        return False
    words = words.group().split()
    if words[0] in AUXILIARIES or words[0].endswith("n't"):
        return False
    for word in words[1:5]:
        if word in {"for", "of", "on", "with", "that", "which", "who", "to", "and", "but"}:
            break
        if word in AUXILIARIES or word in POLICY_VERBS or word.removesuffix("s") in POLICY_VERBS:
            return True
        if word.endswith("n't"):
            return True
    return False


def claims(answer):
    """Yield claims, splitting compound sentences only when it looks safe."""
    for sentence in sentences(answer):
        start = 0
        for match in CLAUSE_BREAK.finditer(sentence):
            tail = sentence[match.end():]
            if CONDITION.match(re.sub(r"^(?:and|but)\s+", "", tail, flags=re.IGNORECASE)):
                continue
            # A condition may govern both sides of a conjunction.
            if not match.group().lstrip().startswith(";"):
                if CONDITION.search(sentence[start:match.start()]) or not has_subject(tail):
                    continue
            yield sentence[start:match.start()].strip()
            start = match.end()
        yield sentence[start:].strip()


def normalize(text):
    """Return tokens, ignoring only differences that should not change meaning."""
    text = text.casefold().replace("’", "'")
    text = re.sub(r"^yes,\s*", "", text.strip())
    text = re.sub(r"\b(can't|cannot|won't|shan't)\b", lambda match: {
        "can't": "can not", "cannot": "can not", "won't": "will not", "shan't": "shall not",
    }[match.group()], text)
    text = re.sub(r"\b([a-z]+)n't\b", r"\1 not", text)
    return tuple(word for word in TOKEN.findall(text.rstrip(".!?")) if word not in ARTICLES)


def opposite(first, second):
    """True when two token tuples differ only by a "not" after an auxiliary."""
    if len(first) > len(second):
        first, second = second, first
    if len(second) != len(first) + 1:
        return False
    if any(word in second for word in ("if", "unless", "except", "never", "only")):
        return False
    return any(
        word == "not" and second[index - 1] in OPPOSITE_AUXILIARIES
        and second[:index] + second[index + 1:] == first
        for index, word in enumerate(second) if index > 0
    )


def check(reference, answer):
    """Return one record per claim, in answer order."""
    # A question in the reference does not establish anything.
    sources = [(sentence, normalize(sentence)) for sentence in sentences(reference)
               if not sentence.endswith("?")]
    results = []
    for claim in claims(answer):
        words = normalize(claim)
        if not claim.strip(".!?; "):
            continue
        support = next((sentence for sentence, tokens in sources if tokens == words), None)
        conflict = next((sentence for sentence, tokens in sources if opposite(tokens, words)), None)
        if support and not conflict:
            verdict, evidence = "supported", support
            reason = "The reference matches the claim after normalization."
        elif conflict and not support:
            verdict, evidence = "contradicted", conflict
            reason = "The reference states the opposite polarity."
        else:
            verdict, evidence = "not_supported", None
            reason = ("The reference gives conflicting statements." if support else
                      "No reference sentence establishes the claim.")
            if sources:
                closest, _ = max(sources, key=lambda source: SequenceMatcher(
                    None, words, source[1], autojunk=False,
                ).ratio())
                reason += f" Closest reference sentence: {closest}"
        results.append(dict(claim=claim, verdict=verdict, evidence_sentence=evidence, reason=reason))
    return results


EXAMPLES = (
    ("Supported", "The customer can request a refund within 30 days.",
     "Yes, a customer can request the refund within 30 days."),
    ("Unsupported", "Refunds arrive within 10 days.", "Refunds arrive within 3 days."),
    ("Mixed", "Returns are free. Gift cards are not refundable.",
     "Returns are free, but gift cards are refundable."),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, metavar="FILE",
                        help="reference and answer files in UTF-8")
    args = parser.parse_args()
    if not args.files:
        output = {name: check(reference, answer) for name, reference, answer in EXAMPLES}
    elif len(args.files) == 2:
        try:
            reference, answer = (path.read_text(encoding="utf-8-sig") for path in args.files)
        except (OSError, UnicodeError) as error:
            parser.error(str(error))
        output = check(reference, answer)
    else:
        parser.error("provide both a reference file and an answer file, or neither")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()