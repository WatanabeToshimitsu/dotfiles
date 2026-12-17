---
name: review-ml-results
description: Review machine learning experiment results, benchmark comparisons, or annotation sampling studies before recommending a model, dataset, or rollout. Use when interpreting metrics or checking whether a claimed gain holds.
---

# Review ML results

Start with the decision. State the strongest supported claim, the number that
matters, and what would change the decision. Stop when a bounded claim already
meets its stated criteria. Use the checks that could change the answer.

- Recompute the headline from counts. Name the denominator, exclusions, and
  aggregation unit. Compare within important slices and reweight both methods
  to the intended population when the mix differs. Flag missing coverage.
- Hold the claimed resource fixed. For data selection, compare equal samples
  and equal labeling effort separately. Show the delta against random selection
  and a cheap proxy such as object density at the same budget. Distinguish
  measured time from labels or other cost proxies.
- Trace training, tuning, and evaluation back to source groups. Reserve unseen
  groups at the level of the claim. Choose thresholds on validation data and
  compare on untouched data at the same operating constraint.
- Check assignment and uncertainty. Prefer paired differences on the same
  examples or randomized allocation. Resample independent units (such as trips
  or sites), keeping related frames and pairs together. Separate training seed
  variation from test-set uncertainty.

If the evidence falls short, give the cheapest comparison that could falsify
the recommendation. Name the missing data and the result that would reverse
your verdict. Do not infer uncertainty from counts of correlated rows alone.
