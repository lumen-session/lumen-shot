#!/bin/bash
# lumen-shot on Xvfb: all the screen, a window, a dragged region (and Esc), the clipboard, the bar after a drag
# and a recording (needs ffmpeg) that a second run stops.
#
#   tests/shot/run.sh PREFIX
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
PREFIX=${1:-/usr/local}
WORK=$(mktemp -d)
trap 'kill $(jobs -p) 2>/dev/null; wait 2>/dev/null; rm -rf "$WORK"' EXIT
unset WAYLAND_DISPLAY      # it is an X11 desktop here
export HOME=$WORK/home XDG_CONFIG_HOME=$WORK/home/.config XDG_RUNTIME_DIR=$WORK/run DISPLAY=${DISP:-:95} NO_AT_BRIDGE=1 PATH=$PREFIX/bin:$PATH
mkdir -p "$HOME" "$XDG_RUNTIME_DIR" "$XDG_CONFIG_HOME/lumen"
echo '{"mic": false, "desktop": false}' >"$XDG_CONFIG_HOME/lumen/shot.json"
n=0 fails=0
ok() { n=$((n + 1)); if [ "$1" = 0 ]; then echo "ok $n - $2"; else fails=$((fails + 1)); echo "not ok $n - $2"; fi; }
until_() { local i; for i in $(seq 60); do "$@" && return 0; sleep 0.1; done; return 1; }
Xvfb "$DISPLAY" -screen 0 800x600x24 -nolisten tcp >/dev/null 2>&1 &
for i in $(seq 50); do xprop -root >/dev/null 2>&1 && break; sleep 0.1; done
xterm -bg '#336699' -fg white -geometry 40x10+0+0 -e sleep 120 &
sleep 1.5
size() { identify -format '%wx%h' "$1" 2>/dev/null; }

lumen-shot --full --output "$WORK/full.png" >/dev/null 2>"$WORK/err"
[ "$(size "$WORK/full.png")" = 800x600 ]; ok $? "--full takes all the screen"
[ "$(convert "$WORK/full.png" -crop 1x1+200+100 -format '%[hex:p{0,0}]' info: 2>/dev/null)" = 336699 ]; ok $? "with what is on it"
lumen-shot --full >"$WORK/where" 2>>"$WORK/err"
[ "$(cat "$WORK/where")" = "$HOME/Pictures/Screenshots/$(basename "$(cat "$WORK/where")")" ] && [ -s "$(cat "$WORK/where")" ]
ok $? "without a name it goes to Pictures/Screenshots"
lumen-shot --full --no-save >"$WORK/none" 2>>"$WORK/err"; [ "$(cat "$WORK/none")" = "" ]; ok $? "--no-save keeps no file"
xclip -selection clipboard -t image/png -o 2>/dev/null | identify - >/dev/null 2>&1; ok $? "and the picture is on the clipboard"

