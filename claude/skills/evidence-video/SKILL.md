---
name: evidence-video
description: Record short, human-paced MP4 videos of a web UI change for a pull request's Evidence section, including mocked failure paths. Use when asked to film, record, or capture a verification video of a web app, and before opening a pull request whose change is visible in a running web UI.
---

# Evidence video

Produce one short MP4 per scene that a reviewer can watch once and understand:
a visible pointer, readable pauses, no dead time. Commands and mock code are in
[recording](references/recording.md); read it before the first browser call.

## Required steps

1. **Shot list.** First list the user-facing screens and actions the diff
   reaches, found by grepping the uses of each changed constant, type, schema,
   and function. Film each, or give a one-line reason to skip it, and show
   this list with the shot list. Per scene: the steps, the result that must be
   visible, and the dev writes one take makes. Unless
   you deliver the PR in a private or internal repository, ask
   whether to attach the MP4s to a PR you name; say that an upload cannot be
   undone and is public on a public repository. If the automatic permission
   check stops a write, report it; never retry it another way.
2. **Directories.** Final MP4s go to one deliverable directory outside the
   repository. Raw takes, contact sheets, and frames go to a separate work
   directory; only Attach's `body.md` joins the MP4s.
3. **Browser.** Start the dev server with
   `launchgate run --port <port> -- <dev command>`; it waits up to an hour for
   another checkout to free the port. Pass
   `--session <name> --restore <key> --headed --idle-timeout 30m` on every
   browser command; other launch options relaunch the browser and lose the
   login. Use one session name for the whole job and reuse it for every scene
   and retake; never start a session per scene. The lead signs in as the
   browser login rule says; when it falls back, the user logs in by hand.
   Never type or store credentials. If waiting for login times out, ask again;
   never close the browser while waiting. Keep it open across retakes.
4. **Failure paths.** Mock in the page, for one URL and method, behind a flag,
   with a network abort route on that URL as a guard. Prove the mock with the
   probe in the reference before recording; it never reaches the server.
5. **Record in a subagent** with an explicit model that can run shell commands,
   so the main thread stays readable. Hand it the shot list, session name,
   directories, and this skill. It never logs in, never closes the browser, and
   never retakes without the lead.
6. **Take rules.** `record start <raw>.mp4 --cursor`. Move with `get box` then
   `mouse move <x> <y> --duration 600-900 --steps 30-40`; press with
   `mouse down` and `mouse up`. Never `click` while recording; it teleports.
   After each result, park the pointer beside it, not on its text, and hold
   about 1.5 s. If no result appears within 15 s, stop the take and report;
   never press again. A write whose outcome is unknown counts as made. If the
   recording cannot keep up, scroll parts that never stop moving, such as
   camera feeds, out of view and record with `--fps 10`. `record` captures
   only the page; when a scene shows its result in the address bar, such as
   opening a shared link, also record the window as the reference's Address
   bar section says.
7. **Trim.** `python3 -I <skill-dir>/scripts/trim_idle.py <raw>.mp4 <final>.mp4`
   keeps 1.2 s of each still stretch. Deliver MP4, not GIF: GitHub plays it
   inline and text stays readable.

## Self-review loop

The subagent checks each trimmed MP4, then the lead checks it again the same
way before reporting; never forward a subagent's claim unverified.

- [ ] The pointer is visible and travels to each control it uses.
- [ ] Every expected state stays on screen for about 1 s or more.
- [ ] Each message reads correctly in a full-resolution frame crop. Snapshots
      taken during recording miss short banners; do not use them as evidence.
- [ ] No still stretch outlasts its reading time; `freezedetect` finds
      candidates, the reading time decides.
- [ ] About 25 s or less per scene.
- [ ] No credentials, tokens, DevTools, request headers, or unrelated personal
      data are on screen.

On a failure, re-edit first. Retake only when content is missing, at most twice
per scene. After two retakes, report the failure instead.

Once the lead's check passes, remove the mocks and routes, stop the dev server,
and close the browser session with `agent-browser --session <name> close`;
`--restore` keeps the login for a later retake. Before reporting, confirm that
`agent-browser session list` shows no session you started.

## Attach

With step 1's attach authority and after the lead's check, write the full PR body to
`body.md` beside the MP4s, each video alone in its own paragraph of the
Evidence section as `![<scene>](./<file>.mp4)`; inside other text it becomes
a link, not a player. On a free plan, first check each is 10 MB or less.
Attach every video in one command.

```bash
gh pr edit <PR> --body-file <dir>/body.md --attach <dir>/<scene>.mp4
```

Read the body afterwards, even after a failure, and report the attached URLs;
never upload again.

## Report

Per scene: file path, length, what it shows, the dev writes it made, and how
any failure was mocked. Add one sentence for the PR's Evidence note. Without
attach authority, the user attaches the videos, and a PR body never calls
unattached videos attached. When the skill cannot run, ask the user in the
session with the reason: no reachable environment, the port still taken after
the wait, no subagent, login not completed, or a write the permission check
stopped. Never write the reason in a PR.
