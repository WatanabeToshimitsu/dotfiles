# Japanese voice turns in Herdr

Run `herdr-talk` in a dedicated local Herdr pane. From a checkout, run
`.shell-utils/herdr-talk`. It stays in the foreground. Ctrl+C stops the
process. No startup job or new hook is installed.

Requires macOS 26 or later, the matching Apple command line tools, Python 3,
the Kyoko system voice and an installed Japanese SpeechTranscriber model.
Tested with Herdr 0.9.5. Both the native Herdr session integration and
[the status hook](herdr.md) must be active for Claude Code and Codex CLI.
The first microphone request may require approval for the hosting terminal.

## Conversation

The process checks the current server every two seconds while waiting. It
includes existing and new sessions with unique session IDs. A question comes
from the final reply's user action. The next voice turn after a spoken reply
can also read the short current-step summary. It does not narrate the full
terminal or infer questions from arbitrary output.

Only one session asks for attention at a time. Listen for the cue before
speaking. The microphone opens for each answer, waits up to seven seconds for
speech and ends after about 1.5 seconds of silence. An utterance that reaches
30 seconds is discarded. Use a headset in a shared room.

| Say | Effect |
| --- | --- |
| どうぞ | Hear the goal and question, then dictate a reply or a follow-up question. |
| 送信 | Send only after hearing the readback. Any other confirmation cancels. |
| 次の人 | Move this item to the back for at least a minute. |
| あとで | Defer this item for ten minutes. |
| 終わり | Dismiss the current request without answering it. |
| この人は外して | Exclude this session until the voice process restarts. |
| 音声停止 | Stop during a listening window. Ctrl+C works at any time. |

Silence at the invitation pauses reminders for a minute. Press Enter in the
voice pane to hear the available agents and say a number like 「2番」 to start
a conversation yourself. You can still type in the agent panes.

## Boundaries

- The microphone is off between turns. Audio recognition and synthesis run
  locally. The helper does not save audio or transcripts. Confirmed text goes
  to the selected CLI and follows its normal provider and history settings.
  Anyone nearby can hear spoken tasks and respond. This is not speaker verification.
- Resolve permission and choice dialogs on screen. The helper never presses
  keys. It checks session identity, turn, status and the visible input prompt
  before calling `agent.prompt`. Unknown layouts and drafts can prevent a reply.
  Herdr cannot atomically check a draft and submit. Avoid typing or switching
  sessions during final confirmation. A submission acknowledgement does not
  prove that the model started. Check the pane after a connection error.
- Existing status labels can be stale if a hook failed. Restarting the helper
  forgets deferrals and exclusions. Starting a second copy of the same command
  is blocked by a file lock.

## Checks

Run `python3 -B test/test_herdr_talk.py` for the queue and delivery guards.
To test the Japanese recognizer without opening the microphone, pass a short
audio file to `swift scripts/herdr-listen.swift sample.aiff`. With no argument
the helper requests microphone access.

For a live check use two disposable agents. Make each ask a question, say
「次の人」, then 「どうぞ」, dictate a reply and confirm with 「送信」. Check that
only the second agent receives it. Repeat while answering by keyboard before
voice confirmation. Verify that no second reply arrives and Ctrl+C stops the
voice process.
