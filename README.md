# BlueprintPortKit Readiness Scan

A free scan that tells you how ready your Unreal Engine project is for a Blueprint-to-C++ port.

It reads the Blueprints saved in your Content folders and reports:

- in which Blueprints it finds no hand work, so the BlueprintPortKit tools can do their Blueprint side,
- what the tools handle and check in their dry run: interfaces, event dispatchers, widget bindings, replication, State Tree bindings, casts and soft references (each row says what stays by hand),
- what stays hand work: timelines, custom macros, Anim Blueprint property access, and Level Blueprints that must be reparented in the editor (Widget and Animation Blueprints too with BlueprintPortKit 1.0 for UE 5.8),
- the order to port in: a Blueprint comes after the Blueprints it needs, and cycles are named.

The scan is read-only: no editor needed, it changes nothing and does not use the network.

## Run

You need Windows, Python 3 and the free [.NET 9 runtime](https://dotnet.microsoft.com/download/dotnet/9.0) (or a newer one). Assets saved by Unreal Engine 5.6 to 5.9.

```
python port_readiness.py "<YourProject>/Content/Characters" "<YourProject>/Content/UI" --engine 5.9
```

Name the Content folders you want scanned (the whole `Content` folder works too). `--engine` is the version that saved the assets (default: the project's `EngineAssociation`). `python port_readiness.py --help` lists every option.

## What you get

- `Saved/PortReadiness/PortReadiness.md`: read this. A summary, the Blueprints without hand work, the hand work found, the port order and one row per Blueprint.
- `Saved/PortReadiness/PortReadiness.json`: the same for a script or a coding agent.

`--out FOLDER` puts them somewhere else.

## The engine's own tools against the kit

`engine_vs_kit.py` shows, in your own Unreal Editor 5.9, what happens to stored values when a Blueprint variable is renamed or a Blueprint gets a new parent class with Epic's Blueprint toolset, and with BlueprintPortKit when the plugin is in the project. Enable Epic's "Toolset Registry" and "Blueprint Toolsets" plugins, then type in the Output Log (Cmd):

```
py "<this folder>/engine_vs_kit.py"
```

It makes throwaway Blueprints under `/Game/BlueprintPortKitDemo`, in memory only. It saves nothing: when the editor asks to save them, say no. Without the plugin it shows the rename with Epic's toolset only (the new-parent half needs a C++ class that comes with the plugin).

## Sample reports

The scan run (read-only) on Epic Games' Unreal Engine 5.8 Blueprint templates, each base template with one of its variants. These reports were made with version 1.0.1, which called "No hand work found" "Can be ported with the kit alone" and counted the reparent of Widget and Animation Blueprints as hand work:

| Template | Blueprints | Can be ported with the kit alone | Report |
|---|---|---|---|
| Third Person + Combat | 37 | 32 | [samples/ThirdPerson-Combat](samples/ThirdPerson-Combat/PortReadiness.md) |
| First Person + Shooter | 42 | 26 | [samples/FirstPerson-Shooter](samples/FirstPerson-Shooter/PortReadiness.md) |
| Top Down + Strategy | 13 | 11 | [samples/TopDown-Strategy](samples/TopDown-Strategy/PortReadiness.md) |

"Can be ported with the kit alone" means no hand-work construct; most of those Blueprints still contain constructs the tools handle and check (interfaces, State Tree bindings, casts...). Each folder also has the `PortReadiness.json` an agent would read.

## What it cannot see

Only what is saved on disk. Level Blueprints, local variables, "Call Function By Name" strings, Select and Make Array nodes, split struct pins and values typed into pins are not seen, and the Anim Blueprint and State Tree checks go by file markers, not by member. Treat the list as a first look, not a guarantee.

## What is in this repository

| File | What it is |
|---|---|
| `port_readiness.py` | the scan |
| `engine_vs_kit.py` | Epic's toolset against the plugin, measured in your editor |
| `BlueprintDump/` | reads a saved Blueprint (a small .NET program: UAssetAPI, Newtonsoft.Json, ZstdSharp) |
| `BlueprintDump/source/` | its C# source and how to build the same DLL yourself (`BUILD.txt`) |
| `samples/` | the sample reports above |
| `LICENSE.txt` | the license of this free scan |
| `THIRD-PARTY-NOTICES.txt` | licenses of the libraries in `BlueprintDump/` |

## BlueprintPortKit

BlueprintPortKit is a separate, paid Unreal Engine editor plugin (1.1 for UE 5.9, 1.0 for UE 5.8). Version 1.1 checks what any Blueprint edit broke: snapshot, check, restore. Both versions do the Blueprint side of a Blueprint-to-C++ port: the plugin re-points every caller of a moved function, deletes what C++ replaced (and refuses while anything still uses it), reparents after a clash check, swaps Blueprint structs, enums and interfaces for their C++ versions, and rebinds State Tree properties. Every tool has a dry run that lists the plan first.