lumen-shot --region --output "$WORK/region.png" >/dev/null 2>>"$WORK/err" &
sleep 1.5
xdotool mousemove 100 80 mousedown 1 mousemove 260 190 mousemove 300 230 mouseup 1
until_ test -s "$WORK/region.png"; ok $? "a dragged region is taken"
[ "$(size "$WORK/region.png")" = 200x150 ]; ok $? "as big as it was dragged ($(size "$WORK/region.png"))"
lumen-shot --region --output "$WORK/esc.png" >/dev/null 2>>"$WORK/err" &
P=$!; sleep 1.5; xdotool key Escape; wait $P
[ ! -e "$WORK/esc.png" ]; ok $? "Esc takes nothing"
lumen-shot >"$WORK/bar" 2>>"$WORK/err" &
P=$!; sleep 1.5
xdotool mousemove 120 90 mousedown 1 mousemove 200 150 mousemove 220 170 mouseup 1
sleep 0.5; xdotool key Return; wait $P
[ "$(size "$(cat "$WORK/bar")")" = 100x80 ]; ok $? "after a drag, Enter keeps it in Pictures/Screenshots"
lumen-shot >"$WORK/esc2" 2>>"$WORK/err" &
P=$!; sleep 1.5
xdotool mousemove 120 90 mousedown 1 mousemove 200 150 mouseup 1
sleep 0.5; xdotool key Escape; wait $P
[ "$(cat "$WORK/esc2")" = "" ]; ok $? "and Esc on the bar takes nothing"
# ---- drawing on it: over the xterm, a 100x80 selection at 120,90
pixel() { convert "$1" -crop "1x1+$2+$3" -format '%[hex:p{0,0}]' info: 2>/dev/null; }
drag() { xdotool mousemove "$1" "$2" mousedown 1 mousemove "$3" "$4" mousemove "$5" "$6" mouseup 1; sleep 0.3; }
# edit NAME KEYS...: selects, runs the function and keeps the picture with Enter; its path goes to $E
edit() {
  local name=$1; shift
  lumen-shot >"$WORK/$name" 2>>"$WORK/err" &
  P=$!; sleep 1.5
  drag 120 90 200 150 220 170
  "$@"
  xdotool key Return; wait $P
  E=$(cat "$WORK/$name"); sleep 1.1      # the names go by the second
}
pencil() { xdotool key p; drag 130 120 170 120 210 120; }
edit e1 pencil
[ "$(pixel "$E" 50 30)" = E5484D ]; ok $? "what the pencil draws is in the picture"
[ "$(size "$E")" = 100x80 ]; ok $? "which is as big as the selection still"
undone() { pencil; xdotool key ctrl+z ctrl+z; }
edit e2 undone
[ "$(pixel "$E" 50 30)" = 336699 ]; ok $? "Ctrl+Z takes it back, and with nothing left does nothing"
erased() { pencil; xdotool key e; drag 170 100 170 120 170 140; }
edit e3 erased
[ "$(pixel "$E" 50 30)" = 336699 ] && [ "$(pixel "$E" 20 30)" = E5484D ]; ok $? "the eraser takes off what was drawn only"
typed() { xdotool key t mousemove 130 100 click 1; xdotool type --delay 50 'MMr'; xdotool key dead_acute e Return; }
edit e4 typed
[ "$(convert "$E" -fill black +opaque '#E5484D' -format '%[fx:mean>0]' info: 2>/dev/null)" = 1 ]
ok $? "text is typed (an r in it, an accent) and the first Enter only ends it"
dropped() { pencil; xdotool key Escape; drag 130 140 180 150 210 160; }
edit e5 dropped
[ "$(size "$E")" = 100x80 ] && [ "$(pixel "$E" 50 30)" = E5484D ]
ok $? "Esc lets go of the tool, and a drag then does not lose what was drawn"

python3 -B "$HERE/annotate_test.py" "$PREFIX/share/lumen-wm" >"$WORK/unit" 2>&1
r=$?; ok $r "the drawing and its own tests"; [ $r = 0 ] || cat "$WORK/unit"
if command -v ffmpeg >/dev/null; then
  lumen-shot >"$WORK/video" 2>>"$WORK/err" &
  P=$!; sleep 1.5
  xdotool mousemove 100 80 mousedown 1 mousemove 250 180 mousemove 301 231 mouseup 1
  sleep 0.5; xdotool key r; sleep 2.5
  lumen-shot 2>>"$WORK/err"; ok $? "a second run stops the recording"
  until_ test -s "$WORK/video"; wait $P
  V=$(cat "$WORK/video")
  case $V in "$HOME/Videos/Screencasts/"*.mp4) true ;; *) false ;; esac; ok $? "the video goes to Videos/Screencasts"
  [ "$(ffprobe -v error -select_streams v -show_entries stream=width,height -of csv=p=0 "$V" 2>/dev/null)" = 200,150 ]
  ok $? "as big as it was dragged, even"
  [ ! -e "$XDG_RUNTIME_DIR/lumen-shot.pid" ]; ok $? "and nothing is left running"
  python3 -B -W ignore::DeprecationWarning "$HERE/recorder_test.py" "$PREFIX/bin/lumen-shot"; ok $? "the recording's bar and its own tests"
