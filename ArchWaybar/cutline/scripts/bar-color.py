#!/usr/bin/env python3
"""Bar-background picker: hue strip + saturation/value plane + hex entry.

The bar recolours while you drag, so the choice is made against the real bar.
Cancel puts the previous colour back. Every write goes through
theme-toggle.sh --set, so style.css is still only edited in one place.
"""
import gi
import json
import re
import subprocess

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

here = __file__.rsplit("/", 1)[0]
css = here + "/../style.css"
css_re = re.compile(r"@define-color bg\s+(#[0-9a-fA-F]{6}|alpha\([^)]*\))")


def apply(*args):
    subprocess.Popen(["bash", here + "/theme-toggle.sh", "--set", *args])


def accent():
    """The wallpaper accent (theme.json primary), read by every other app."""
    try:
        with open(here + "/../../quickshell/workspace-manager/theme.json") as handle:
            return json.load(handle)["primary"]
    except (OSError, ValueError, KeyError):
        return "#ffffff"


def as_hex(rgba):
    return "#%02x%02x%02x" % tuple(round(c * 255) for c in (rgba.red, rgba.green, rgba.blue))


def parse(text):
    text = text.strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", text):
        return None
    rgba = Gdk.RGBA()
    rgba.parse("#" + text)
    return rgba


css_text = open(css).read()
match = css_re.search(css_text)
start = match.group(1) if match else "#000000"
fg_match = re.search(r"@define-color fg\s+(#[0-9a-fA-F]{6})", css_text)
start_fg = fg_match.group(1) if fg_match else "#ffffff"
# Profiles like Ghost never paint @bg, so their colour is @fg.
body = re.sub(r"@define-color[^;]*;", "", re.sub(r"/\*.*?\*/", "", css_text, flags=re.S))
text_only = re.search(r"@bg\b", body) is None
transparent = text_only or not start.startswith("#")   # the bar is already see-through
start_transparent = transparent           # Cancel must restore this, not the live flag

dialog = Gtk.Dialog(title="Waybar background")
dialog.set_type_hint(Gdk.WindowTypeHint.DIALOG)   # Hyprland floats DIALOG hints
dialog.set_resizable(False)
# Deliberately no modal grab. Waybar's click gives the script no activation
# token, so compositor focus is best-effort; a grab would fix that but a modal
# child (saved colours) then can never take a click or key, which is how this
# window used to freeze. Clicks always work without one.
dialog.set_position(Gtk.WindowPosition.CENTER)

# Left of Cancel. Only useful on a see-through bar: @fg paints the text, the
# workspace edge and the 1px bottom line, and on an opaque bar the ink has to
# stay readable black/white, so it stays locked there.
text_button = Gtk.Button(label="Accent text")
text_button.set_tooltip_text("paint the text and the 1px line with the wallpaper accent")
text_button.set_sensitive(transparent)


def accent_text(*_):
    apply("transparent", accent())


text_button.connect("clicked", accent_text)
dialog.add_action_widget(text_button, Gtk.ResponseType.NONE)
dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
dialog.add_button("Apply", Gtk.ResponseType.OK)
dialog.set_default_response(Gtk.ResponseType.OK)

def find(widget, cls):
    if isinstance(widget, cls):
        return widget
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            found = find(child, cls)
            if found:
                return found
    return None


def hide(widget, name):
    if widget.get_name() == name:
        widget.set_no_show_all(True)
        widget.hide()
    elif isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            hide(child, name)


chooser = Gtk.ColorChooserWidget()
chooser.set_property("show-editor", True)
chooser.set_property("use-alpha", False)

# The widget's own hex field never commits (typing and Enter leave the colour
# alone), its eyedropper is X11-only and its swatch slab just repeats the bar, so
# those are hidden; the entry below is the single hex input.
for widget in (find(chooser, Gtk.Entry), find(chooser, Gtk.Button)):
    if widget is not None:
        widget.set_no_show_all(True)
        widget.hide()
hide(chooser, "editor-color-sample")

entry = Gtk.Entry()   # applies as soon as six digits are typed

