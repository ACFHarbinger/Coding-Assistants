"""Offscreen WebKitGTK snapshot harness for the dashboard (no browser needed).

Usage: python3 dashboard/tools/webkit_snapshot.py <url> <out.png> [wait_seconds] [js]
Loads the Vite dev page (for example http://127.0.0.1:5177/ with a hash route), optionally runs JS,
writes a full-page PNG. Needs python3-gi with WebKit2 4.1 and a display (Wayland or X11).
"""
import sys, gi
gi.require_version('Gtk','3.0'); gi.require_version('WebKit2','4.1')
from gi.repository import Gtk, WebKit2, GLib, Gio
import cairo
url=sys.argv[1]; out=sys.argv[2]; wait=int(sys.argv[3]) if len(sys.argv)>3 else 6
js=sys.argv[4] if len(sys.argv)>4 else ""
win=Gtk.OffscreenWindow(); win.set_default_size(1280,900)
ctx=WebKit2.WebContext.new_ephemeral()
view=WebKit2.WebView.new_with_context(ctx)
st=view.get_settings(); st.set_enable_write_console_messages_to_stdout(True); st.set_enable_developer_extras(True)
win.add(view); win.show_all()
view.load_uri(url)
def shot():
    def done(v,res):
        surf=v.get_snapshot_finish(res); surf.write_to_png(out); print('saved',out); Gtk.main_quit()
    view.get_snapshot(WebKit2.SnapshotRegion.FULL_DOCUMENT, WebKit2.SnapshotOptions.NONE, None, done)
    return False
def run_js():
    if js:
        view.evaluate_javascript(js,-1,None,None,None,lambda v,r: print('js:', v.evaluate_javascript_finish(r).to_string()))
    GLib.timeout_add(1500, shot); return False
GLib.timeout_add(wait*1000, run_js)
GLib.timeout_add(60000, Gtk.main_quit)
Gtk.main()
