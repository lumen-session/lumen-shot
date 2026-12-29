"""The drawing on a picture, loaded from the installed module; needs no display.

    annotate_test.py PREFIX/share/lumen-wm
"""
import sys, unittest

sys.path.insert(0, sys.argv.pop(1))
import lumen_annotate as annotate
from lumen_annotate import Item

GdkPixbuf = annotate.GdkPixbuf
RED, BLUE = "#ff0000", "#0000ff"


def stripes(w=120, h=60):
    """Black and white columns, one pixel each: what hiding has to make unreadable."""
    data = b"".join(bytes((255 * (x % 2),) * 3) for _ in range(h) for x in range(w))
    return GdkPixbuf.Pixbuf.new_from_bytes(annotate.GLib.Bytes.new(data), GdkPixbuf.Colorspace.RGB, False, 8,
                                           w, h, w * 3)


def at(pixbuf, x, y):
    p, i = pixbuf.get_pixels(), y * pixbuf.get_rowstride() + x * pixbuf.get_n_channels()
    return tuple(p[i:i + 3])


class Drawing(unittest.TestCase):
    def test_nothing_drawn_leaves_the_picture(self):
        out = annotate.compose(stripes(), [])
        self.assertEqual((out.get_width(), out.get_height(), at(out, 0, 0), at(out, 1, 0)),
                         (120, 60, (0, 0, 0), (255, 255, 255)))

    def test_pencil_and_arrow_in_their_colour(self):
        out = annotate.compose(stripes(), [Item("pencil", RED, 6, [(10, 10), (60, 10)]),
                                           Item("arrow", BLUE, 6, [(10, 40), (100, 40)])])
        self.assertEqual(at(out, 30, 10), (255, 0, 0))
        self.assertEqual(at(out, 50, 40), (0, 0, 255))
        self.assertEqual(at(out, 86, 34), (0, 0, 255))      # the head is wider than the line

    def test_a_click_of_the_pencil_is_a_dot(self):
        out = annotate.compose(stripes(), [Item("pencil", RED, 6, [(30, 30)])])
        self.assertEqual(at(out, 30, 30), (255, 0, 0))

    def test_text(self):
        out = annotate.compose(stripes(), [Item("text", RED, 6, [(5, 5)], "MMM")])
        self.assertTrue(any(at(out, x, y) == (255, 0, 0) for x in range(5, 60) for y in range(5, 35)))

    def test_the_eraser_takes_off_what_was_drawn_and_never_the_picture(self):
        source = stripes()
        out = annotate.compose(source, [Item("pencil", RED, 6, [(10, 30), (100, 30)]),
                                        Item("eraser", RED, 6, [(50, 10), (50, 50)])])
        self.assertEqual(at(out, 50, 30), at(source, 50, 30))
        self.assertEqual(at(out, 51, 30), at(source, 51, 30))
        self.assertEqual(at(out, 90, 30), (255, 0, 0))

    def test_hiding_makes_the_columns_unreadable(self):
        for tool in ("mosaic", "blur"):
            with self.subTest(tool):
                out = annotate.compose(stripes(), [Item(tool, RED, 6, [(96, 48), (12, 12)])])     # dragged backwards
                for x in range(30, 70):
                    self.assertLess(abs(at(out, x, 30)[0] - at(out, x + 1, 30)[0]), 30)
                    self.assertTrue(60 < at(out, x, 30)[0] < 200)
                self.assertEqual(at(out, 110, 30), (0, 0, 0))                                   # outside it

    def test_small_and_outside_shapes(self):
        items = [Item("mosaic", RED, 6, [(5, 5), (8, 7)]), Item("blur", RED, 6, [(5, 5), (5, 5)]),
                 Item("mosaic", RED, 6, [(100, 40), (500, 500)]), Item("blur", RED, 6, [(-50, -50), (-10, -10)]),
                 Item("pencil", RED, 6, [(-20, -20), (500, 500)]), Item("arrow", RED, 6, [(9, 9), (9, 9)])]
        out = annotate.compose(stripes(), items)
        self.assertEqual((out.get_width(), out.get_height()), (120, 60))

    def test_icons(self):
        for tool in annotate.TOOLS:
            self.assertEqual(annotate.icon(tool, "#ffffff").get_width(), 20)


if __name__ == "__main__":
    unittest.main()
