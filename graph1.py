from asteval import Interpreter
from scipy.io.wavfile import write as wav_write
from PIL import Image, ImageDraw
import numpy as np
import logging

log = logging.getLogger(__name__)

X_MIN = -10
X_MAX = 10
N_POINTS_AUDIO = 20000
N_POINTS_GRAPH = 2000
SAMPLE_RATE = 24100
WAV_PATH = 'static/output.wav'


def make_interpreter():
    """Create an asteval Interpreter with extra trig helpers (cot, sec, csc)."""
    aeval = Interpreter()

    def _safe_recip(trig_fn, val):
        denom = trig_fn(val)
        return float("nan") if abs(denom) < 1e-12 else float(1.0 / denom)

    aeval.symtable["cot"] = lambda v: _safe_recip(np.tan, v)
    aeval.symtable["sec"] = lambda v: _safe_recip(np.cos, v)
    aeval.symtable["csc"] = lambda v: _safe_recip(np.sin, v)
    aeval.symtable["cosec"] = aeval.symtable["csc"]
    return aeval


def run(func):
    """
    Evaluate func (a Python math expression string in x) over [X_MIN, X_MAX].

    Returns a dict with:
        x_vals  – list of x coordinates (floats)
        y_vals  – list of corresponding y values (floats)

    Also writes static/output.wav for the browser to play.
    Raises ValueError if the expression produces no valid points.
    """
    aeval = make_interpreter()

    x_vals = []
    y_vals = []
    for xv in np.linspace(X_MIN, X_MAX, N_POINTS_GRAPH):
        aeval.symtable['x'] = xv
        yv = aeval(func)
        if aeval.error or yv is None:
            aeval.error = []
            continue
        if not isinstance(yv, (int, float)) or yv != yv:
            continue
        x_vals.append(float(xv))
        y_vals.append(float(yv))

    if not y_vals:
        raise ValueError(f"Expression {func!r} produced no valid points on [{X_MIN}, {X_MAX}]")

    audio_y_vals = []
    for xv in np.linspace(X_MIN, X_MAX, N_POINTS_AUDIO):
        aeval.symtable['x'] = xv
        yv = aeval(func)
        if aeval.error or yv is None:
            aeval.error = []
            continue
        if not isinstance(yv, (int, float)) or yv != yv:
            continue
        audio_y_vals.append(float(yv))

    _write_wav(audio_y_vals)
    _save_png(x_vals, y_vals)

    return {'x_vals': x_vals, 'y_vals': y_vals, 'audio_url': '/static/output.wav'}


def _save_png(x_vals, y_vals):
    """Write a debug PNG to static/graph.png using the graph-resolution data."""
    size = 600
    xrange = X_MAX - X_MIN
    yrange = X_MAX - X_MIN  # square aspect — reuse same range for y axis

    image = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(image)

    # Grid lines
    for i in range(20):
        pos = (i / 20) * size
        clr = "#FF9999" if i == 10 else "#CCCCFF"
        draw.line([(pos, 0), (pos, size)], fill=clr, width=1)
        draw.line([(0, pos), (size, pos)], fill=clr, width=1)

    if y_vals:
        ymin, ymax = min(y_vals), max(y_vals)
        y_span = ymax - ymin if ymax != ymin else 1.0

        points = []
        for xv, yv in zip(x_vals, y_vals):
            px = (xv - X_MIN) / xrange * size
            py = size - (yv - ymin) / y_span * size
            points.append((px, py))

        if len(points) > 1:
            draw.line(points, fill='red', width=1)

    image.save("static/graph.png")
    log.info("Saved static/graph.png")


def _write_wav(y_vals):
    """
    Reproduce the original sonification math exactly, then convert the
    float64 result to int16 PCM so browsers can play it.

    Original logic:
      srange = symin - symax  (negative, by design)
      freq   = -1             (double-negates srange → values in [0, 1])
    The float64 array is then scaled to int16 range [-32767, 32767].
    """
    symin = min(y_vals)
    symax = max(y_vals)
    srange = symin - symax   # intentionally negative

    if srange == 0:
        log.warning("Flat expression — writing silence.")
        silence = np.zeros(len(y_vals), dtype=np.int16)
        wav_write(WAV_PATH, SAMPLE_RATE, silence)
        wav_write('static/eoutput.wav', SAMPLE_RATE, silence)
        return

    freq = -1
    s_array = np.array([])

    for i in range(len(y_vals)):
        sound_val = freq * (y_vals[i] / srange)
        sound_val = int(sound_val)
        s_array = np.append(s_array, sound_val)
        if i != len(y_vals) - 1:
            k = y_vals[i + 1] - y_vals[i]
            s_array = np.append(s_array, [
                freq * ((y_vals[i] + k * 0.1) / srange),
                freq * ((y_vals[i] + k * 0.2) / srange),
                freq * ((y_vals[i] + k * 0.3) / srange),
                freq * ((y_vals[i] + k * 0.4) / srange),
                freq * ((y_vals[i] + k * 0.5) / srange),
                freq * ((y_vals[i] + k * 0.6) / srange),
                freq * ((y_vals[i] + k * 0.7) / srange),
                freq * ((y_vals[i] + k * 0.8) / srange),
                freq * ((y_vals[i] + k * 0.9) / srange),
            ])

    # Scale float64 [min, max] → int16 [-32767, 32767] for browser compatibility
    amax = np.max(np.abs(s_array))
    if amax > 0:
        s_array = (s_array / amax * 32767).astype(np.int16)
    else:
        s_array = s_array.astype(np.int16)

    wav_write(WAV_PATH, SAMPLE_RATE, s_array)
    wav_write('static/eoutput.wav', SAMPLE_RATE, s_array)
    log.info("Wrote %d samples to %s", len(s_array), WAV_PATH)