else
  # CI names what has to be there, so that a green run has tried the recording
  case " ${LUMEN_TEST_REQUIRE:-} " in
    *" ffmpeg "*) ok 1 "ffmpeg is there to try the recording" ;;
    *) echo "# SKIP the recording: ffmpeg is not installed" ;;
  esac
fi
# ---- what goes wrong
mkdir -p "$WORK/bin" "$WORK/tmp"
export PATH=$WORK/bin:$PATH TMPDIR=$WORK/tmp LC_ALL=C.UTF-8 LANGUAGE=en
printf '#!/bin/sh\nprintf "%%s\\n" "$*" >>"%s/notes"\n' "$WORK" >"$WORK/bin/notify-send"
chmod +x "$WORK/bin/notify-send"
rescued() { ls "$TMPDIR"/Screenshot-*.png 2>/dev/null | head -1; }
forget() { rm -f "$TMPDIR"/Screenshot-*.png "$WORK/notes"; echo -n | xclip -selection clipboard >/dev/null 2>&1; }
touch "$WORK/file"      # nothing can be saved under it

forget
timeout 20 lumen-shot --full --output "$WORK/file/a.png" >"$WORK/lost" 2>"$WORK/err2"
[ $? = 1 ] && [ "$(cat "$WORK/lost")" = "" ] && [ "$(size "$(rescued)")" = 800x600 ]
ok $? "a picture that cannot be saved is kept elsewhere, and the program says it failed"
xclip -selection clipboard -t image/png -o 2>/dev/null | identify - >/dev/null 2>&1; ok $? "and is on the clipboard"
grep -q "could not be saved.*$(rescued)" "$WORK/notes" && ! grep -q "Screenshot taken" "$WORK/notes"
ok $? "and a notification says where"

forget
rm -rf "$HOME/Pictures"; touch "$HOME/Pictures"
timeout 8 lumen-shot >"$WORK/lost" 2>>"$WORK/err2" &
P=$!; sleep 1.5
xdotool mousemove 120 90 mousedown 1 mousemove 200 150 mousemove 220 170 mouseup 1
sleep 0.5; xdotool key Return; wait $P
[ $? = 1 ] && [ "$(size "$(rescued)")" = 100x80 ]; ok $? "so is one kept from the bar, and it does not stay running"
rm "$HOME/Pictures"

if command -v ffmpeg >/dev/null; then
  # an ffmpeg that fails after writing something: a black screen, half a video
  cat >"$WORK/bin/ffmpeg" <<EOC
#!/bin/sh
for last; do :; done
case "\$*" in
*image2pipe*) printf 'P6\\n800 600\\n255\\n'; head -c 1440000 /dev/zero; exit 1 ;;
*x11grab*) echo junk >"\$last"; echo "boom: no room" >&2; exit 1 ;;
esac
exec $(command -v ffmpeg) "\$@"
EOC
  chmod +x "$WORK/bin/ffmpeg"
  forget
  lumen-shot --full --output "$WORK/after.png" >/dev/null 2>>"$WORK/err2"
  [ "$(convert "$WORK/after.png" -crop 1x1+200+100 -format '%[hex:p{0,0}]' info: 2>/dev/null)" = 336699 ]
  ok $? "what a failed ffmpeg saw of the screen is not used"
  timeout 30 lumen-shot >"$WORK/video2" 2>>"$WORK/err2" &
  P=$!; sleep 1.5
  xdotool mousemove 100 80 mousedown 1 mousemove 301 231 mouseup 1
  sleep 0.5; xdotool key r; wait $P
  [ $? = 1 ] && grep -q "The recording failed.*boom" "$WORK/notes" && ! grep -q "Recording saved" "$WORK/notes" &&
    [ "$(cat "$WORK/video2")" = "" ]
  ok $? "a recording that ffmpeg fails is not reported as saved"
  rm "$WORK/bin/ffmpeg"
