# Rule-set value sources

Every value in the rule-set YAML files has a `status`:

| status | meaning | may drive a Certified stat? |
|---|---|---|
| `official` | Read in the governing body's current rulebook text, cited with edition and article | yes |
| `secondary` | Confirmed on 2026-12-14 by at least one reputable secondary source agreeing with no credible conflict (official rulebook sites were blocked by this environment's network) | no; Provisional at most |
| `unverified` | Engineering knowledge, not yet confirmed from any source in this project | no; the event engine treats dependent outcomes as needing review |

Upgrading a value to `official` requires the rulebook edition, article number and a reviewer. The
rulebooks to read are: FIBA Official Basketball Rules 2026 + Basketball Equipment 2026 (valid from
1 Oct 2026), FIBA 3x3 Rules of the Game (full version, 20 Feb 2024 or later), NBA Official Rule Book
2025-26, NCAA Men's and Women's Basketball Rules (current edition).

Secondary sources consulted on 2026-12-14 (via web search; text excerpts recorded in the commit log):
- S1: NBA.com "International basketball 101: Olympic vs NBA rules"; Olympics.com "Olympic Basketball 101"
- S2: Wikipedia "Three-point field goal"; SI "How far is the college three-point line"
- S3: NCAA.org news 2015-06-08 "Women's basketball moves to a four-quarter format"
- S4: NCAA.org news 2019-06-05 "Shot clock rule altered in women's basketball"; NCAA 2023-25 women's table crew reference sheet
- S5: NCAA 2025-26 men's table crew reference sheet; NCAA rules oversight panel 2025-26 announcements (coverage by The Daily Hoosier, On3)
- S6: Legion Report / College Football Network explainers on NCAA men's bonus (7th foul one-and-one, 10th double bonus, halves)
- S7: FIBA 3x3 Rules of the Game (2018 text, basketball.nl mirror) and FIBA news "Get to know the rules of FIBA 3x3"
- S8: Eurohoops / Wikipedia "Bonus (basketball)" on NBA 5th-foul and last-two-minutes penalty
- S9: Western Australia government sports dimensions guide (28 m x 15 m court)
