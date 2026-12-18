# Scheduled and unattended repository work

Planning a run authorizes neither its launch nor any write. The user approves
each run.

## Runners in use

- One bounded unattended run: the proposing session launches
  `claude -p --model <model> --permission-mode auto --max-budget-usd <usd> --output-format stream-json --verbose "/goal <condition>"`
  and keeps the stream for the record. `--max-budget-usd` works only with
  `-p`; pick it from `plan-budget.py check --usd <usd>`.
- Recurring local read-only checks: a Desktop scheduled task
  (https://github.com/WatanabeToshimitsu/dotfiles/issues/60).

Confirm a runner's current capabilities before proposing one not listed here.

## The goal is the run's contract

The `/goal` text states:

- the one issue the run may take, and the branch, worktree, and PR it may
  write to; everything else stays read-only
- the publication it may do, such as pushing that branch and opening one PR.
  Interactive PR approval does not carry over to an unattended run. Never merge.
- a completion state the goal evaluator can judge from the conversation, and
  the evidence to print
- when to stop: a check still failing after three fixes, the same failure twice
  in a row, a permission denial, an out-of-scope change or decision, or the
  time limit. On stopping, print what was tried and what still fails.
- the status line to the proposing session, as in [goals](goals.md)

## After the run

Before reporting, rerun the run's key check yourself, and compare remote
branches, PRs, worktrees, and the main checkout with a snapshot taken before
launch. Record in the issue the elapsed time, human interventions, usage,
where the run stopped, the evidence, and what is left to clean up. Example:
https://github.com/WatanabeToshimitsu/dotfiles/issues/428.
