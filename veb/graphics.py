"""Compose moving portrait B-roll from screen recordings without a browser."""

import math
from functools import lru_cache

import av
from PIL import Image, ImageDraw, ImageFont

from .common import FPS

COLORS = ("#FFAE77", "#97D6FC", "#AFEDBA", "#DDC0FF", "#FFD65C", "#FF9095", "#74E7D6", "#B5BDFE")


@lru_cache
def font(size):
    return ImageFont.load_default(size=size)


def screen_frames(path):
    with av.open(str(path)) as video:
        video.streams.video[0].codec_context.thread_count = 1
        frames = [frame.to_image() for frame in video.decode(video=0)]
    if len(frames) != 200 or any(im.size != (480, 322) for im in frames):
        raise ValueError(f"Expected a 200-frame 480x322 screen capture: {path}")
    return frames


def draw(plate, topic, label, color, t, index):
    ink = "#121827"
    im = Image.new("RGB", (360, 640), ink)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((22, 29, 33, 40), radius=3, fill=color)
    d.text((43, 26), topic.upper(), font=font(15), fill="#F1F4FA")
    d.text((337, 26), "FIELD NOTES", anchor="ra", font=font(13), fill="#B3BDD0")
    d.line((22, 61, 338, 61), fill="#4A5061")
    size = 49
    while d.textlength(label, font=font(size)) > 314:
        size -= 1
    d.text((20, 89), label, font=font(size), fill=color, stroke_width=1)
    # One moving tracking point and a slow pan across real desktop detail.
    x = int(60 + 60 * math.sin(index * 2.1 + t * 0.045))
    im.paste(plate.crop((x, 0, x + 360, 322)), (0, 170))
    d.rectangle((0, 490, 359, 494), fill=color)
    for k in range(40):
        h = 3 + int(22 * (0.5 + 0.5 * math.sin(k * 0.6 + t * 0.21 + index)) ** 3)
        d.line(
            (24 + 8 * k, 554 - h, 24 + 8 * k, 554 + h),
            fill=color if k <= t * 40 // 72 else "#536078",
            width=4,
        )
    d.text((22, 596), "SOURCE   /   " + str(index + 1).zfill(2), font=font(14), fill="#B3BDD0")
    d.text((338, 596), f"{t // 20:02} : {t % 20:02}", anchor="ra", font=font(14), fill=color)
    return im


def compose(path, plates, topic, title, index, lift):
    with av.open(str(path), "w") as mux:
        stream = mux.add_stream("libx264", rate=FPS)
        stream.codec_context.width, stream.codec_context.height = 360, 640
        stream.codec_context.pix_fmt = "yuv420p"
        stream.codec_context.options = {"preset": "veryfast", "crf": "15", "threads": "2"}
        for t in range(72):
            plate = plates[index * 15 + t]
            im = draw(plate, topic, title, COLORS[index], t, index)
            frame = av.VideoFrame.from_image(im).reformat(format="yuv420p")
            if lift:
                import numpy as np

                y = np.frombuffer(frame.planes[0], np.uint8)
                y[:] = y.astype(np.int16).clip(lift, 255) - lift
            mux.mux(stream.encode(frame))
        mux.mux(stream.encode())
