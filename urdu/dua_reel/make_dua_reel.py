"""Build a vertical Dua Reel: Urdu hook -> qari recitation (Arabic lines highlighted)
-> Urdu translation -> spoken reference -> call to action, with background music
that fades out under the Quran recitation."""
import json, subprocess, sys, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

cfg = json.load(open(sys.argv[1], encoding="utf-8"))
OUT = cfg["out"]; WORK = cfg["work"]; os.makedirs(WORK, exist_ok=True)
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "resource", "fonts") + "/"
W, H = 1080, 1920
GOLD, WHITE, DIM = (236, 200, 112, 255), (255, 255, 255, 255), (255, 255, 255, 120)


def font(name, size, var=None):
    f = ImageFont.truetype(FONTS + name, size, layout_engine=ImageFont.Layout.RAQM)
    if var:
        try: f.set_variation_by_name(var)
        except Exception: pass
    return f


AR = font("NotoNaskhArabic.ttf", cfg.get("arabic_size", 72), "Bold")
UR_SUB = font("NotoNastaliqUrdu.ttf", 60)
UR_LAB = font("NotoNastaliqUrdu.ttf", 40)
UR_TITLE = font("NotoNastaliqUrdu.ttf", 58)


def card(active):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    n = len(cfg["arabic_lines"]); top, step = 300, 135
    panel = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(panel).rounded_rectangle((60, top - 40, W - 60, top + n * step + 150), 40, fill=(0, 0, 0, 120))
    img.alpha_composite(panel.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(img)
    d.text((W / 2, top - 95), cfg.get("title", "دعا"), font=UR_TITLE, fill=GOLD, anchor="mm", direction="rtl", language="ur")
    y = top + 50
    for i, ln in enumerate(cfg["arabic_lines"]):
        fill = WHITE if active is None else (GOLD if i == active else DIM)
        d.text((W / 2, y), ln, font=AR, fill=fill, anchor="mm", direction="rtl", language="ar", stroke_width=2, stroke_fill=(0, 0, 0, 200))
        y += step
    d.line((W / 2 - 170, y - 25, W / 2 + 170, y - 25), fill=GOLD, width=3)
    d.text((W / 2, y + 30), cfg["source_line"], font=UR_LAB, fill=GOLD, anchor="mm", direction="rtl", language="ur")
    p = f"{WORK}/card_{'all' if active is None else active}.png"; img.save(p); return p


def sub(text, idx, small=None):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    y = 1330
    if small:
        d.text((W / 2, y - 95), small, font=UR_LAB, fill=GOLD, anchor="mm", direction="rtl", language="ur")
    d.text((W / 2, y), text, font=UR_SUB, fill=WHITE, anchor="mm", direction="rtl", language="ur", stroke_width=3, stroke_fill=(0, 0, 0, 230))
    p = f"{WORK}/sub_{idx}.png"; img.save(p); return p


# ---- audio timeline -------------------------------------------------------
segs = cfg["audio"]  # list of {file, start, end, gap_before}
t = 0.0; parts = []; tl = []
for s in segs:
    t += s.get("gap_before", 0.0)
    dur = s["end"] - s["start"]
    tl.append({**s, "t0": t, "t1": t + dur}); t += dur
TOTAL = t + cfg.get("tail", 1.2)

inputs, filters, labels = [], [], []
for i, s in enumerate(tl):
    inputs += ["-i", s["file"]]
    filters.append(f"[{i}:a]atrim={s['start']}:{s['end']},asetpts=PTS-STARTPTS,aformat=sample_rates=44100:channel_layouts=stereo,"
                   f"loudnorm=I=-16:TP=-1.5,afade=t=in:d=0.08,afade=t=out:st={s['end']-s['start']-0.12}:d=0.12,"
                   f"adelay={int(s['t0']*1000)}|{int(s['t0']*1000)}[v{i}]")
    labels.append(f"[v{i}]")
m = len(tl)
inputs += ["-i", cfg["music"]]
# music: gain during speech, faded to silence under the recitation
q = [s for s in tl if s.get("quran")]
vol = str(cfg.get("music_gain", 0.6))
for s in q:
    a, b = s["t0"] - 0.6, s["t1"] + 0.3
    vol = f"if(between(t,{a},{a+0.6}),{vol}*(1-(t-{a})/0.6),if(between(t,{a+0.6},{b}),0,if(between(t,{b},{b+0.8}),{vol}*(t-{b})/0.8,{vol})))"
filters.append(f"[{m}:a]atrim=0:{TOTAL},aformat=sample_rates=44100:channel_layouts=stereo,volume='{vol}':eval=frame,"
               f"afade=t=out:st={TOTAL-2}:d=2[mus]")
filters.append("".join(labels) + f"[mus]amix=inputs={m+1}:normalize=0:duration=longest,alimiter=limit=0.95[aout]")

# ---- video: moving gradient + cards + subtitles ----------------------------
vin = len(inputs) // 2
inputs += ["-f", "lavfi", "-i", f"gradients=s={W}x{H}:c0=0x0d3b37:c1=0x020b0a:nb_colors=2:x0=0:y0=0:x1={W}:y1={H}:speed=0.008:d={TOTAL}:r=30"]
overlays = []  # (png, t0, t1)
cards = {k: card(None if k == "all" else k) for k in ["all"] + list(range(len(cfg["arabic_lines"])))}
for c in cfg["cards"]:            # {"line": None|i, "from": seg_index or seconds...}
    overlays.append((cards["all" if c["line"] is None else c["line"]], c["t0"], c["t1"]))
for i, sb in enumerate(cfg["subs"]):
    overlays.append((sub(sb["text"], i, sb.get("label")), sb["t0"], sb["t1"]))
# convert segment-relative times to absolute
def absolute(spec):
    if isinstance(spec, (int, float)): return float(spec)
    seg, off = spec; return tl[seg]["t0"] + off
prev = f"[{vin}:v]"
for j, (png, a, b) in enumerate(overlays):
    inputs += ["-loop", "1", "-t", str(TOTAL), "-i", png]
    idx = len([x for x in inputs if x == "-i"]) - 1
    a, b = absolute(a), absolute(b)
    filters.append(f"{prev}[{idx}:v]overlay=0:0:enable='between(t,{a:.2f},{b:.2f})'[o{j}]"); prev = f"[o{j}]"
filters.append(f"{prev}format=yuv420p[vout]")
cmd = ["ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[vout]", "-map", "[aout]",
       "-t", f"{TOTAL:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", OUT]
subprocess.run(cmd, check=True)
print("wrote", OUT, f"{TOTAL:.1f}s"); json.dump(tl, open(f"{WORK}/timeline.json", "w"), ensure_ascii=False, indent=1)
