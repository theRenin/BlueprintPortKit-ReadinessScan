"""
engine_vs_kit.py: what happens to stored values when a Blueprint variable is renamed, or a Blueprint gets a new parent class.
Once with Epic's Blueprint toolset (called through the Toolset Registry, as an agent does over Unreal MCP) and once with
BlueprintPortKit. Every value in the table is read back from your editor; none is written into this script.

Run it inside the Unreal Editor 5.9, from the Output Log (Cmd):    py "<folder>/engine_vs_kit.py"
or from a terminal while the editor is open:                       python uecmd.py --file engine_vs_kit.py

Needs the engine plugins "Toolset Registry" and "Blueprint Toolsets". Without BlueprintPortKit in the project it shows the
rename with Epic's toolset only: the new-parent half needs a C++ class that comes with the plugin.

It makes throwaway Blueprints under /Game/BlueprintPortKitDemo, in memory only. It saves nothing: when the editor asks to
save them, say no.
"""
import json
import time

import unreal

DEMO_FOLDER = "/Game/BlueprintPortKitDemo"
EPIC_TOOLSET = "BlueprintToolsets.BlueprintToolset"
NEW_PARENT_CLASS = "/Script/BlueprintPortKitTests.ReparentNewParent"    # a C++ class of the plugin's tests module
MISSING = "missing"             # a value that can't be read: there is no property of that name
NOT_RUN = "did not run"         # Epic's tool answered with an error, so there is nothing to compare

LIBRARY = unreal.BlueprintEditorLibrary


# ---------------------------------------------------------------- small helpers

def make_blueprint(path, parent_class):
    """A new Blueprint at `path` (in memory, never saved)."""
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", parent_class)
    folder, name = path.rsplit("/", 1)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.Blueprint, factory)


def defaults(blueprint):
    """The class default object: where a Blueprint keeps the values of its variables."""
    return unreal.get_default_object(LIBRARY.generated_class(blueprint))


def read(blueprint, name):
    """The stored value of a variable as text ("900", "0.5, 1.5, 2.5"), or MISSING."""
    try:
        value = defaults(blueprint).get_editor_property(name)
    except Exception:       # Unreal raises when the class has no property of that name
        return MISSING
    if isinstance(value, unreal.Array):
        return ", ".join(as_text(item) for item in value)
    return as_text(value)


def as_text(value):
    """A number without a needless ".0"."""
    return f"{value:g}" if isinstance(value, float) else str(value)


def set_default(blueprint, name, value):
    """Sets a class default and compiles, so that the value is what the Blueprint really holds."""
    defaults(blueprint).set_editor_property(name, value)
    LIBRARY.compile_blueprint(blueprint)


def call_epic(tool, **arguments):
    """Calls a tool of Epic's Blueprint toolset through the registry. Returns its error text, "" when it reports none."""
    result = unreal.ToolsetRegistry.execute_tool(EPIC_TOOLSET, tool, json.dumps(arguments))
    if not result.is_complete:
        return "the tool did not finish at once"
    return str(result.error)


def reference(asset):
    """How a toolset takes an object: by its path."""
    return {"refPath": asset.get_path_name()}


# ---------------------------------------------------------------- the two cases

def make_rename_case(folder):
    """A Blueprint with "Max HP" = 100 and a child Blueprint that overrides it with 900. Returns (parent, child)."""
    parent = make_blueprint(f"{folder}/BP_Enemy", unreal.Actor)
    LIBRARY.add_member_variable(parent, "Max HP", LIBRARY.get_basic_type_by_name("int"))
    LIBRARY.set_blueprint_variable_instance_editable(parent, "Max HP", True)
    LIBRARY.compile_blueprint(parent)
    set_default(parent, "Max HP", 100)
    child = make_blueprint(f"{folder}/BP_Boss", LIBRARY.generated_class(parent))
    LIBRARY.compile_blueprint(child)
    set_default(child, "Max HP", 900)
    return parent, child


def run_rename(folder, rename):
    """Makes the case, renames "Max HP" to MaxHP with `rename` and reads both Blueprints before and after.
    rename(blueprint) returns (what the tool answered as lines, False when it did not run).
    Returns ([(row name, before, after)], the answer lines)."""
    parent, child = make_rename_case(folder)
    before = [read(parent, "Max HP"), read(child, "Max HP")]
    answer, ran = rename(parent)
    LIBRARY.compile_blueprint(parent)
    LIBRARY.compile_blueprint(child)
    after = []
    for blueprint in (parent, child):
        value = read(blueprint, "MaxHP")
        if value == MISSING:            # not renamed: the value is still under the old name
            value = read(blueprint, "Max HP") + " (still Max HP)"
        after.append(value if ran else NOT_RUN)
    rows = [("parent Blueprint, Max HP", before[0], after[0]), ("child Blueprint, Max HP", before[1], after[1])]
    return rows, answer


