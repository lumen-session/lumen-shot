"""What lumen-shot draws on a picture: a list of items, painted on a clear layer of their own, so that the eraser
takes off what was drawn and never the picture under it. Coordinates are the picture's."""
import math

import cairo
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Pango, PangoCairo

TOOLS = ("pencil", "arrow", "text", "eraser", "mosaic", "blur")
COLOURS = ("#e5484d", "#f5c518", "#30a46c", "#3b82f6", "#000000", "#ffffff")
WIDTHS = (3, 6, 12)
TEXT_SIZES = dict(zip(WIDTHS, (18, 28, 48)))
BLOCK = 12          # pixels of a mosaic's square, coarse enough that text is not read


class Item:
    """One stroke, arrow, text or hidden rectangle. An arrow and a rectangle use the first and last points."""

    def __init__(self, tool, colour, width, points, text=""):
        self.tool, self.colour, self.width, self.points, self.text = tool, colour, width, list(points), text


def set_colour(cr, colour):
    c = Gdk.RGBA()
    c.parse(colour)
    cr.set_source_rgb(c.red, c.green, c.blue)


def path(cr, points):
    cr.move_to(*points[0])
    for point in points[1:] or points:      # a single point: a dot
        cr.line_to(*point)


def paint_arrow(cr, item):
    (x0, y0), (x1, y1) = item.points[0], item.points[-1]
    length = math.hypot(x1 - x0, y1 - y0)
    if length < 1:
        return
    angle = math.atan2(y1 - y0, x1 - x0)
    head = min(length, item.width * 3 + 8)
    cr.move_to(x0, y0)
    cr.line_to(x1 - math.cos(angle) * head * .8, y1 - math.sin(angle) * head * .8)
    cr.stroke()
    cr.move_to(x1, y1)
    for side in (-1, 1):
        cr.line_to(x1 - math.cos(angle + side * .45) * head, y1 - math.sin(angle + side * .45) * head)
    cr.close_path()
    cr.fill()


def paint_hidden(cr, source, item):
    (x0, y0), (x1, y1) = item.points[0], item.points[-1]
    x, y = max(0, int(min(x0, x1))), max(0, int(min(y0, y1)))
    w = min(source.get_width(), int(max(x0, x1))) - x
    h = min(source.get_height(), int(max(y0, y1))) - y
    if w < 1 or h < 1:
        return
    # averaged down to a pixel a block, then up: as squares, or smoothed
    small = source.new_subpixbuf(x, y, w, h).scale_simple(max(1, w // BLOCK), max(1, h // BLOCK),
                                                          GdkPixbuf.InterpType.BILINEAR)
    how = GdkPixbuf.InterpType.NEAREST if item.tool == "mosaic" else GdkPixbuf.InterpType.BILINEAR
    Gdk.cairo_set_source_pixbuf(cr, small.scale_simple(w, h, how), x, y)
    cr.rectangle(x, y, w, h)
    cr.fill()


def paint(cr, source, item):
    cr.save()
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_line_width(item.width)
    set_colour(cr, item.colour)
    if item.tool == "pencil":
        path(cr, item.points)
        cr.stroke()
    elif item.tool == "eraser":
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.set_line_width(item.width * 4)
        path(cr, item.points)
        cr.stroke()
    elif item.tool == "arrow":
        paint_arrow(cr, item)
    elif item.tool == "text":
        layout = PangoCairo.create_layout(cr)
        font = Pango.FontDescription("Sans Bold")
        font.set_absolute_size(TEXT_SIZES[item.width] * Pango.SCALE)
        layout.set_font_description(font)
        layout.set_text(item.text, -1)
        cr.move_to(*item.points[0])
        PangoCairo.show_layout(cr, layout)
    else:
        paint_hidden(cr, source, item)
    cr.restore()


def layer(source, items, under=None):
    """The items on a clear surface as big as `source`; `under` is a layer to start from, which is left as it is."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, source.get_width(), source.get_height())
    cr = cairo.Context(surface)
    if under:
        cr.set_source_surface(under, 0, 0)
        cr.paint()
    for item in items:
        paint(cr, source, item)
    surface.flush()
    return surface


def compose(source, items):
    """The picture with the items on it."""
    if not items:
        return source
    w, h = source.get_width(), source.get_height()
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    cr = cairo.Context(surface)
    Gdk.cairo_set_source_pixbuf(cr, source, 0, 0)
    cr.paint()
    cr.set_source_surface(layer(source, items), 0, 0)
    cr.paint()
    return Gdk.pixbuf_get_from_surface(surface, 0, 0, w, h)


def icon(tool, colour):
    """A tool's picture for the bar, 20 x 20: drawn here, as icon themes lack most of them."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 20, 20)
    cr = cairo.Context(surface)
    set_colour(cr, colour)
    cr.set_line_width(2)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)

    def line(*points, close=False):
        path(cr, points)
        if close:
            cr.close_path()
        cr.stroke()

    if tool == "pencil":
        line((3, 17), (4, 13), (14, 3), (17, 6), (7, 16), close=True)
    elif tool == "arrow":
        line((4, 16), (16, 4))
        line((8, 4), (16, 4), (16, 12))
    elif tool == "text":
        line((4, 6), (4, 4), (16, 4), (16, 6))
        line((10, 4), (10, 16))
        line((8, 16), (12, 16))
    elif tool == "eraser":
        line((3, 13), (11, 4), (17, 9), (10, 17), (7, 17), close=True)
        line((7, 9), (13, 14))
        line((10, 17), (17, 17))
    elif tool == "mosaic":
        for x in range(3):
            for y in range(3):
                if (x + y) % 2 == 0:
                    cr.rectangle(3 + x * 5, 3 + y * 5, 4.5, 4.5)
        cr.fill()
    else:       # blur: a drop fading
        for x, y, r in ((10, 10, 4), (10, 3, 1.5), (10, 17, 1.5), (3, 10, 1.5), (17, 10, 1.5),
                        (5, 5, 1), (15, 5, 1), (5, 15, 1), (15, 15, 1)):
            cr.arc(x, y, r, 0, 2 * math.pi)
            cr.fill()
    surface.flush()
    return surface
