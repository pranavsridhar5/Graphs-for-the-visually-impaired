# Graphs for the Visually Impaired

A web application that helps visually impaired users understand mathematical graphs through two complementary outputs: an interactive visual plot and a sonification — a WAV audio file whose pitch encodes the shape of the curve.

---

## How it works

1. The user enters a math expression (e.g. `sin(x) + x**2` or `Sin X`) via text, or speaks one naturally (e.g. "sine x plus x squared") using the microphone.
2. Both text and voice inputs are normalised and converted to a Python expression via a word-normalisation and SymPy parsing pipeline, with an optional local LLM fallback.
3. The server evaluates the expression over the range [-10, 10], generates an interactive Plotly graph, and writes a WAV file whose amplitude encodes the y-values of the function.
4. The browser displays the graph, reads out the domain and range description using the Web Speech API, then plays the sonification audio.

---

## Requirements

- Python 3.10 or later
- A virtual environment (recommended)
- `libportaudio2` is no longer required — audio is now generated server-side as a WAV file

---

## Setup

**1. Clone the repository**

```bash
git clone https://github.com/your-username/Graphs-for-the-visually-impaired.git
cd Graphs-for-the-visually-impaired
```

**2. Create and activate a virtual environment**

```bash
python -m venv .venv
source .venv/bin/activate        # Linux / macOS
.venv\Scripts\Activate.ps1       # Windows (PowerShell)
.venv\Scripts\activate.bat       # Windows (Command Prompt)
```

**3. Install dependencies**

```bash
pip install -r requirements.txt
```

**4. Run the server**

```bash
flask --app app.py run
```

Open `http://127.0.0.1:5000` in a browser.

---

## Usage

### Text input

Type any Python-evaluable or informal math expression in the input box at the top and press Run or Enter. The variable must be `x`. Examples:

```
sin(x) + cos(x)
Sin X
x^2 + 2x - 1
x**3 - x
log(x)
log10(x)
cot(x) + sec(x)
abs(x)
1 / (1 + exp(-x))
```

### Voice input

Left-click in the mic area (or hold Space) to start recording; right-click (or release Space, or pause) to stop. Recognized speech is displayed in real time as you speak, both below the mic icon and in the top input box. Speak the expression naturally:

- "sine x plus cosine x"
- "x square minus two x plus 3"
- "x into cos x"
- "x to the power 7 plus x minus 3"
- "cot x", "sec x", "cosec x"
- "log base 10 of x"
- "absolute value of x"

The spoken input is converted to a Python expression before being processed.

### Output

After submitting an equation:

- The interactive graph appears below the top bar.
- The domain and range are read aloud by the browser's text-to-speech.
- The sonification WAV plays automatically after the description finishes. It can also be replayed at any time using the play button on the result card.
- Each result card shows the parsed expression and can be removed with the x button.

---

## Enabling the local LLM fallback (optional)

The voice NLP pipeline uses word normalisation and SymPy parsing. For expressions it cannot handle, a local Ollama model can be used as a fallback.

**1. Install Ollama**

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

**2. Pull the model**

```bash
ollama pull qwen2.5-math:1.5b
```

**3. Install the Python client**

```bash
pip install ollama
```

**4. Uncomment the fallback code**

In `nlpop.py`, uncomment the body of the `_llm_fallback()` function.

---

## Project structure

```
app.py          Flask server — routes and request handling
graph1.py       Expression evaluator, Plotly data builder, WAV writer
nlpop.py        NLP pipeline: natural language to Python expression
static/
  index.js      Browser logic — mic, fetch, Plotly rendering, audio playback
  styles.css    UI styles
templates/
  index.html    Page markup
requirements.txt
```
