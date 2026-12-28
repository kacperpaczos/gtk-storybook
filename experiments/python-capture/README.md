# Screenshots and a flow map of a Python GTK 4 app

Notes and working scripts from December 2026, kept as input for the Python adapter. This is an experiment beside the skill: `SKILL.md` and `sbk` do not use it.

## Where it comes from

The task was to see every screen of [Lutris](https://github.com/lutris/lutris) `master` (0.6.0, GTK 4, Python, commit `2a31ffb51`) in one place, with the transitions between them, to plan a redesign. The skill reads Rust only, so this took another route: start the real app, open each window from inside the process and save what it draws.

The full run gave 56 screens and 74 transitions. Another 10 screens were found in the code but not captured; the map shows them as dashed boxes with the reason. No file of Lutris was changed.

The scripts here are a cleaned-up version of the ones used for that run. `lutris_scenario.py` is a short example with 7 screens, one for each technique.

## Files

| File | What it does |
|---|---|
| `run.sh` | starts a scenario in a sandbox: empty home, own X server, no network |
| `capture.py` | saves windows, menus and blocking dialogs from inside the app |
| `lutris_scenario.py` | example: sample data and the list of screens to open |
| `lutris_flows.toml` | example: screens, transitions, and screens without a shot |
| `flowmap.py` | checks the flows against the shots and draws one SVG |
| `test_flowmap.py` | tests of the check |

```sh
git clone https://github.com/lutris/lutris /tmp/lutris
git -C /tmp/lutris checkout 2a31ffb51
./run.sh /tmp/lutris lutris_scenario.py /tmp/shots
python3 flowmap.py lutris_flows.toml /tmp/shots /tmp/map.svg
```

It needs bubblewrap, `xvfb-run`, `dbus-run-session`, ImageMagick with X11 support, Graphviz, PyGObject, GTK 4 and the app's own Python dependencies. Tried only on Fedora 45.

The SVG opens in a browser. FigCraft imports it as editable layers, screenshots included.

## Why it works

- **The driver lives in the app's process.** It imports the app, starts it normally, and uses a GLib timer to call the same constructors the buttons call. There is no clicking by coordinates, so nothing breaks when the layout moves.
- **GTK can draw a window into a file.** `Gtk.WidgetPaintable` gives a snapshot of a window and its own renderer turns that into a texture. Overlapping windows do not matter.
- **Timers still run while a dialog blocks.** Many dialogs start a nested main loop in their constructor and return only when closed. The shot is therefore queued *before* the dialog is opened.
- **The sandbox makes runs safe and repeatable.** The app sees an empty home with sample data and has no network. It cannot touch the user's library, and `/home/player` appears on the shots instead of a real name.
- **The transitions come from the code**, by finding who opens each window. The check then compares the list with the shots.

## Traps

| Symptom | Cause | Fix |
|---|---|---|
| Settings pages are empty and the wrong row is highlighted | pages are filled when the sidebar row is selected | select the row, do not switch the `Gtk.Stack` |
| A menu is missing from the shot | a popover is a separate surface | take the whole X screen (`Capture.screen`) |
| The session hangs on a dialog | nested main loop in the constructor | `Capture.window`, which queues the shot first |
| The app does not start without WebKit | an optional typelib is imported at start-up | `stub_typelib`; the web pages then count as missing |
| Two screens look the same | the scenario asked for a view that was not there and the app stayed put | `flowmap.py` reports byte-identical shots |
| Private data on a shot | "System information" pages read the real machine | leave such pages empty; the sandbox does not hide the hardware |

## What it does not prove

- Someone has to list the screens and transitions. `flowmap.py` finds a screen that is listed but has no shot, or cannot be reached. It cannot find a window nobody listed.
- Waits are fixed times. A slow machine may need longer ones.
- A shot shows one state of a screen. Long names, thousands of items and errors need their own steps.
- Only GTK 4 and Python were tried. GTK 3 has no `Gtk.WidgetPaintable`.

## How it could join the skill

The skill renders each view from view-model fixtures; this renders the running app. For Python the two could meet like this:

1. Use the capture to make the census (`views.toml`), because it shows which windows exist before any refactoring.
2. Move the transitions to the skill's own `flows.toml`. The `roots` and `[[edge]]` tables already look alike; `action` is missing here, and `[screens]` / `[missing]` exist only here.
3. Compare a view rendered from a fixture with the shot of the real app.

None of this is started.
