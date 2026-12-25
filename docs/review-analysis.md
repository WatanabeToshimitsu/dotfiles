# Try a review with a change map

Use this local experiment to answer two questions before asking someone to
review a PR. Where did the deleted code go? Which callers or tests show what
will change for a user? The script provides locations. The reviewer or coding
agent chooses the topics and checks the evidence.

## Run on a pinned comparison

Use a trusted copy of this script and a trusted installation of TypeScript
(tested with Node 26 and TypeScript 5.8.2). Run from the target repository
root with both commits available locally. No checkout or project build is
needed. Keep the output private. Paths, suite names and source locations can
reveal project information.

```sh
tool=/path/to/dotfiles/scripts/review-analysis.cjs
ts_modules=/path/to/trusted/node_modules
trial=$(mktemp -d)
NODE_PATH="$ts_modules" node "$tool" "$base" "$head" > "$trial/facts.json"
```

Use the PR base and head commit IDs for `base` and `head`. The script pins
`full` to their unique merge base and the head. Run it again if either changes.
It reads committed blobs, ignores the working tree's source files and does
not run the reviewed code. The checkout, Git configuration and analyzer's own
Node module search path must be trusted.

## Choose what to review

1. Look at `warnings` and `changes`. Each zero-context hunk has a local ID,
   path and inclusive line ranges. Files without hunks, including images,
   have a file ID. Inspect them too.
2. Start a split or rename with `moves`. Compare the old and new `scope`,
   review repeated setup in `copies`, and read the lines left in
   `remaining.old` or `remaining.new`. An absent side of `remaining` means
   keep that entire original range. An empty array means every line on
   that side matched. Check imports and search for the old name in the head.
3. For a behavior change, use `anchors` to find examples of changed callers,
   other callers and tests or stories. Use `calls` to follow the rest. Check
   the actual control flow, including error handling after a callback.
   A reference alone does not establish a behavior.
4. Give the current coding agent the facts and the pinned diff. For example:

   > Group changes by the action a reviewer needs to decide on. For each
   > question, show the caller, the behavior before and after, and the test
   > assertion or missing check. Separate verified moves and background work.
   > Cite file and line ranges. Label tests you only read. Keep each change
   > ID under one primary topic, and cross-reference shared evidence as needed.

5. Save the result locally. A minimal `plan.json` for a two-hunk example:

   ```json
   {
     "full": "<merge-base>..<head>",
     "items": [
       {"title": "Can retrying charge twice?", "covers": ["F1.1", "F2.1"]}
     ]
   }
   ```

   Use the actual `full` and IDs. Additional evidence and code locations can
   live in the same file. Check the plan from the same repository:

   ```sh
   NODE_PATH="$ts_modules" node "$tool" "$base" "$head" "$trial/plan.json"
   ```

The check rejects stale ranges, missing, duplicate and unknown IDs. A valid
plan can still group unrelated changes, overlook a second behavior in one
hunk, or cite a weak test. To measure usefulness, compare with an ordinary
diff on comparable unfamiliar PRs. Record time to the first justified decision,
missed behavior and time spent preparing and correcting the map.

## Limits

- Move candidates require a unique, exact multiline match across changed
  files and a complete changed block on both sides. The parser recognizes
  top-level declarations, direct `test` and `it` calls, their `.each(table)`
  forms, and `beforeEach` and `afterEach`. A table counts once. A matched
  body can still behave differently in its new scope.
- The caller search uses the head's regular UTF-8 TS/TSX files up to 2 MB
  each. It uses relative and `src`-root imports, without loading project
  configuration, external libraries or plugins. It follows direct calls,
  callable arguments and JSX tags. It skips same-file calls except methods.
  Deleted symbols, wrappers, custom aliases and dynamic references can be
  missed. The role of a test or story is inferred from the filename.
- The CLI runs locally on demand. It sends no prompts, runs no project
  tests and writes no review decisions.

Run the synthetic regression test from the dotfiles root with
`NODE_PATH="$ts_modules" node --test test/review-analysis.test.cjs`.
