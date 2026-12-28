"""Example: Lutris 0.6.0 (GTK 4), one screen for each capture technique."""

import os

import capture

capture.stub_typelib("WebKit")  # login pages need WebKitGTK 6.0; everything else does not
os.environ["LUTRIS_SKIP_INIT"] = "1"

from gi.repository import Gtk
from lutris import settings
from lutris.database import games, schema

for folder in (settings.CONFIG_DIR, settings.DATA_DIR, settings.CACHE_DIR, os.path.join(settings.CONFIG_DIR, "games")):
    os.makedirs(folder, exist_ok=True)
schema.syncdb()
for slug, name in (("supertuxkart", "SuperTuxKart"), ("xonotic", "Xonotic")):
    with open(os.path.join(settings.CONFIG_DIR, "games", f"{slug}-1.yml"), "w", encoding="utf-8") as config:
        config.write(f"game:\n  exe: /usr/bin/true\nslug: {slug}\nname: {name}\n")
    games.add_game(name=name, slug=slug, runner="linux", platform="Linux", installed=1, configpath=f"{slug}-1")

from lutris.gui.addgameswindow import AddGamesWindow
from lutris.gui.application import LutrisApplication
from lutris.gui.config.preferences_dialog import PreferencesDialog
from lutris.gui.dialogs import ErrorDialog

app = LutrisApplication()
cap = capture.Capture()


def first_of(widget, kind):
    child = widget.get_first_child()
    while child:
        found = child if isinstance(child, kind) else first_of(child, kind)
        if found:
            return found
        child = child.get_next_sibling()
    return None


def steps():
    yield 4000
    win = app.window
    cap.shot(win, "main/library")

    # A menu is a separate surface: open it and take the whole screen.
    win.mainoptions_menubutton.popup()
    yield 1000
    cap.screen("main/menu")
    win.mainoptions_menubutton.popdown()
    yield 300

    # A plain window.
    yield from cap.window("add/choose", lambda: AddGamesWindow(parent=win).present())

    # A dialog that blocks in its constructor.
    yield from cap.window("game/error", lambda: ErrorDialog("The runner could not be started.", parent=win))

    # Pages filled on demand: select the sidebar row as a user would. Switching the
    # Gtk.Stack directly shows empty pages.
    prefs = PreferencesDialog(parent=win)
    prefs.present()
    yield 1000
    sidebar = first_of(prefs, Gtk.ListBox)
    for index, page in enumerate(("interface", "runners", "sources")):
        sidebar.select_row(sidebar.get_row_at_index(index))
        yield 1000
        cap.shot(prefs, f"preferences/{page}")


cap.run(app, steps())
