"""Helpers that run inside the app's own process and save what its windows look like."""

import os
import subprocess
import sys
import traceback
from pathlib import Path
from unittest.mock import MagicMock

import gi
import gi.repository

OUT = Path(os.environ["CAPTURE_OUT"])


def stub_typelib(name):
    """Pretend an optional typelib is installed. Call before importing the app."""
    real = gi.require_version
    gi.require_version = lambda n, v: None if n == name else real(n, v)
    stub = MagicMock()
    sys.modules[f"gi.repository.{name}"] = stub
    setattr(gi.repository, name, stub)


gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Graphene, Gtk  # noqa: E402


class Capture:
    def __init__(self):
        self.failed = 0

    def _guard(self, name, action):
        """One broken screen must not end the session."""
        try:
            return action()
        except Exception:
            self.failed += 1
            print(f"FAIL {name}\n{traceback.format_exc()}", flush=True)
            return None

    def _path(self, name):
        path = OUT / f"{name}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        return str(path)

    def shot(self, widget, name):
        """Save one window or widget, drawn by its own renderer. Popovers are not included."""

        def save():
            width, height = widget.get_width(), widget.get_height()
            snapshot = Gtk.Snapshot()
            Gtk.WidgetPaintable.new(widget).snapshot(snapshot, width, height)
            renderer = widget.get_native().get_renderer()
            texture = renderer.render_texture(snapshot.to_node(), Graphene.Rect().init(0, 0, width, height))
            if not texture.save_to_png(self._path(name)):
                raise OSError(f"cannot write {name}")
            print(f"OK {name} {width}x{height}", flush=True)

        self._guard(name, save)

    def screen(self, name):
        """Save the whole X screen: the only way to get an open menu or popover."""

        def save():
            subprocess.run(["import", "-window", "root", self._path(name)], check=True)
            print(f"OK {name} screen", flush=True)

        self._guard(name, save)

    def window(self, name, open_it, wait=1100):
        """Open a window, save it, close it. Use as `yield from`.

        The shot is queued before open_it() runs, because many dialogs start a nested
        main loop in their constructor and do not return until they are closed.
        """
        before = set(Gtk.Window.list_toplevels())

        def late():
            new = [w for w in Gtk.Window.list_toplevels() if w not in before]
            if not new:
                self.failed += 1
                print(f"FAIL {name}: no window appeared", flush=True)
                return False
            self.shot(new[0], name)
            if hasattr(new[0], "response"):
                new[0].response(Gtk.ResponseType.CANCEL)
            new[0].destroy()
            return False

        GLib.timeout_add(wait, late)
        self._guard(name, open_it)
        yield wait + 400

    def run(self, app, steps, start=1500):
        """Run the app and a generator of steps; each step yields how many ms to wait."""

        def tick():
            try:
                delay = next(steps)
            except StopIteration:
                self._exit()
            except Exception:
                self.failed += 1
                traceback.print_exc()
                self._exit()
            GLib.timeout_add(delay, tick)
            return False

        GLib.timeout_add(start, tick)
        app.run([])

    def _exit(self):
        print(f"DONE, failed: {self.failed}", flush=True)
        sys.stderr.flush()
        os._exit(1 if self.failed else 0)  # the app may hold threads or nested loops open
