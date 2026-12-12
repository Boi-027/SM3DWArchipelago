"""Super Mario 3D World (the Super3D PC recomp). The game connects by itself: Quick Settings (F1) > Archipelago."""
from BaseClasses import Item, ItemClassification as IC, Location, Region, Tutorial
from worlds.AutoWorld import WebWorld, World

from .data import CHECKPOINTS, COURSES, WORLDS
from .options import SM3DWOptions
from .rules import REQUIREMENTS, met, requirement

GAME = "Super Mario 3D World"
BASE = 3_800_000

# Location ids: BASE + course id * 64 + kind. The game client decodes them the same way.
CLEAR, POLE, STAMP, CHECKPOINT, STAR = 0, 1, 2, 3, 8  # CHECKPOINT + n, STAR + n (0-based; Marathon has 30 stars)
STRIDE = 64


def location_table() -> dict[str, int]:
    table = {}
    for w, cid, name, stars, stamps, lock, pole, clear in COURSES:
        if clear:
            table[f"{name} - Clear"] = BASE + cid * STRIDE + CLEAR
        if pole:
            table[f"{name} - Goal Pole Top"] = BASE + cid * STRIDE + POLE
        if stamps:
            table[f"{name} - Stamp"] = BASE + cid * STRIDE + STAMP
        flags = CHECKPOINTS.get(cid, 0)
        for n in range(flags):
            table[f"{name} - Checkpoint Flag" + (f" {n + 1}" if flags > 1 else "")] = BASE + cid * STRIDE + CHECKPOINT + n
        for n in range(stars):
            table[f"{name} - Green Star {n + 1}"] = BASE + cid * STRIDE + STAR + n
    return table


CHARACTERS = ["Luigi", "Peach", "Toad", "Rosalina"]
POWER_UPS = ["Super Bell", "Fire Flower", "Boomerang Flower", "Super Leaf", "Mega Mushroom", "Lucky Bell",
             "Super Star", "Propeller Box", "Cannon Box", "Double Cherry"]
FILLER = ["1-Up Mushroom", "10 Coins", "50 Coins"]
TRAPS = ["Timer Trap", "1-Down Trap"]

ITEMS: dict[str, tuple[int, IC]] = {}
PROGRESSIVE_WORLD = "Progressive World Unlock"  # World 1 is open; each copy opens the next world in order
ITEMS[PROGRESSIVE_WORLD] = (BASE + 0, IC.progression)
ITEMS["Green Star"] = (BASE + 100, IC.progression_skip_balancing)
NEEDED = {item for options in REQUIREMENTS.values() for items in options for item in items}  # logic uses these
for i, name in enumerate(CHARACTERS):
    ITEMS[name] = (BASE + 200 + i, IC.progression if name in NEEDED else IC.useful)
for i, name in enumerate(POWER_UPS):
    ITEMS[name] = (BASE + 300 + i, IC.progression if name in NEEDED else IC.useful)
for i, name in enumerate(FILLER):
    ITEMS[name] = (BASE + 400 + i, IC.filler)
for i, name in enumerate(TRAPS):
    ITEMS[name] = (BASE + 500 + i, IC.trap)

GOAL_COURSE = {0: "The Great Tower of Bowser Land", 1: "Champion's Road"}


class SM3DWItem(Item):
    game = GAME


class SM3DWLocation(Location):
    game = GAME


class SM3DWWeb(WebWorld):
    tutorials = [Tutorial("Setup", "Connecting the Super3D recomp to Archipelago.", "English", "setup_en.md",
                          "setup/en", ["Super3D AP"])]


