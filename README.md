# News Crossword: a feedback-learning creator

A small, reproducible AI-agent system for generating daily-news crossword puzzles, evaluating them under information-limited personas, and adjusting difficulty across rounds. No paid model or API key is necessary.

## Quick start

Python 3.10+ (tested on 3.12). Internet access is needed to retrieve the dated Guardian news archive; clean article text is cached locally and never included in this repository. Install dependencies:

```shell
python -m pip install -r requirements.txt
python engine.py train --dates 2026-12-24 2026-12-25 2026-12-26 2026-12-27 2026-12-28
python engine.py final --dates 2026-12-29 2026-12-30 2026-12-31 --submission-date 2027-01-01
python check_puzzle.py output/final-1.json output/final-2.json output/final-3.json
python -m unittest -v tests
```

`train` is a single command that creates five puzzles, runs all three players on each, and automatically updates the creator's state after each round. It overwrites results with a fresh baseline. `final` freezes the final policy, verifies that its three dates are disjoint from training and includes the calendar day before the intended submission date. For a later actual submission, change the submission date and the third holdout to its preceding date; do not retrain using a holdout.

`sources_manifest.json` records exact dated article URLs used, enabling replay against the same set (publisher content may change). To acquire a fresh day's news, use `python ingest.py YYYY-MM-DD`; the final command automatically fetches each date it needs. Source publication timestamps are parsed from article metadata using UTC news-day boundaries, not from search-result timestamps. The archive could time out or have insufficient eligible articles; the system fails visibly rather than inventing news.

## Design

- **Acquisition**: fetch actual daily news from sport/football, culture/music/film, and world/politics/business/technology sections. Parse article body and timestamp; retain title and URL as citation. The optional local `.cache/` contains transient source articles and is ignored by Git.
- **Creator**: extracts crossword-length topical words and names appearing in news articles. There are two clue types: a short masked headline fragment, or a short masked article-body fragment for a term absent from that day's headlines. It prefers names and domain terms over filler. Each puzzle uses eight distinct articles.
- **Grid**: bounded randomized constraint search (seeded by date and policy round). It intersects matching letters only, avoids side-adjacency and merged runs, and numbers across/down starts in row-major order. Eight connected words, 9×9 grid, one source per answer. The official checker is run against all puzzles by the engine.
- **Player**: fixed, deterministic context-retrieval policy. It gets clues, coordinates and lengths, plus unrestricted headlines and full extracted bodies only for its persona's focus. Its guesses are ranked by contextual match; crossing letters are unlocked only after a successful guess. A separate referee knows the answers and returns success/failure only. A new player is initialized for each puzzle. Three, four or six consecutive misses stop the respective personas.
- **Learning**: start with two headline clues and evenly weighted topic allocations. After a round, compute average solve count and mean absolute distance to 5.5. Adjust the headline quota according to error, and multiplicatively update private-topic weights according to each persona's deficit. Future puzzles use new weights, not edited prompts. This is a transparent feedback controller over a constrained search policy, not LLM fine-tuning. It never observes hidden player state or the next day's articles when updating.
- **Evaluation**: report results from five dates; freeze policy for three holdout dates. An independent untrained baseline on those same dates measures improvement without updating the policy or choosing a better-looking output. Improvement means closeness to the target, not simply more answers.

## Output

`output/train-1.json` … `train-5.json`, `improvement_log.json` (scores, clue mix, state before/after, changes), `policy.json`, `final-1.json` … `final-3.json`, `final_metrics.json`. The three final JSON files follow the supplied checker format. The original checker and example are provided for local validation.

## Limitations / honest interpretation

Clues use grounded cloze fragments instead of clever paraphrases; the player is much better at exact retrieval than a human with imperfect recollection, and does not reason semantically or change its attention. The policy can exploit the difference between headlines and full-body access. Holdout results establish improvement against this fixed simulator, not a claim of human enjoyment or genuine general intelligence. Real readers should be tested with paraphrased clues, random reading/recall, different publishers and an independent language model; the same feedback-only learning loop can then optimize for them. Live news availability and edited articles may change a fresh replay.

Optional human play: `python play.py output/final-1.json`. Enter the crossword entry ID and a guess; the answers are not displayed by the CLI. The one-page summary is in `one_page.pdf` and `one_page.md`.
