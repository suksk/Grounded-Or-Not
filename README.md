# Grounded or not

A small checker that takes a reference text and an AI answer, and returns a verdict for each claim: `supported`, `contradicted` or `not_supported`. It uses only the Python standard library (3.10 or later) and runs offline.

## Run

- Three built-in examples: `python grounded.py`
- Your own text (two UTF-8 files): `python grounded.py reference.txt answer.txt`
- Tests: `python -m unittest -v` (5 pass, 2 expected failures)

From Python, call `grounded.check(reference, answer)` with two strings.

## How it works

The CLI prints JSON. Each claim has a `verdict`, an `evidence_sentence` and a `reason`.

The checker compares ordered tokens with individual reference sentences. It ignores case, whitespace, terminal sentence punctuation, list markers, articles and a leading “Yes,” and expands negation contractions. Questions in the reference are not used as evidence. A narrow rule recognizes explicit affirmative and negative pairs. If the reference contains both, the verdict is `not_supported`. For `not_supported`, evidence is `null` and the reason quotes the closest sentence when one exists.

## Why no LLM

Rules are reproducible, free and testable. I preferred missing a valid claim over approving an invented one. The cost is that valid paraphrases are not recognized.

## Known limitations

- A verbatim claim can get `supported` even when another sentence or heading restricts it (expected failure in the tests).
- Abbreviations such as “U.S.” split sentences and can cause a false `supported` (expected failure in the tests).
- Valid paraphrases, equivalent numbers such as “two weeks” and “14 days,” and claims that need multiple reference sentences can be marked `not_supported`.
- Contradictions such as incompatible deadlines usually fall through to `not_supported`. The closest sentence can be irrelevant.
- A heading or line without punctuation is joined to the text that follows unless a blank line or list marker separates them.
- Compound sentences with unusual subject or verb forms can leave several assertions in one record.
- Ignoring articles can conflate an article with a label such as “A.”
- It does not flag facts the answer omitted.

## How I checked it

I built it with Codex, then had Claude probe it with adversarial cases. This found false `supported` results from wrapped lines and from questions, which are now fixed and tested.

## What I would change

First, check for nearby conditions and exceptions that restrict a matched sentence.