# Labelling

Issue #8. **No human labels exist yet.**

## For a reviewer

**Easiest: the labelling form.** A private worksheet published for the
maintainer at <https://claude.ai/artifact/D15e9BaMQYm49T4M6GB8uC> shows one
candidate at a time, saves each reviewer's labels under their own account
(another reviewer cannot read them), and lets Claude collect them for
commit. A second reviewer needs the maintainer to share it with them at
Contributor level. Its source is `form/template.html`, built from the
candidate files by `form/build.py`, which never reads the selector's file.
It can also export the same CSV as below.

**Or by hand:**


1. Read [`../annotation-guide.md`](../annotation-guide.md). Propose edits
   before you start; record the guide version you used.
2. Copy `TEMPLATE.csv` to `<your-reviewer-id>.csv` (a pseudonym is fine).
3. Label the 20 candidates **in the order the file lists them** (the order is
   shuffled with seed 20261116 so the two sources are mixed). Read each
   candidate in [`../candidates.md`](../candidates.md) (RM-C…) or
   [`../candidates-external.md`](../candidates-external.md) (RM-E…).
4. `label` must be `keep`, `do-not-keep` or `uncertain`. Answer the four
   criterion columns with `yes`, `no` or `unknown`. Fill the remaining columns
   as the guide's "Required metadata" section asks.
5. **Do not open [`../selector-dispositions.md`](../selector-dispositions.md)
   or another reviewer's file until your labels are committed.**

Expect roughly five minutes per candidate.

## Known blinding limits

- RM-C1 to RM-C6 were published with the selector's proposed labels inline
  from 2026-11-04 (PR #35) until they were moved on 2026-11-16. A reviewer who
  read the earlier version has seen those guesses. Record that in `notes`.
- Until 2026-12-03 the RM-C entries also carried selector-written
  "Alternatives" and "Timing data for #33" paragraphs, which hinted at its
  view. Those have moved to `selector-dispositions.md`, so all 20 entries now
  use comparable factual fields. The RM-C entries are still longer and more
  detailed than the RM-E ones, because more is known about this repository.
- The selector chose all 20 candidates knowing the project's thesis.

## After two or more reviewers have labelled

```bash
python research/memory-worthiness/labels/agreement.py \
  research/memory-worthiness/labels/<r1>.csv research/memory-worthiness/labels/<r2>.csv
```

This prints raw agreement, Cohen's kappa and every disagreement. With one
reviewer there is nothing to compute, and no agreement figure may be reported.
Adjudication is then written up by hand, keeping uncertain and do-not-keep
cases in the published set.
