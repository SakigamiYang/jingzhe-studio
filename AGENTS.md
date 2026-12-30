# Jingzhe Studio

Whenever a change affects script tags, update the DeepSeek drafting prompt in
`prompts/惊蛰口播稿.md` in the same change. Put model-facing rules before
`## 我的输入`, the cutoff used by `writer.generate`. Keep syntax, limits,
inheritance, examples and automatic versus manual behavior consistent with
the parser and the in-app reference. Verify the outgoing prompt with mocked
requests and run the relevant parser tests.

## Temporary audio and video

- After a successful internal test, delete the temporary audio and video
  files generated solely for that test without asking for confirmation.
- Keep previews generated for the user until they have listened or watched.
  Then ask whether to delete those temporary files. Delete them promptly
  only after the user confirms.
- Limit cleanup to temporary media from the relevant test or preview.
  Preserve source assets, voice references, drafts, and final exports.
