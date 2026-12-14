"""The one source of mark colours and shapes for every qa-agent-skills screenshot.

Other scripts import this file; none draws marks or keeps mark colours of its own.

    import os, sys
    sys.path.insert(0, "<plugin>/skills/annotate-screen/scripts")
    import marks

Two palettes, never mixed on one image:
    VERDICT  judged against a source (types C before-after and D bug)
             bug   red    fails or differs from the source
             ok    green  passes, matches or is fixed
             fact  blue   a second spot that proves the verdict
             odd   amber  differs, but there is no source to judge by
    EXPLAIN  no verdict (types A screen-tour and B explain-change)
             pin   accent blue  "this is X" or "this changed"
             issue amber        a rough edge on a tour

Needs Pillow for the drawing functions; the palettes need nothing.
"""

VERDICT = {"bug": (200, 20, 30), "ok": (21, 128, 61), "fact": (29, 78, 216), "odd": (217, 132, 0)}
EXPLAIN = {"pin": (47, 111, 235), "issue": (217, 132, 0)}
GREY = (75, 85, 99)
INK = (30, 34, 42)
FONTS = [("/System/Library/Fonts/Helvetica.ttc", 1), ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0),
         ("C:/Windows/Fonts/arialbd.ttf", 0)]  # (path, index of the bold face)
FONTS_REGULAR = [("/System/Library/Fonts/Helvetica.ttc", 0), ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0),
                 ("C:/Windows/Fonts/arial.ttf", 0)]


def hexc(rgb):
    """(200, 20, 30) -> '#c8141e', for HTML and CSS builders."""
    return "#%02x%02x%02x" % rgb


def font(size, bold=True):
    from PIL import ImageFont
    for path, index in (FONTS if bold else FONTS_REGULAR):
        try:
            return ImageFont.truetype(path, size, index=index)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


# ---------- type D: bug (numbered box, caption pill, Expected / Why lines) ----------

