"""What a check needs besides reaching its course: power-ups and characters.

A requirement is a list of options; any one option (a set of items, all needed) is enough. For example
    "Double Cherry Pass - Green Star 2": [{"Double Cherry"}]
    "X - Green Star 3": [{"Super Bell"}, {"Peach"}]        # cat climb, or Peach's float
A key that is a course name with no " - " applies to every check in that course.

Only add what you have seen in the game: a missing entry makes a seed harder than logic thinks (the check may need an
item you don't have yet); a wrong entry only makes logic stricter.
"""
from BaseClasses import CollectionState

REQUIREMENTS: dict[str, list[set[str]]] = {
    # filled in while mapping, course by course
}


def requirement(location: str) -> list[set[str]] | None:
    if location in REQUIREMENTS:
        return REQUIREMENTS[location]
    return REQUIREMENTS.get(location.split(" - ")[0])


def met(state: CollectionState, player: int, options: list[set[str]]) -> bool:
    return any(state.has_all(items, player) for items in options)