class SM3DWWorld(World):
    """Cat suits, Double Cherries and 380 Green Stars. Every star, stamp, goal pole and clear is a check; worlds,
    characters, power-ups and the Green Stars that open star gates come from the multiworld."""
    game = GAME
    web = SM3DWWeb()
    options_dataclass = SM3DWOptions
    options: SM3DWOptions
    item_name_to_id = {name: data[0] for name, data in ITEMS.items()}
    location_name_to_id = location_table()
    item_name_groups = {"Worlds": {PROGRESSIVE_WORLD}, "Characters": set(CHARACTERS),
                        "Power-ups": set(POWER_UPS), "Traps": set(TRAPS)}

    def create_item(self, name: str) -> SM3DWItem:
        return SM3DWItem(name, ITEMS[name][1], ITEMS[name][0], self.player)

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        self.multiworld.regions.append(menu)
        regions = []
        for w, world_name in enumerate(WORLDS):
            region = Region(world_name, self.player, self.multiworld)
            self.multiworld.regions.append(region)
            regions.append(region)
            menu.connect(region, world_name,
                         None if w == 0 else lambda state, n=w: state.has(PROGRESSIVE_WORLD, self.player, n))
        wanted = location_table()
        if not self.options.goal_pole_checks:
            wanted = {k: v for k, v in wanted.items() if not k.endswith(" - Goal Pole Top")}
        if not self.options.checkpoint_checks:
            wanted = {k: v for k, v in wanted.items() if " - Checkpoint Flag" not in k}
        if not self.options.stamp_checks:
            wanted = {k: v for k, v in wanted.items() if not k.endswith(" - Stamp")}
        goal_name = GOAL_COURSE[self.options.goal.value] + " - Clear"
        for w, cid, name, stars, stamps, lock, pole, clear in COURSES:
            # a course behind a star gate needs that many Green Star items
            rule = (lambda state, n=lock: state.has("Green Star", self.player, n)) if lock else None
            for loc_name, loc_id in wanted.items():
                if (loc_id - BASE) // STRIDE != cid or loc_name == goal_name:
                    continue
                loc = SM3DWLocation(self.player, loc_name, loc_id, regions[w])
                need = requirement(loc_name)
                if need:
                    loc.access_rule = lambda state, r=rule, n=need: (not r or r(state)) and met(state, self.player, n)
                elif rule:
                    loc.access_rule = rule
                regions[w].locations.append(loc)
        # the goal is an event: clearing it sends the goal, it holds no item
        goal_world = 7 if self.options.goal.value == 0 else 11
        goal = SM3DWLocation(self.player, goal_name, None, regions[goal_world])
        goal.place_locked_item(SM3DWItem("Victory", IC.progression, None, self.player))
        lock = next(c[5] for c in COURSES if c[2] == GOAL_COURSE[self.options.goal.value])
        if lock:
            goal.access_rule = lambda state, n=lock: state.has("Green Star", self.player, n)
        regions[goal_world].locations.append(goal)
        self.multiworld.completion_condition[self.player] = lambda state: state.has("Victory", self.player)

    def create_items(self) -> None:
        pool = [self.create_item(PROGRESSIVE_WORLD) for _ in WORLDS[1:]]
        pool += [self.create_item(c) for c in CHARACTERS]
        pool += [self.create_item(p) for p in POWER_UPS]
        slots = len(self.multiworld.get_unfilled_locations(self.player)) - len(pool)
        stars = min(self.options.green_stars_in_pool.value, slots)
        pool += [self.create_item("Green Star") for _ in range(stars)]
        for _ in range(slots - stars):
            if self.random.randint(1, 100) <= self.options.trap_percentage.value:
                pool.append(self.create_item(self.random.choice(TRAPS)))
            else:
                pool.append(self.create_item(self.random.choice(FILLER)))
        self.multiworld.itempool += pool

    def get_filler_item_name(self) -> str:
        return self.random.choice(FILLER)

    def fill_slot_data(self) -> dict:
        return {
            "goal": self.options.goal.value,
            "death_link": self.options.death_link.value,
            "trap_link": self.options.trap_link.value,
            "location_base": BASE,
            "location_stride": STRIDE,
        }