fi
# ---- a click on the notification: the folder, with the file selected
cat >"$WORK/bin/notify-send" <<EOC
#!/bin/sh
[ "\$1" = --help ] && { echo "  -A, --action=[NAME=]Text..."; exit; }
printf '%s\n' "\$*" >>"$WORK/notes"
while [ -e "$WORK/unread" ]; do sleep 0.1; done
cat "$WORK/click"
EOC
cat >"$WORK/files.py" <<'EOC'
import sys
from gi.repository import Gio, GLib
node = Gio.DBusNodeInfo.new_for_xml("""<node><interface name="org.freedesktop.FileManager1"><method name="ShowItems">
<arg type="as" direction="in"/><arg type="s" direction="in"/></method></interface></node>""")
def call(bus, sender, path, iface, method, params, invocation):
    with open(sys.argv[1], "a") as f:
        print(*params.unpack()[0], file=f)
    invocation.return_value(None)
Gio.bus_own_name(Gio.BusType.SESSION, "org.freedesktop.FileManager1", 0, lambda bus, name: bus.register_object(
    "/org/freedesktop/FileManager1", node.interfaces[0], call, None, None), None, None)
GLib.MainLoop().run()
EOC
export DBUS_SESSION_BUS_ADDRESS=unix:path=$WORK/bus
dbus-daemon --session --nofork --nopidfile --address="$DBUS_SESSION_BUS_ADDRESS" >/dev/null 2>&1 &
BUS=$!
until_ test -S "$WORK/bus"
/usr/bin/python3 "$WORK/files.py" "$WORK/shown" 2>>"$WORK/err2" &
FILES=$!
until_ gdbus introspect --session --dest org.freedesktop.FileManager1 --object-path /org/freedesktop/FileManager1 >/dev/null 2>&1
rm -f "$WORK/notes"; echo default >"$WORK/click"; touch "$WORK/unread"
timeout 10 lumen-shot --full --output "$WORK/año 1.png" >"$WORK/where" 2>>"$WORK/err2"
[ $? = 0 ] && [ "$(cat "$WORK/where")" = "$WORK/año 1.png" ]; ok $? "it doesn't stay for the notification to be read"
until_ grep -qs "Screenshot taken" "$WORK/notes"; sleep 0.3
[ ! -e "$WORK/shown" ]; ok $? "nothing opens on its own"
rm "$WORK/unread"
until_ grep -qsx "file://$WORK/a%C3%B1o%201.png" "$WORK/shown"; ok $? "a click on the notification shows the file in its folder"
rm -f "$WORK/notes" "$WORK/shown"; : >"$WORK/click"
lumen-shot --full --output "$WORK/b.png" >/dev/null 2>>"$WORK/err2"
until_ grep -qs "Screenshot taken" "$WORK/notes"; sleep 1
[ ! -e "$WORK/shown" ]; ok $? "one that is dismissed shows nothing"
rm -f "$WORK/notes"; echo default >"$WORK/click"
lumen-shot --full --no-save >/dev/null 2>>"$WORK/err2"
until_ grep -qs "Copied to the clipboard" "$WORK/notes"; sleep 1
! grep -q -e --action "$WORK/notes" && [ ! -e "$WORK/shown" ]; ok $? "nor does one of a picture only on the clipboard"
if command -v ffmpeg >/dev/null; then
  lumen-shot >"$WORK/video3" 2>>"$WORK/err2" &
  P=$!; sleep 1.5
  xdotool mousemove 100 80 mousedown 1 mousemove 301 231 mouseup 1
  sleep 0.5; xdotool key r; sleep 2
  lumen-shot 2>>"$WORK/err2"; wait $P
  until_ grep -qsx "file://$(cat "$WORK/video3")" "$WORK/shown"; ok $? "a click on a recording's shows the video"
fi
kill "$FILES" "$BUS"; unset DBUS_SESSION_BUS_ADDRESS
! grep -E 'Traceback' "$WORK/err2"; ok $? "and none of it is a traceback"

lumen-shot --bogus 2>/dev/null; [ $? = 2 ]; ok $? "an unknown option is refused"
! grep -E 'Traceback|Error' "$WORK/err"; ok $? "with nothing to complain about"
echo "1..$n"
[ "$fails" = 0 ]
