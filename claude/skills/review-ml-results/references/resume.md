# Resume a single-output step

Wrap the step in the experiment runner **from its first run**. Use this for
a trusted local command with a dedicated output path on a filesystem that
supports exclusive file creation. Prefer the project's own dependency
tracker if it already checks these inputs. Keep the original permission and
compute checks. The helper runs the command when the output is new.

Set `skill` to this skill's directory on the execution host. Example:

```sh
python3 "$skill/scripts/resume.py" --output run/metrics.json \
  --input evaluate.py --input split.csv --input config.json --input model.bin \
  --param "image=$image_digest" -- \
  python3 evaluate.py --split split.csv --config config.json --model model.bin --out run/metrics.json
```

- Create the output directory first. Declare every file affecting the result,
  including imported code, or use an immutable manifest with content digests.
  For large inputs use a verified dataset revision or model digest. Pass
  relevant environment and runtime versions as repeated `--param` values.
  The helper cannot discover omitted dependencies. Avoid secrets in argv.
- The command must finish the work and validate its output before exiting
  successfully. Do not pass a background launcher. The helper checks for a
  nonempty regular file, not the meaning of its contents.
- The adjacent `<output>.ml-run.json` holds digests of the ordered inputs
  (declared path, resolved path and contents), working directory, command,
  parameters, and output. Keep it private alongside the result. A matching
  pair skips the command and returns zero. Receipts created before resolved
  paths were recorded cannot verify the original targets and will stop reuse.
- On nonzero exit, stop the pipeline. Inspect incomplete runs and conflicting
  evidence. Wait for any writer. Use a fresh path for an authorized rerun,
  changing both the wrapper and command paths. Never bless an old result by
  manufacturing a receipt. Do not put an existence-only skip before the hook.
