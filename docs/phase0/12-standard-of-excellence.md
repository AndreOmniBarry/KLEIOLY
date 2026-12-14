# 12 · Standard of excellence: beating ESPN, Sport Science, the NBA and FIBA where it counts

Owner goal (2026-12-14): build something that surpasses ESPN, ESPN Sport Science, the NBA and FIBA.
This doc turns that goal into claims we can measure and defend, so that "better" is never a
marketing word.

## Where incumbents are strong, and we should not pretend otherwise

- **NBA, EuroLeague and FIBA top competitions** have multi-camera optical tracking (Second Spectrum,
  Hawk-Eye and similar), dedicated stat crews and official scorers. One phone will not match
  multi-camera player tracking at the elite level, and our stats are never "official".
- **ESPN and ESPN Sport Science** have broadcast production, studio analysis and lab-grade
  biomechanics segments. They are storytelling and production standards, not data products a team
  can operate.

## Where we can be measurably better

| Dimension | Incumbent standard | KLEIOLY standard (measured, not claimed) |
|---|---|---|
| **Honesty about accuracy** | Box scores are presented as exact; no error bars, no published per-stat accuracy | Every automated stat carries a certification state with per-event-type accuracy and 95% CIs on venue-held-out test sets (doc 08) |
| **Small-sample rigour** | Raw percentages (4/12 = 33.3%) | Shrunk estimates with credible intervals and cohort context (ADR-0016) |
| **Traceability** | A number in a table | Every number rebuilds from the immutable event log and links to its video clip and model version |
| **Reach** | Elite leagues with arenas and budgets | Any gym with a phone: grassroots, academies, Africa first |
| **Games without numbers** | Not covered | Scrimmages, colour-vs-colour, pinnies, shirts vs skins as first-class regimes (doc 04) |
| **Rule-awareness** | One rule-set per product | FIBA, NCAA men/women, NBA and 3x3 as sourced, versioned data; 3x3 scoring handled natively |
| **Fairness** | Not published | Team and identity accuracy audited across skin-tone groups; release blocked on a gap > 2 pp |
| **Athlete ownership** | Data belongs to the league or broadcaster | Player Passport controlled by the athlete (guardian for minors) |
| **Methodology** | Proprietary | Formulas, thresholds and gate reports documented and versioned in the repo |

## How we hold ourselves to it

1. A public methodology page per certified combination, generated from gate reports.
2. Annual external audit: an independent statistician re-labels a sample of games blind.
3. Head-to-head benchmark: where we have consented access to official stat sheets for a game, we
   publish our agreement with the official record per event type, including where we are worse.
4. Nothing ships that fails the Training and Release Gate (doc 07), whatever its competitive value.
