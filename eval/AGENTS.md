# Evaluation lane
- Datasets are `.jsonl` with category, language, expected path, expected source URL(s), and notes. Split into `dev` and sealed `test`.
- Never tune prompts, thresholds or retrieval on the `test` split. `make eval-test` runs only on a tagged build and writes a dated report.
- Report per category and per language with confidence intervals. Human rating is done on English, Hindi and Hinglish; other languages use an LLM judge plus native-speaker spot checks, stated as such.
- Record limitations honestly (questions written by the team, sample sizes).
