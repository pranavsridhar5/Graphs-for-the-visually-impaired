import re
import logging

from asteval import Interpreter as _AEval
from sympy import Expr, Function, S, csc as _sympy_csc, symbols
from sympy.parsing.sympy_parser import (
    parse_expr,
    standard_transformations,
    implicit_multiplication_application,
    convert_xor,
)

log = logging.getLogger(__name__)

_WORD_MAP = [
    # trig
    (r"\bcosecant\b",                       "csc"),
    (r"\bcosec\b",                          "csc"),
    (r"\bsecant\b",                         "sec"),
    (r"\bcotangent\b",                      "cot"),
    (r"\bsine?\b",                          "sin"),
    (r"\bcosine?\b",                        "cos"),
    (r"\btangent\b",                        "tan"),
    (r"\barcsin\b",                         "asin"),
    (r"\barccos\b",                         "acos"),
    (r"\barctan\b",                         "atan"),
    # "sign" is a common speech-to-text mishearing of "sin"
    (r"\bsign\b",                           "sin"),
    # log / exp
    (r"\bnatural\s+log(?:arithm)?\b",       "log"),
    (r"\blog(?:arithm)?\s+base\s+10\b",     "log10"),
    (r"\blog(?:arithm)?\b",                 "log"),
    (r"\bln\b",                             "log"),
    (r"\be\s*x\s*p(?:onential)?\b",         "exp"),
    # roots / powers
    (r"\bsquare\s+root\s+of\b",             "sqrt"),
    (r"\bsqrt\b",                           "sqrt"),
    (r"\bcube\s+root\s+of\b",               "cbrt"),
    (r"\bto\s+the\s+power\s+of\b",          "**"),
    (r"\bto\s+the\s+power\b",               "**"),
    (r"\braise[d]?\s+to\b",                 "**"),
    (r"\bsquared\b",                        "**2"),
    (r"\bsquare\b",                         "**2"),
    (r"\bcubed\b",                          "**3"),
    (r"\bcube\b",                           "**3"),
    (r"\bto\s+the\s+(\d+)(?:st|nd|rd|th)\s+power\b", r"**\1"),
    (r"\bto\s+the\s+(\w+)\s+power\b",       r"**\1"),
    (r"\bto\s+the\b",                       "**"),
    (r"\^",                                 "**"),
    # absolute value
    (r"\babs(?:olute)?\s+value\s+of\b",     "abs"),
    # arithmetic words
    (r"\bplus\b",                           "+"),
    (r"\bminus\b",                          "-"),
    (r"\btimes\b",                          "*"),
    (r"\binto\b",                           "*"),
    (r"\bmultiplied\s+by\b",               "*"),
    (r"\bdivided\s+by\b",                   "/"),
    (r"\bover\b",                           "/"),
    (r"\bmod(?:ulo)?\b",                    "%"),
    # constants
    (r"\bpi\b",                             "pi"),
    (r"\binfinity\b",                       "oo"),
    # filler words that appear in spoken math
    (r"\bof\b",                             ""),
    (r"\bthe\b",                            ""),
    (r"\bfunction\b",                       ""),
    (r"\bequation\b",                       ""),
    (r"\bgraph\b",                          ""),
    (r"\bwhere\b",                          ""),
    (r"\bwith\b",                           ""),
]

_COMPILED_MAP = [(re.compile(pat, re.IGNORECASE), repl) for pat, repl in _WORD_MAP]


def _number_words_to_digits(text: str) -> str:
    """Replace isolated number-words ('two', 'three') with digits."""
    try:
        from word2number import w2n
        tokens = text.split()
        out = []
        for tok in tokens:
            try:
                out.append(str(w2n.word_to_num(tok)))
            except ValueError:
                out.append(tok)
        return " ".join(out)
    except ImportError:
        log.warning("word2number not installed; skipping number-word conversion")
        return text


