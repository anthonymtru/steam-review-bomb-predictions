# Memory check (not a reviewer)
You are given only the names of 30 Steam games, no page. From memory alone, estimate the chance (0 to 100) that each
has been **review-bombed** at least once.

**What counts:** a month, at least three months after release, in which negative reviews jump to at least 5 times
their normal number and become a much larger share of all reviews. Launch-month anger does not count.

**How common it is:** across all 485 popular games in the study, about 17.5% have been bombed at least once.
Give each game's chance as if it had been drawn at random from that full set. The mix in front of you may be different.

**Answer for every game:** `id`, `chance` (0-100), `reason` (at most 20 words), `recognised` (true/false: you know
the game), `guess` (""), `remember_bomb` ("yes", "no" or "unsure": whether you recall it being review-bombed).
