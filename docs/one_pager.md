# Crossword engine that learns: one page

Daniil Bezmelnitsev · © 2027, all rights reserved, shared for evaluation only

**Key choices.** News comes from the Guardian API. It gives full article text by date and section, so "reads full articles on sport, only headlines for the rest" is modelled exactly, not approximated. The work is split by what each part does well. The LLM proposes answers and writes clues. Code checks every answer is literally in its source article. A randomized search builds valid 9×9 layouts, thousands per day, and the checker's own rules are enforced. A small numeric model picks the layout whose expected score lands in 5–6 for all three personas. The player is a separate fixed prompt at temperature 0 with no memory. It plays like a person with a pencil: surest answers first, clashing guesses erased, then a second pass on the blanks using its own crossing letters. The give-up rule is applied in code.

**How the creator improves itself.** After each round two things happen, with no human in between.

1. *Numeric.* A 12-cell table (own topic or not × answer in headline or only in the body × clue level 1–3) counts who solved what. Words a persona never reached because it gave up are skipped, not counted as misses.
2. *Verbal.* The LLM reads every guess, including wrong ones like BILLIE for EILISH. It then rewrites its topic mix, lessons and notes for the next generation prompt. Code bounds what it may change.

**What it learned.** It started knowing nothing (p = 0.5 everywhere) and predicted 4/8 for everyone. After 5 rounds:

- A headline word with a direct clue is solved by off-topic readers 91% of the time (n = 33). These words make a puzzle too easy.

- A body-only word with a level-2 clue drops to 42% for off-topic readers (n = 24). The persona's own topic stays at 82–92%.

- So difficulty comes from where the answer sits and how the clue points to it, not from the topic alone.

The verbal lessons moved from "use more headline words" (round 1) to "avoid headline answers for non-domain words, but keep body names recognisable". The second half came from round 3, where three obscure names in a row made two personas give up.

**Did it improve?** Partly, and measurably. On the same 3 unseen days (29–31 Dec), the learned creator put 6 of 9 persona-puzzles in the 5–6 band, with a total distance of 3 from the band. The untrained creator got 4 of 9, with a distance of 6. The learned creator never made a persona give up; the untrained one did three times. Its forecasts also got better: the average error between predicted and actual solves per persona fell from 2.7 words in round 1 to 0.7 in the final run. Its misses all lean to one side, one word too easy. Honest caveat: 3 days × 3 personas is a small sample, and round 5 (2/8 for entertainment) shows how noisy a single puzzle is with a 3–4 miss give-up rule.

**What I rejected.**

- Letting the LLM draw the grid: it is unreliable at spatial constraints.

- Trusting the model's own "this is hard" label without measuring it.

- Fine-tuning or RL: 5 rounds is far too little data. A counted table is honest at n = 100.

- Changing the player between rounds.

- Scraping news sites: the Guardian API is clean and licensed.

**Where my player is unlike a real person.** It reads the whole day's articles on its topic with perfect recall. It never mis-remembers a spelling unless the clue misleads it. Its general knowledge is a language model's, so it knows obscure politicians and athletes that most fans wouldn't. It cannot be tired, bored or pleased by a clever clue, so "would we enjoy it" is not measured. I judged that by reading the puzzles. It also gives up strictly by count, while a person might skip a clue and come back.

**Limits and next steps.**

- Free Gemini quotas forced the creator to switch models during the run (it is logged). The player stayed on one model throughout.

- Next I would run 3 player samples per puzzle to cut noise.

- I would add word familiarity (a frequency prior) as a 4th feature.

- I would let the creator choose clue wording per persona mix, not only per word.