def run_reparent(folder, new_parent, reparent):
    """A Blueprint with a float array and an int, both also in the new C++ parent (the array there holds ints), moved under
    that parent with `reparent`. Returns ([(row name, before, after)], the answer lines)."""
    blueprint = make_blueprint(f"{folder}/BP_Loot", unreal.Actor)
    number_array = LIBRARY.get_array_type(LIBRARY.get_basic_type_by_name("float"))
    LIBRARY.add_member_variable(blueprint, "NumberList", number_array)
    LIBRARY.add_member_variable(blueprint, "SameTypeCount", LIBRARY.get_basic_type_by_name("int"))
    LIBRARY.compile_blueprint(blueprint)
    set_default(blueprint, "NumberList", [0.5, 1.5, 2.5])
    set_default(blueprint, "SameTypeCount", 7)

    def state():
        """The three things the table shows for this Blueprint."""
        under_new = unreal.MathLibrary.class_is_child_of(LIBRARY.generated_class(blueprint), new_parent)
        return [read(blueprint, "NumberList"), read(blueprint, "SameTypeCount"), "yes" if under_new else "no"]

    before = state()
    answer, ran = reparent(blueprint, new_parent)
    LIBRARY.compile_blueprint(blueprint)
    after = state() if ran else [NOT_RUN] * 3
    names = ("NumberList (float array)", "SameTypeCount (int)", "has the new C++ parent")
    return list(zip(names, before, after)), answer


# ---------------------------------------------------------------- who does the work

def epic_answer(error):
    """(answer lines, whether it ran) of an Epic tool call."""
    if error:
        return [f"error: {error}"], False
    return ["reported no error and no warning"], True


def epic_rename(blueprint):
    return epic_answer(call_epic("RenameVariable", blueprint=reference(blueprint), variableName="Max HP", newName="MaxHP"))


def epic_reparent(blueprint, new_parent):
    return epic_answer(call_epic("SetParent", blueprint=reference(blueprint), parentClass=reference(new_parent)))


def kit_rename(blueprint):
    # The kit's lines are its answer; a refusal is a WARNING: line and nothing changed, so the values still count.
    return list(unreal.BlueprintPortKitTools.rename_member_variable(blueprint, "Max HP", "MaxHP", False)), True


def kit_reparent(blueprint, new_parent):
    return list(unreal.BlueprintPortKitTools.reparent_blueprint(blueprint, new_parent, False)), True


# ---------------------------------------------------------------- the report

def table_lines(rows):
    """Rows of the same number of cells as aligned text columns."""
    widths = [max(len(row[column]) for row in rows) for column in range(len(rows[0]))]
    return ["  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip() for row in rows]


def join_results(title, epic, kit):
    """The table rows of one case: its title, then name, before, after Epic and (when there is a kit) after the kit."""
    rows = []
    for index, (name, before, after_epic) in enumerate(epic[0]):
        row = [title if index == 0 else "", name, before, after_epic]
        if kit:
            row.append(kit[0][index][2])
        rows.append(row)
    return rows


def find_new_parent():
    """The C++ class for the new-parent half, or None when the plugin's tests module is not there."""
    if not hasattr(unreal, "BlueprintPortKitTools"):
        return None
    try:
        return unreal.load_class(None, NEW_PARENT_CLASS)
    except Exception:
        return None


def find_problem():
    """Why the demo can't run at all, or "" when it can."""
    registry = getattr(unreal, "ToolsetRegistry", None)
    if registry is None or not registry.is_available():
        return "Epic's toolsets are not on: enable the plugins \"Toolset Registry\" and \"Blueprint Toolsets\" and restart the editor."
    if unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor():
        return "The game is playing: stop it first."
    return ""


def main():
    problem = find_problem()
    if problem:
        print("engine_vs_kit: " + problem)
        return
    has_kit = hasattr(unreal, "BlueprintPortKitTools")
    # A folder of its own for every run, so that a second run does not meet the first one's Blueprints.
    folder = f"{DEMO_FOLDER}/Run_{time.strftime('%H%M%S')}"

    header = ["case", "value", "before", "after Epic"] + (["after the kit"] if has_kit else [])
    rows, answers, notes = [header], [], []

    epic = run_rename(f"{folder}/RenameEpic", epic_rename)
    kit = run_rename(f"{folder}/RenameKit", kit_rename) if has_kit else None
    rows += join_results("rename Max HP -> MaxHP", epic, kit)
    answers.append(("rename", epic, kit))

    new_parent = find_new_parent()
    if new_parent:
        epic = run_reparent(f"{folder}/ParentEpic", new_parent, epic_reparent)
        kit = run_reparent(f"{folder}/ParentKit", new_parent, kit_reparent)
        rows += join_results("new parent class", epic, kit)
        answers.append(("new parent class", epic, kit))
    else:
        notes.append("The new-parent half is skipped: its C++ class ReparentNewParent (module BlueprintPortKitTests of the "
                     "BlueprintPortKit plugin) is not there.")
    if not has_kit:
        notes.append("BlueprintPortKit is not in this project: only Epic's half ran.")

    print(f"engine_vs_kit on Unreal Engine {unreal.SystemLibrary.get_engine_version()}")
    for line in table_lines(rows):
        print(line)
    print("What the tools answered:")
    for case, epic, kit in answers:
        for line in epic[1]:
            print(f"  {case}, Epic: {line}")
        for line in (kit[1] if kit else []):
            print(f"  {case}, kit: {line}")
    for note in notes:
        print(note)
    print(f"The throwaway Blueprints are under {folder}, in memory only. Nothing was saved: do not save them.")


if __name__ == "__main__":      # the editor runs a script as __main__; the tests import it
    main()