def _strip_noise(text: str) -> str:
    """Remove speech punctuation and leading command/equation prefixes."""
    cleaned = text.strip()
    # Strip speech punctuation (keep decimal points inside numbers)
    cleaned = re.sub(r"[?!,;:]", " ", cleaned)
    cleaned = re.sub(r"(?<!\d)\.|\.(?!\d)", "", cleaned)
    # Strip leading spoken prefixes like "plot ...", "y = ...", "y equals ...", "f(x) = ..."
    cleaned = re.sub(
        r"^(?:(?:please\s+)?(?:plot|graph|draw|show(?:\s+me)?)\s+)+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"^(?:y|f\s*\(\s*x\s*\)|f\s+of\s+x)\s*(?:=|equals)\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    return cleaned.strip()


def _word_normalise(text: str) -> str:
    """Apply the lookup table and tidy up spacing/brackets."""
    result = _strip_noise(text).lower()

    result = _number_words_to_digits(result)

    for pattern, replacement in _COMPILED_MAP:
        result = pattern.sub(replacement, result)

    result = re.sub(r"\s{2,}", " ", result).strip()

    result = re.sub(
        r"\b(sin|cos|tan|cot|sec|csc|cosec|asin|acos|atan|log|log10|exp|sqrt|cbrt|abs|Abs)"
        r"\s+([a-z0-9_\(][^\s]*)",
        r"\1(\2)",
        result,
    )

    # Remove spaces around operators
    result = re.sub(r"\s*([\+\-\*\/\%\(\)])\s*", r"\1", result)

    # "2x" or "3sin" → "2*x", "3*sin" (avoid splitting identifiers like log10(x))
    result = re.sub(r"(?<![a-zA-Z_\d])(\d+)([a-zA-Z\(])", r"\1*\2", result)

    log.debug("Word-normalised: %r", result)
    return result



_SYMPY_TRANSFORMS = (
    standard_transformations
    + (implicit_multiplication_application, convert_xor)
)


def _sympy_parse(expr_str: str) -> str | None:
    """
    Try to parse expr_str with SymPy.
    Returns a Python-evaluable string, or None on failure.
    """
    x, e = symbols("x e")
    local_dict = {
        "x": x,
        "e": e,
        "cosec": _sympy_csc,
        "log10": Function("log10"),
        "cbrt": lambda v: v ** (S.One / 3),
    }
    try:
        parsed = parse_expr(
            expr_str,
            local_dict=local_dict,
            transformations=_SYMPY_TRANSFORMS,
        )
        if not isinstance(parsed, Expr):
            return None
        if parsed.free_symbols - {x, e}:
            log.debug("SymPy found unexpected symbols in %r: %s", expr_str, parsed.free_symbols)
            return None
        result = re.sub(r"\bAbs\b", "abs", str(parsed))
        log.debug("SymPy parsed %r → %r", expr_str, result)
        return result
    except Exception as exc:
        log.debug("SymPy could not parse %r: %s", expr_str, exc)
        return None


# ---------------------------------------------------------------------------
# Approach 3 — local LLM fallback via Ollama (placeholder)
# ---------------------------------------------------------------------------
#
# TO ENABLE THIS:
#   1. Install Ollama:        https://ollama.com/download
#   2. Pull a model:          ollama pull qwen2.5-math:1.5b
#   3. Install the client:    pip install ollama
#   4. Uncomment the body of _llm_fallback() below.
#
def _llm_fallback(text: str) -> str | None:
    """
    Ask a locally running Ollama model to convert the natural-language math
    description into a Python-evaluable expression string.
    Returns the expression, or None if unavailable/failed.
    """
    # --- uncomment after completing setup steps above ---
    # import ollama
    # prompt = (
    #     "Convert the following to a single Python math expression using x as "
    #     "the variable. Use only standard Python math syntax (sin, cos, log, "
    #     "sqrt, **, etc.). Return ONLY the expression, no explanation:\n\n"
    #     + text
    # )
    # try:
    #     response = ollama.chat(
    #         model="qwen2.5-math:1.5b",
    #         messages=[{"role": "user", "content": prompt}],
    #     )
    #     raw = response["message"]["content"].strip()
    #     # Strip any markdown code fences the model might add
    #     raw = re.sub(r"^```[a-z]*\n?|```$", "", raw, flags=re.MULTILINE).strip()
    #     log.debug("LLM fallback returned: %r", raw)
    #     return raw
    # except Exception as exc:
    #     log.warning("LLM fallback failed: %s", exc)
    #     return None
    # ----------------------------------------------------
    log.debug("LLM fallback not yet configured; skipping.")
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def nlp(text: str) -> str:
    """
    Convert a natural-language math description to a Python-evaluable expression.

    Tries approach 1+2 first (word normalisation → SymPy parse).
    Falls back to approach 3 (local LLM) if that fails.
    Returns an error string if everything fails.
    """
    log.debug("nlp() received: %r", text)

    normalised = _word_normalise(text)
    result = _sympy_parse(normalised)
    if result is not None:
        return result

    result = _sympy_parse(text)
    if result is not None:
        return result

    result = _llm_fallback(text)
    if result is not None:
        return result

    log.warning("All approaches failed for input: %r", text)
    return "please repeat again"


def nlpdes(text: str) -> str:
    """
    Produce a short spoken description of a math expression's domain and range
    using SymPy — no external API required.
    """
    import numpy as np
    from sympy import S, solveset

    x = symbols("x")
    try:
        expr = parse_expr(
            text,
            local_dict={"x": x},
            transformations=_SYMPY_TRANSFORMS,
        )

        try:
            singular = solveset(1 / expr, x, domain=S.Reals)
            if singular == S.EmptySet:
                domain_desc = "all real numbers"
            else:
                domain_desc = f"all real numbers except {singular}"
        except Exception:
            domain_desc = "all real numbers"

        from graph1 import make_interpreter
        x_vals = np.linspace(-10, 10, 2000)
        y_vals = []
        aeval = make_interpreter()
        for xv in x_vals:
            aeval.symtable['x'] = xv
            yv = aeval(text)
            if aeval.error or yv is None:
                aeval.error = []
                continue
            if isinstance(yv, (int, float)) and yv == yv:  # excludes nan
                y_vals.append(yv)

        if y_vals:
            rmin = round(min(y_vals), 2)
            rmax = round(max(y_vals), 2)
            range_desc = (
                f"approximately {rmin} to {rmax} "
                f"on the interval negative ten to ten"
            )
        else:
            range_desc = "varies"

        return (
            f"The expression {text} has domain {domain_desc} "
            f"and range {range_desc}."
        )

    except Exception as exc:
        log.warning("nlpdes failed for %r: %s", text, exc)
        return f"The expression {text} — domain and range could not be determined."


if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    tests = [
        "sine x plus cosine x",
        "x squared plus two x plus one",
        "log of x",
        "square root of x",
        "sine x times cosine x divided by two",
        "x to the power of three minus x",
        "two x squared plus three x minus five",
        "sign x",        # speech-to-text mishearing of sin
        "x**2 + 1",      # already valid Python
    ]
    print("=" * 60)
    for t in tests:
        expr = nlp(t)
        desc = nlpdes(expr)
        print(f"  Input : {t!r}")
        print(f"  Expr  : {expr!r}")
        print(f"  Desc  : {desc!r}")
        print()
