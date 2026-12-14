"""Team-foul penalty logic (bonus free throws for common, non-shooting fouls)."""

from __future__ import annotations

from dataclasses import dataclass

from kleioly_rules.ruleset import FreeThrowAward, RuleSet, VerificationStatus

LAST_TWO_MINUTES_MS = 120_000


@dataclass(frozen=True, slots=True)
class PenaltyDecision:
    award: FreeThrowAward
    claim: VerificationStatus
    """Weakest verification status of the rules this decision relied on."""


def team_foul_bucket(rule_set: RuleSet, period: int) -> int:
    """Index of the team-foul counting window that ``period`` (1-based) belongs to.

    Fouls are counted per quarter, per half or per game, and overtime either continues the last
    regulation window or forms its own, depending on the rule-set.
    """
    if period < 1:
        raise ValueError("period is 1-based")
    regulation = rule_set.clock.periods.value
    window = rule_set.fouls.team_foul_period.value
    if period > regulation and rule_set.fouls.overtime_counts_as.value == "last_regulation_period":
        period = regulation
    if window == "game":
        return 0
    if window == "half":
        if regulation % 2:
            raise ValueError("half-based foul windows need an even number of periods")
        per_half = regulation // 2
        if period > regulation:
            return 2 + (period - regulation - 1)  # each overtime is its own window
        return (period - 1) // per_half
    return period - 1


def penalty_for_common_foul(
    rule_set: RuleSet,
    *,
    team_fouls_in_window: int,
    fouls_in_last_two_minutes: int | None = None,
    is_team_control_foul: bool = False,
) -> PenaltyDecision:
    """Free throws owed for a common (non-shooting) foul.

    ``team_fouls_in_window`` counts the offending team's fouls in the current counting window
    *including* this one. ``fouls_in_last_two_minutes`` (also including this one) is required for
    rule-sets with a last-two-minutes threshold when the foul happens in the final two minutes.
    """
    if team_fouls_in_window < 1:
        raise ValueError("team_fouls_in_window includes the current foul, so it is at least 1")
    fouls = rule_set.fouls
    claims: list[VerificationStatus] = [
        fouls.team_foul_period.status,
        fouls.overtime_counts_as.status,
    ]

    control = fouls.team_control_fouls_award_free_throws
    if is_team_control_foul and control is not None:
        claims.append(control.status)
        if not control.value:
            return PenaltyDecision(FreeThrowAward.NONE, _weakest(claims))

    award = FreeThrowAward.NONE
    for step in fouls.penalty:
        claims.append(step.status)
        if team_fouls_in_window >= step.from_foul:
            award = step.award

    l2m = fouls.last_two_minutes_threshold
    if l2m is not None and fouls_in_last_two_minutes is not None:
        claims.append(l2m.status)
        if award is FreeThrowAward.NONE and fouls_in_last_two_minutes >= l2m.value:
            award = fouls.penalty[0].award

    return PenaltyDecision(award, _weakest(claims))


def _weakest(statuses: list[VerificationStatus]) -> VerificationStatus:
    return min(statuses, key=lambda s: s.rank)
