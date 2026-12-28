"""The recording's bar, loaded from the installed program: run on Xvfb, with the program's path as argument. The ffmpeg it
runs is one of the tests', as slow as they want."""
import importlib.machinery, importlib.util, os, subprocess, sys, tempfile, time, unittest

loader = importlib.machinery.SourceFileLoader("shot_program", sys.argv.pop(1))
program = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(program)
GdkPixbuf, GLib, Gtk = program.GdkPixbuf, program.GLib, program.Gtk

FFMPEG = """#!/bin/sh
for last; do :; done
echo "$*" >>"$FAKE/calls"
case "$*" in
*lavfi*) sleep "$TRY"; exit "$CARD" ;;
esac
echo video >"$last"
case "$*" in
*pipe:*) trap 'exit 255' INT; while :; do sleep 0.05; done ;;
esac
head -c 1 >/dev/null
sleep 0.6
exit "$ENDS"
"""


class Recording(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.dir = work.name
        with open(self.dir + "/ffmpeg", "w") as f:
            f.write(FFMPEG)
        os.chmod(self.dir + "/ffmpeg", 0o755)
        old = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        os.environ.update(PATH=self.dir + ":" + old["PATH"], FAKE=self.dir, TRY="0.8", CARD="0", ENDS="0")
        self.notes, self.quits, self.video = [], [], self.dir + "/videos/a.mp4"
        self.change("notify", lambda title, body="", **_k: self.notes.append((title, body)))
        self.change("video_path", lambda: self.video)
        self.change("NVENC", self.dir + "/nvenc")
        self.change("LOG", self.dir + "/log")
        program.Nvenc.trying = None
        quit_ = Gtk.main_quit
        Gtk.main_quit = lambda: self.quits.append(1)
        self.addCleanup(setattr, Gtk, "main_quit", quit_)

    def change(self, name, value):
        self.addCleanup(setattr, program, name, getattr(program, name))
        setattr(program, name, value)

    def until(self, what, seconds=8):
        end = time.monotonic() + seconds
        while not what() and time.monotonic() < end:
            Gtk.main_iteration_do(False)
            time.sleep(0.005)
        self.assertTrue(what())

    def record(self):
        t = time.monotonic()
        recorder = program.Recorder((100, 100, 200, 100), {"mic": False, "desktop": False})
        self.assertLess(time.monotonic() - t, 0.4)      # the card is tried apart
        return recorder

    def calls(self, what):
        try:
            with open(self.dir + "/calls") as f:
                return sum(what in line for line in f)
        except OSError:
            return 0

    def test_it_says_that_it_starts_and_that_it_saves(self):
        recorder = self.record()
        starting = recorder.clock.get_text()
        self.assertTrue(recorder.bar.get_visible() and recorder.spinner.get_visible())
        self.assertNotRegex(starting, r"\d")
        self.until(lambda: recorder.started)
        self.assertEqual(recorder.clock.get_text(), "0:00")
        self.assertFalse(recorder.spinner.get_visible())
        self.assertEqual(self.calls("h264_nvenc -preset"), 1)
        self.until(lambda: os.path.exists(self.video))
        t = time.monotonic()
        recorder.button.clicked()
        self.assertLess(time.monotonic() - t, 0.1)
        self.assertTrue(recorder.bar.get_visible() and recorder.spinner.get_visible())
        self.assertFalse(recorder.button.get_sensitive())
        self.assertNotIn(recorder.clock.get_text(), (starting, "0:00"))
        self.assertEqual(self.quits, [])
        self.until(lambda: self.quits)
        self.assertFalse(recorder.failed)
        self.assertEqual(self.notes[-1][1], self.video)

    def test_the_card_is_tried_once_until_a_recording_fails(self):
        os.environ["TRY"] = "0"
        for _time in range(2):
            program.Nvenc.trying = None
            self.assertTrue(program.Nvenc.answer())
        self.assertEqual(self.calls("lavfi"), 1)
        os.environ["ENDS"] = "1"
        recorder = self.record()
        self.until(lambda: os.path.exists(self.video) and recorder.started)
        recorder.stop()
        self.until(lambda: self.quits)
        self.assertTrue(recorder.failed)
        self.assertIn(self.video, self.notes[-1][1])
        self.assertFalse(os.path.exists(program.NVENC))

    def test_a_card_that_cannot_is_not_used_and_is_tried_again(self):
        os.environ.update(TRY="0", CARD="1")
        for _time in range(2):
            program.Nvenc.trying = None
            self.assertFalse(program.Nvenc.answer())
        self.assertEqual(self.calls("lavfi"), 2)

    def test_stopped_before_it_began_it_leaves_nothing(self):
        recorder = self.record()
        recorder.stop()
        self.assertFalse(recorder.bar.get_visible())
        self.until(lambda: self.quits)
        self.assertEqual((self.notes, recorder.failed, os.path.exists(self.video)), ([], False, False))
        self.assertEqual(self.calls("x11grab"), 0)

    def wayland(self, screen):
        for name, what in ("wf-recorder", screen), ("wlr-randr", "exit 1"):
            with open(self.dir + "/" + name, "w") as f:
                f.write("#!/bin/sh\n" + what + "\n")
            os.chmod(self.dir + "/" + name, 0o755)
        self.change("WAYLAND", True)
        os.environ["TRY"] = "0"
        return self.record()

    def test_on_wayland_both_programs_are_ended(self):
        recorder = self.wayland("echo begins; trap 'exit 0' INT; while :; do sleep 0.05; done")
        self.until(lambda: recorder.started and os.path.exists(self.video))
        self.assertEqual(self.calls("-f nut"), 1)
        recorder.stop()
        self.until(lambda: self.quits)
        self.assertEqual((recorder.failed, recorder.screen.returncode, recorder.proc.returncode), (False, 0, 255))

    def test_on_wayland_a_picture_that_ends_by_itself_is_told(self):
        recorder = self.wayland("echo boom; sleep 0.5; exit 1")
        self.until(lambda: self.quits)
        self.assertTrue(recorder.failed)
        self.assertIn("boom", self.notes[-1][1])

    def test_one_that_cannot_begin_is_told(self):
        open(self.dir + "/videos", "w").close()
        recorder = self.record()
        self.until(lambda: self.quits)
        self.assertTrue(recorder.failed)
        self.assertIn("videos", self.notes[-1][1])


class Picture(unittest.TestCase):
    def test_nothing_is_lost_in_the_file(self):
        with tempfile.TemporaryDirectory() as work:
            noise = os.urandom(64 * 48 * 3)
            picture = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(noise), GdkPixbuf.Colorspace.RGB, False, 8, 64, 48, 192)
            program.write(work + "/a.png", program.png(picture))
            self.assertEqual(GdkPixbuf.Pixbuf.new_from_file(work + "/a.png").get_pixels(), noise)

    def test_half_a_file_is_not_left(self):
        with tempfile.TemporaryDirectory() as work:
            done = subprocess.run(["bash", "-c", 'ulimit -f 1; trap "" XFSZ; exec "$@"', "-", sys.executable, "-c",
                                   "import importlib.machinery as m, sys; p = m.SourceFileLoader('p', sys.argv[1]).load_module();"
                                   "p.write(sys.argv[2], bytes(100000))", program.__file__, work + "/a.png"],
                                  capture_output=True, text=True)
            self.assertIn("OSError", done.stderr)
            self.assertFalse(os.path.exists(work + "/a.png"))


if __name__ == "__main__":
    unittest.main()
