from dataclasses import dataclass

from Options import Choice, DeathLink, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What finishes your game.
    bowser: clear The Great Tower of Bowser Land.
    champions_road: clear Champion's Road (World Crown)."""
    display_name = "Goal"
    option_bowser = 0
    option_champions_road = 1
    default = 0


class GreenStarsInPool(Range):
    """How many Green Stars are shuffled into the item pool. Star gates in the game count these, not the stars you
    collect. The highest gate needs 240."""
    display_name = "Green Stars in Pool"
    range_start = 240
    range_end = 380
    default = 280


class GoalPoleChecks(DefaultOnToggle):
    """Reaching the top of a course's goal pole is a check."""
    display_name = "Goal Pole Top Checks"


class CheckpointChecks(Toggle):
    """Touching a checkpoint flag is a check (58 flags). The game can't send these yet: leave off for now."""
    display_name = "Checkpoint Flag Checks"


class StampChecks(DefaultOnToggle):
    """Collecting a stamp is a check."""
    display_name = "Stamp Checks"


class TrapPercentage(Range):
    """Percent of filler items replaced by traps (Timer Trap, 1-Down Trap)."""
    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 15


class TrapLink(Toggle):
    """Your traps are sent to everyone with TrapLink on, and theirs come to you (as the nearest trap this game has)."""
    display_name = "Trap Link"


@dataclass
class SM3DWOptions(PerGameCommonOptions):
    goal: Goal
    green_stars_in_pool: GreenStarsInPool
    goal_pole_checks: GoalPoleChecks
    checkpoint_checks: CheckpointChecks
    stamp_checks: StampChecks
    trap_percentage: TrapPercentage
    death_link: DeathLink
    trap_link: TrapLink