def bug_marks(im, marks, scale=1):
    """Draw numbered marks on a PIL image in place. Each mark: n, kind (bug|ok|fact|odd), box, at, text,
    optional expected and why. Raises ValueError on a caption outside the image or over another caption."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(im)
    px = lambda v: round(v * scale)
    big, mid, small = font(px(18)), font(px(15)), font(px(13))
    for m in marks:
        if m["kind"] not in VERDICT:
            raise ValueError(f"mark {m['n']}: kind must be one of {', '.join(VERDICT)}")
        d.rounded_rectangle(m["box"], px(10), outline=VERDICT[m["kind"]], width=px(4))
    placed = []
    for m in marks:
        c, (x, y) = VERDICT[m["kind"]], m["at"]
        rows = [(big, m["text"], px(36), px(54))]
        if m.get("expected"):
            rows.append((mid, f"Expected: {m['expected']}", px(28), px(24)))
        if m.get("why"):
            rows.append((small, f"Why: {m['why']}", px(20), px(24)))
        right = x + max(d.textlength(t, font=f) + pad for f, t, _, pad in rows)
        bottom = y + sum(h for _, _, h, _ in rows) + px(6) * (len(rows) - 1)
        if x < 0 or y < 0 or right > im.width or bottom > im.height:
            raise ValueError(f"mark {m['n']}: caption {x},{y} to {right:.0f},{bottom} is outside the "
                             f"{im.width}x{im.height} image")
        for n, (a, b, e, g) in placed:
            if x < e and a < right and y < g and b < bottom:
                raise ValueError(f"mark {m['n']}: caption covers the caption of mark {n}")
        placed.append((m["n"], (x, y, right, bottom)))
        for f, text, h, pad in rows:
            w = d.textlength(text, font=f)
            if f is big:
                d.rounded_rectangle((x, y, x + w + pad, y + h), h // 2, fill=c)
                d.ellipse((x + px(5), y + px(5), x + px(31), y + px(31)), fill="white")
                d.text((x + px(18), y + h / 2), str(m["n"]), font=f, fill=c, anchor="mm")
                d.text((x + px(40), y + h / 2), text, font=f, fill="white", anchor="lm")
            elif f is mid:
                d.rounded_rectangle((x, y, x + w + pad, y + h), h // 2, fill="white", outline=VERDICT["ok"], width=px(2))
                d.text((x + px(12), y + h / 2), text, font=f, fill=VERDICT["ok"], anchor="lm")
            else:
                d.rectangle((x + px(8), y, x + w + px(16), y + h), fill="white")
                d.text((x + px(12), y + h / 2), text, font=f, fill=GREY, anchor="lm")
            y += h + px(6)
    return im


# ---------- type C: before-after (boxed crops) and side-by-side panels ----------

def wrap(d, text, fnt, width):
    lines, line = [], ""
    for word in text.split():
        if line and d.textlength(line + " " + word, font=fnt) > width:
            lines.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    return lines + [line]


def line_width(crop_width, box):
    """Box outline width: grows with the crop, but never more than a tenth of the box's short side, so a box
    drawn tight around one line of text never covers that text (a wide 2x crop gave 15 px on a 40 px box)."""
    short = min(box[2] - box[0], box[3] - box[1])
    return max(2, min(max(4, crop_width // 150), int(short // 10)))


def panel(path, crop, boxes, scale=1.0):
    """Open a screenshot, draw boxes (x0, y0, x1, y1, colour, label) in its pixels, return the crop.
    colour is a VERDICT key or an RGB tuple from VERDICT."""
    from PIL import Image, ImageDraw
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    cw = int((crop[2] - crop[0]) * scale)  # marks are sized to the crop, not the full shot
    for x0, y0, x1, y1, colour, label in boxes:
        colour = VERDICT.get(colour, colour) if isinstance(colour, str) else colour
        x0, y0, x1, y1 = [v * scale for v in (x0, y0, x1, y1)]
        d.rectangle([x0, y0, x1, y1], outline=colour, width=line_width(cw, (x0, y0, x1, y1)))
        if not label:
            continue
        f = font(max(22, cw // 28))
        tw, th = d.textlength(label, font=f), getattr(f, "size", 12) + 8
        left, top, right = crop[0] * scale, crop[1] * scale, min(crop[2] * scale, im.width)
        ty = y0 - th - 2 if y0 - th - 2 > top else y1 + 2
        tx = max(left + 4, min(x0, right - tw - 14))
        d.rectangle([tx, ty, tx + tw + 10, ty + th], fill=colour)
        d.text((tx + 5, ty + 2), label, font=f, fill="white")
    return im.crop([int(v * scale) for v in crop])


def compose(out, columns, width=420, pad=16, head=46):
    """columns: [(name, panel_image, [(colour, caption), ...]), ...] side by side, captions under each."""
    from PIL import Image, ImageDraw
    cap = font(17, bold=False)
    panels = []
    for name, img, caps in columns:
        h = int(img.height * width / img.width)
        panels.append((name, img.resize((width, h), Image.LANCZOS), caps))
    maxh = max(p[1].height for p in panels)
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    wrapped = [[(VERDICT.get(c, c) if isinstance(c, str) else c, wrap(probe, t, cap, width - 26)) for c, t in caps]
               for _, _, caps in panels]
    cap_h = max(sum(22 * len(lines) + 8 for _, lines in w) for w in wrapped) + 20
    total_w = len(panels) * width + (len(panels) + 1) * pad
    total_h = 14 + head + maxh + cap_h + pad
    canvas = Image.new("RGB", (total_w, total_h), (246, 247, 250))
    d = ImageDraw.Draw(canvas)
    for i, (name, img, caps) in enumerate(panels):
        x, y = pad + i * (width + pad), 14
        d.rectangle([x, y, x + width, y + head - 6], fill=(60, 64, 74))
        d.text((x + 12, y + 8), name, font=font(26), fill="white")
        canvas.paste(img, (x, y + head))
        cy = y + head + maxh + 10
        for colour, lines in wrapped[i]:
            d.ellipse([x, cy + 4, x + 16, cy + 20], fill=colour)
            for k, line in enumerate(lines):
                d.text((x + 24, cy + 22 * k), line, font=cap, fill=INK)
            cy += 22 * len(lines) + 8
    canvas.save(out, quality=88)
    return out
