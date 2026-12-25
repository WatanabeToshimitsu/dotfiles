---
name: review-ml-results
description: Run, resume or verify experiments, including decisions from data without code changes. Review ML results, benchmarks, sampling, models, datasets, checkpoints, labels and inference pipelines.
---

# Review ML results

Start with the decision. State the strongest supported claim, the number that
matters, and what would change the decision. Stop when a bounded claim already
meets its stated criteria. Use the checks that could change the answer.

## Reuse an evaluation

- Pin the model and configuration. Check the data actually used at each
  training stage. Match stable source IDs across revisions, then overlapping
  intervals and shared recordings. Apply exclusions at the unit of the claim.
  For paired comparisons, intersect eligible sets and count independent units.
  Separate confirmed unseen data from a conditional pilot when history is missing.
- Trace one example before scaling up. Compare counts by class and timestamp
  at raw prediction, conversion, storage, and scoring. Check merged labels,
  irreversible score filters, units, and matching rules. Separate frames used
  for selection from labeled frames used for scoring. Distinguish missing
  predictions from missing labels. State the common classes, score range,
  and sampling times for a fair comparison. Evaluate wider coverage separately.

## Before a full run

Write the results page with made-up numbers, marked as such, before a costly
run. Give the conclusion and the decision for three outcomes: works, no better
than the cheap proxy, undecided. Trace one real example to its score by hand,
and simulate how often the decision rule gives each outcome at pilot rates.
After the user answers on the page, fix the primary measure, comparisons,
exclusions and decision rule. Report any later change as exploratory, with
its reason.

## Interpret the result

- Recompute the headline from counts. Name the denominator, exclusions, and
  aggregation unit. Compare within important slices and reweight both methods
  to the intended population when the mix differs. Flag missing coverage.
- Hold the claimed resource fixed. For data selection, compare equal samples
  and equal labeling effort separately. Show the delta against random selection
  and a cheap proxy such as object density at the same budget. Distinguish
  measured time from labels or other cost proxies.
- Choose thresholds on validation data and compare on untouched groups at the
  same operating constraint. Prefer paired differences or randomized allocation.
  Resample independent units (such as trips or sites), keeping related frames
  and pairs together. Separate training seed variation from test-set uncertainty.

If the evidence falls short, give the cheapest comparison that could falsify
the recommendation. Name the missing data and the result that would reverse it.

## Before relying on a result

As experiment lead, automatically run the
[independent check](../delivery-workflow/SKILL.md#independent-check) before
reporting a conclusion or starting a dependent costly run, even without a
code change or repository. Give the verifier the input revision, inclusion
rules, comparison unit, metric and decision threshold. Recompute from
authorized inputs before seeing the proposed result. A cache hit or matching
summary alone is insufficient. Limit the claim to the stages actually verified.

## Resume and hand off

For a single-file step without dependency tracking, use the
[resume hook](references/resume.md) in the runner from the first authorized run.

Keep project findings outside Git in
`${XDG_STATE_HOME:-$HOME/.local/state}/ml-experiments/<project>/notes.md`.
Use a stable project slug, such as the experiment directory name. On startup
read the header first. Check that `Root:` names this experiment's working
directory before reading further. On collision, use a distinct key. Recheck
the linked evidence when conditions change.

When authorized to save a finding, create private directories and files
(mode 700 and 600). Start with `# <project>` and `Root: <experiment root>`.
Keep only decisions that affect another run: conditions, result, what would
change the decision, and a pointer to the evidence. Omit raw examples,
credentials, and task status. In read-only work, return the note as a draft.
