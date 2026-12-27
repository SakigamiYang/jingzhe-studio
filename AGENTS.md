# Jingzhe Studio

Whenever a change affects script tags, update the DeepSeek drafting prompt in
`prompts/惊蛰口播稿.md` in the same change. Put model-facing rules before
`## 我的输入`, the cutoff used by `writer.generate`. Keep syntax, limits,
inheritance, examples and automatic versus manual behavior consistent with
the parser and the in-app reference. Verify the outgoing prompt with mocked
requests and run the relevant parser tests.
