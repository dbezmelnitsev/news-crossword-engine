# Improvement log

Written by the code after every round. Target: each persona solves 5 or 6 of 8 words.

| Round | News date | Sports | Entertainment | Current affairs | Personas in 5-6 | Distance from band |
|---|---|---|---|---|---|---|
| 1 | 2026-12-14 | 7 | 6 | 7 | 1/3 | 2 |
| 2 | 2026-12-15 | 7 | 7 | 8 | 0/3 | 4 |
| 3 | 2026-12-16 | 4 | 4 | 6 | 1/3 | 2 |
| 4 | 2026-12-17 | 6 | 6 | 7 | 2/3 | 1 |
| 5 | 2026-12-18 | 5 | 2 | 4 | 1/3 | 4 |

## Round 1 (2026-12-14)

Solved: {'sports_fan': 7, 'entertainment_fan': 6, 'current_affairs_fan': 7}. The creator expected {'sports_fan': 4.0, 'entertainment_fan': 4.0, 'current_affairs_fan': 4.0} before play.

Diagnosis: The puzzle was overall too easy, with sports_fan and current_affairs_fan solving 7 out of 8, and entertainment_fan solving 6. Headline-based clues level 1 were far too easily guessed across personas, even out-of-domain. We need to raise clue difficulty and rely slightly less on answers featured directly in headlines for 'other' topics.

What the creator changed:
- Raised base clue level target from 1 to 2 across multiple items.
- Shifted focus to using body text details for 'other' and off-domain items to prevent easy headline matching.

What its numeric model learned:
- p(solve | other topic, answer in headline, clue level 1) 0.50 -> 0.93 (n=12)
- p(solve | other topic, answer in body only, clue level 1) 0.50 -> 0.33 (n=4)
- p(solve | own topic, answer in headline, clue level 1) 0.50 -> 0.80 (n=3)
- p(solve | own topic, answer in body only, clue level 1) 0.50 -> 0.75 (n=2)
- p(solve | own topic, answer in body only, clue level 2) 0.50 -> 0.67 (n=1)

## Round 2 (2026-12-15)

Solved: {'sports_fan': 7, 'entertainment_fan': 7, 'current_affairs_fan': 8}. The creator expected {'sports_fan': 5.28, 'entertainment_fan': 5.45, 'current_affairs_fan': 5.29} before play.

Diagnosis: All three personas solved too many words (7, 7, 8 vs target 5-6). Level 1 clues and answers in headlines allowed cross-domain personas to easily guess words across the board. To reduce solves to the target range, we must eliminate Level 1 clues entirely and ensure more answers come from article bodies rather than headlines.

What the creator changed:
- Eliminated Level 1 clues in favor of Level 2/3 clues across all categories.
- Increased reliance on body-only facts rather than headline prominent names to reduce cross-domain easy guesses.

What its numeric model learned:
- p(solve | other topic, answer in headline, clue level 2) 0.50 -> 0.80 (n=3)
- p(solve | other topic, answer in body only, clue level 1) 0.33 -> 0.50 (n=6)
- p(solve | other topic, answer in body only, clue level 2) 0.50 -> 0.60 (n=8)
- p(solve | own topic, answer in body only, clue level 2) 0.67 -> 0.83 (n=4)

## Round 3 (2026-12-16)

Solved: {'sports_fan': 4, 'entertainment_fan': 4, 'current_affairs_fan': 6}. The creator expected {'sports_fan': 5.23, 'entertainment_fan': 5.23, 'current_affairs_fan': 5.77} before play.

Diagnosis: Sports and entertainment fans gave up early with only 4 solves because too many non-domain words were completely obscure (MITCHLEY, EISENKOT, ROGERS, CAMERON), causing consecutive misses. Meanwhile, cross-domain answers like FLEMING, ASLAN, SEMIS, and GATISS were too accessible across all personas. We need to calibrate clues so non-domain words are moderately guessable with letter patterns rather than impossible brick walls.

What the creator changed:
- Replaced obscure niche names (MITCHLEY, CAMERON) with slightly more accessible general interest terms.
- Tuned clue levels on crossover sports and entertainment terms to prevent 100% solve rates across all personas.

What its numeric model learned:
- p(solve | other topic, answer in headline, clue level 2) 0.80 -> 0.67 (n=10)
- p(solve | other topic, answer in body only, clue level 3) 0.50 -> 0.25 (n=2)
- p(solve | own topic, answer in headline, clue level 2) 0.50 -> 0.75 (n=2)

## Round 4 (2026-12-17)

Solved: {'sports_fan': 6, 'entertainment_fan': 6, 'current_affairs_fan': 7}. The creator expected {'sports_fan': 5.92, 'entertainment_fan': 6.11, 'current_affairs_fan': 6.41} before play.

Diagnosis: All three personas solved at least 6 words, with current_affairs_fan reaching 7, which exceeds the upper target bound of 6. The high success rate was driven by answers appearing in headlines combined with Level 1 clues across multiple entries. Additionally, EILISH caused a predictable error (solvers guessing 'BILLIE'), while general news clues allowed almost everyone to solve nearly everything.

What the creator changed:
- Discouraged answer_in_headline=true to prevent non-domain solvers from easily getting 6-7 solves.
- Increased clue difficulty target to Level 2 for cross-domain and current affairs words to moderate current_affairs_fan's score.

What its numeric model learned:
- no big shifts

## Round 5 (2026-12-18)

Solved: {'sports_fan': 5, 'entertainment_fan': 2, 'current_affairs_fan': 4}. The creator expected {'sports_fan': 5.63, 'entertainment_fan': 5.08, 'current_affairs_fan': 5.85} before play.

Diagnosis: Entertainment fan underperformed severely (2 solves) and gave up early, while current affairs fan also missed the target (4 solves). The reliance on obscure 'other' topics (MCCAIN, BARBIERI) and niche technical topics (NANDA) created too many unanswerable clues for cross-domain solvers.

What the creator changed:
- Increased entertainment topic allocation from 2 to 3 to help entertainment_fan reach 5-6 solves.
- Reduced 'other' topic entries from 2 to 1 due to high miss rates on obscure subjects.
- Softened Level 2 body clues for current affairs and entertainment to ensure domain fans reach the 5-solve threshold.
- topic mix {'sports': 2, 'entertainment': 2, 'current_affairs': 2, 'other': 2} -> {'sports': 2, 'entertainment': 3, 'current_affairs': 2, 'other': 1}

What its numeric model learned:
- p(solve | other topic, answer in body only, clue level 2) 0.56 -> 0.42 (n=24)