row = Gtk.Box(spacing=8)
row.pack_start(Gtk.Label(label="hex"), False, False, 0)
row.pack_start(entry, True, True, 0)

colours_file = here + "/../colors.txt"


def load_saved():
    try:
        with open(colours_file) as handle:
            return [line.strip() for line in handle if parse(line.strip())]
    except FileNotFoundError:
        return []


def store_saved(colours):
    with open(colours_file, "w") as handle:
        handle.writelines(colour + "\n" for colour in colours)


def chip(hex_colour):
    swatch = Gtk.Button()
    swatch.set_size_request(24, 24)
    swatch.set_relief(Gtk.ReliefStyle.NONE)
    provider = Gtk.CssProvider()   # override_background_color is deprecated
    provider.load_from_data(
        ("button { padding: 0; min-width: 24px; min-height: 24px; border-radius: 3px;"
         " background-image: none; background-color: %s; }" % hex_colour).encode()
    )
    swatch.get_style_context().add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    return swatch


# Saved colours get their own window so the picker never grows, and saving is
# always this explicit button -- nothing is written while you drag or type.
def open_saved(*_):
    popup = Gtk.Dialog(title="Saved colours", transient_for=dialog)
    popup.set_type_hint(Gdk.WindowTypeHint.DIALOG)   # else Hyprland tiles it
    popup.set_resizable(False)
    popup.add_button("Save current colour", Gtk.ResponseType.APPLY)
    popup.add_button("Close", Gtk.ResponseType.CLOSE)

    grid = Gtk.Grid(row_spacing=4, column_spacing=4)
    grid.set_halign(Gtk.Align.START)
    scroll = Gtk.ScrolledWindow()       # three rows, then scrolls
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroll.set_propagate_natural_height(True)
    scroll.set_max_content_height(3 * 28)
    scroll.set_hexpand(True)
    scroll.add(grid)

    delete_mode = Gtk.ToggleButton(label="Delete")
    delete_mode.set_tooltip_text("show the \u00d7 on each chip")
    delete_mode.set_halign(Gtk.Align.START)
    deletes = []

    def show_deletes(*_):
        for button in deletes:
            button.set_visible(delete_mode.get_active())

    def render():
        for child in grid.get_children():
            grid.remove(child)
        deletes.clear()
        colours = load_saved()
        if not colours:
            grid.attach(Gtk.Label(label="nothing saved yet"), 0, 0, 1, 1)
        for index, colour in enumerate(colours):
            def use(_button, colour=colour):
                entry.set_text(colour)        # same path as typing: live preview
                popup.destroy()

            def drop(_button, colour=colour):
                store_saved([c for c in load_saved() if c != colour])
                render()

            swatch = chip(colour)
            swatch.set_tooltip_text("use " + colour)
            swatch.connect("clicked", use)
            delete = Gtk.Button(label="\u00d7")
            delete.set_relief(Gtk.ReliefStyle.NONE)
            delete.set_no_show_all(True)     # only Delete mode shows it
            delete.set_visible(delete_mode.get_active())
            delete.set_tooltip_text("delete " + colour)
            delete.connect("clicked", drop)
            deletes.append(delete)
            cell = Gtk.Box(spacing=2)
            cell.set_valign(Gtk.Align.CENTER)
            cell.pack_start(swatch, False, False, 0)
            cell.pack_start(delete, False, False, 0)
            grid.attach(cell, index % 8, index // 8, 1, 1)
        grid.show_all()

    delete_mode.connect("toggled", show_deletes)
    chips_row = Gtk.Box(spacing=8)      # toggle beside the chips, not under them
    chips_row.pack_start(scroll, True, True, 0)
    chips_row.pack_start(delete_mode, False, False, 0)
    popup.get_content_area().pack_start(chips_row, True, True, 0)

    def save(*_):
        colour = as_hex(chooser.get_rgba())
        colours = load_saved()
        if colour not in colours:
            store_saved(colours + [colour])
            render()

    def on_response(window, response):
        if response != Gtk.ResponseType.APPLY:   # save keeps the window open
            window.destroy()

    def on_key(window, event):
        if event.keyval == Gdk.KEY_Escape:
            window.destroy()
            return True
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            save()
            return True
        return False

    popup.get_widget_for_response(Gtk.ResponseType.APPLY).connect("clicked", save)
    popup.connect("response", on_response)
    popup.connect("key-press-event", on_key)

    render()
    popup.show_all()
    popup.present()   # without this the picker keeps the keyboard


if not text_only:
    transparent_button = Gtk.Button(label="Transparent")
    transparent_button.set_tooltip_text("drop the bar background, keep the text colour")
    row.pack_start(transparent_button, False, False, 0)

saved_button = Gtk.Button(label="Saved colours")
saved_button.set_tooltip_text("save / delete saved colours")
saved_button.connect("clicked", open_saved)
row.pack_start(saved_button, False, False, 0)

box = dialog.get_content_area()
box.pack_start(chooser, True, True, 0)
box.pack_start(row, False, False, 6)

pending = []
syncing = False


def preview(rgba):
    # one write per 80 ms while dragging instead of one per pixel
    for source in pending:
        GLib.source_remove(source)
    pending.clear()
    colour = as_hex(rgba)

    def write():
        pending.clear()
        apply(colour)
        return False

    pending.append(GLib.timeout_add(80, write))


def mark(on):
    global transparent
    transparent = on or text_only
    text_button.set_sensitive(transparent)


def clear_button(*_):
    mark(True)
    apply("transparent")   # live, like typing; Apply keeps it, Esc puts `start` back


if not text_only:
    transparent_button.connect("clicked", clear_button)


def on_chooser(*_):
    global syncing
    if syncing:
        return
    mark(False)
    rgba = chooser.get_rgba()
    syncing = True
    entry.set_text(as_hex(rgba))
    syncing = False
    preview(rgba)


def on_entry(*_):
    global syncing
    if syncing:
        return
    mark(False)
    rgba = parse(entry.get_text())
    if rgba is None:
        return
    syncing = True
    chooser.set_rgba(rgba)
    syncing = False
    preview(rgba)


chooser.connect("notify::rgba", on_chooser)
entry.connect("changed", on_entry)


# Gtk.Dialog's run() loop does not turn Escape into a response here, and the
# entry does not fire "activate", so both keys are handled on the window.
def on_key(_widget, event):
    if event.keyval == Gdk.KEY_Escape:
        dialog.response(Gtk.ResponseType.CANCEL)
        return True
    if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
        dialog.response(Gtk.ResponseType.OK)
        return True
    return False


dialog.connect("key-press-event", on_key)
start_rgba = Gdk.RGBA()
start_rgba.parse(start_fg if text_only else (start if start.startswith("#") else "#000000"))
syncing = True         # the initial fill must not recolour a transparent bar
chooser.set_rgba(start_rgba)
entry.set_text(as_hex(start_rgba))
syncing = False

def finish(response):
    if response == Gtk.ResponseType.NONE:
        return          # the Accent text button lives in the action area
    for source in pending:
        GLib.source_remove(source)
    if response == Gtk.ResponseType.CANCEL:
        # restore the bg *and* the ink; Accent text may have repainted the ink
        apply("transparent" if start_transparent else start, start_fg)
    elif transparent:
        apply("transparent")
    else:
        apply(as_hex(chooser.get_rgba()))
    dialog.destroy()
    Gtk.main_quit()


# Not dialog.run(): its grab would swallow every click and key aimed at the
# saved-colours window.
dialog.connect("response", lambda _dialog, response: finish(response))


# Closing from the window manager (SUPER+Q or a titlebar button) only destroys
# the window; without this the process stays alive with nothing on screen and
# the next launch adds a second copy. Abandoning it is a Cancel.
def on_delete(*_):
    finish(Gtk.ResponseType.CANCEL)
    return True


dialog.connect("delete-event", on_delete)
dialog.show_all()
dialog.present()      # takes keyboard focus when started from a keybind
entry.grab_focus()
Gtk.main()
