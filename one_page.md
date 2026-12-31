# How the crossword engine works

Vidhi Thakkar | dubdub AI Engineer Intern assignment

**The approach**

The tricky part of this assignment wasn't fitting eight words into a grid. It was making a puzzle that was neither too easy nor too difficult for any of the three readers. The prototype uses Python and a simple design that makes this behaviour easy to measure.

The creator reads news from a specific date, picks names and terms from the headlines and articles, and turns them into short fill-in-the-blank clues. It then tries different placements on a 9×9 grid until all eight words are connected. Each word has its own news source, and the provided checker verifies the finished puzzle.

**How the creator learns**

The sports fan gets the full sports articles, but only headlines for everything else. The other two readers get the same treatment for their respective interests. A player only receives the clues, word lengths and letters it has correctly guessed. It does not get the answer key.

Initially, the creator makes just two clues from headlines. The remaining six depend on article details. After a round, it looks at the number of correct answers. If people are struggling, it increases the number of headline clues. When one persona is struggling more than another, it gives that topic slightly more weight. The next puzzle is generated with those updated settings. This happens automatically for all five rounds.

**What happened during the run?**

The first puzzle was too hard: all three players solved only four words. Rounds two and three were better, but the fourth showed that different news can make a puzzle harder again. The creator responded by increasing its headline clues to five. By round five, all three personas solved six words.

On three unseen dates (29, 30 and 31 December), the final creator produced puzzles where each persona solved 6/8. The original, untrained creator scored 4/8 on those same dates. The average distance from the target of 5.5 fell from 1.5 to 0.5. Every generated puzzle passed the supplied checker.

**Why this design, and what still needs work?**

Instead of using an LLM to generate the entire crossword and hoping the grid was valid, the prototype uses explicit placement rules and a small feedback-based difficulty controller. It is easier to debug and doesn't require a paid API. The main downside is that the clues are fairly literal.

The player also has much better recall than a real reader. It looks for matching words in the articles rather than understanding the news the way a person would. The results show that the creator learns to balance these three simulated readers. They do not prove the puzzles are equally enjoyable for real people. The next step is to test more natural, paraphrased clues with actual readers.

The README has the commands to reproduce the run and play a puzzle manually.
