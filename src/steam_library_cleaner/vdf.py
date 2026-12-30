"""Small, tolerant parser for Valve's text KeyValues format (VDF / ACF).

The parser never raises on malformed input: it returns whatever structure it
could recover (possibly an empty dict). Use :func:`parse_with_status` when you
need to know whether the input was well formed.
"""

_ESCAPES = {"n": "\n", "t": "\t", "\\": "\\", '"': '"', "r": "\r", "0": "\0"}

_OPEN = object()
_CLOSE = object()


def _tokenize(text):
    """Yield string tokens plus the _OPEN/_CLOSE markers.

    Yields (token, quoted). Raises ValueError for unterminated quotes.
    """
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n\ufeff\x00":
            i += 1
        elif c == "/" and text.startswith("//", i):
            j = i
            while j < n and text[j] not in "\r\n":
                j += 1
            i = j
        elif c == "{":
            yield _OPEN, False
            i += 1
        elif c == "}":
            yield _CLOSE, False
            i += 1
        elif c == '"':
            i += 1
            buf = []
            closed = False
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    nxt = text[i + 1]
                    buf.append(_ESCAPES.get(nxt, "\\" + nxt))
                    i += 2
                elif c == '"':
                    closed = True
                    i += 1
                    break
                else:
                    buf.append(c)
                    i += 1
            if not closed:
                raise ValueError("unterminated quoted string")
            yield "".join(buf), True
        else:
            j = i
            while j < n and text[j] not in ' \t\r\n{}"':
                j += 1
            yield text[i:j], False
            i = j


def parse_with_status(text):
    """Parse VDF text. Returns (dict, ok). Never raises."""
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    if not isinstance(text, str):
        return {}, False
    root = {}
    stack = [root]
    pending_key = None
    ok = True
    try:
        for tok, quoted in _tokenize(text):
            cur = stack[-1]
            if tok is _OPEN:
                if pending_key is None:
                    ok = False
                    continue
                child = {}
                cur[pending_key] = child
                stack.append(child)
                pending_key = None
            elif tok is _CLOSE:
                if pending_key is not None:
                    ok = False
                    pending_key = None
                if len(stack) > 1:
                    stack.pop()
                else:
                    ok = False
            elif pending_key is None:
                pending_key = tok
            else:
                cur[pending_key] = tok
                pending_key = None
        if len(stack) > 1 or pending_key is not None:
            ok = False
    except Exception:  # defensive: never leak
        ok = False
    return root, ok


def parse(text):
    """Parse VDF text into nested dicts; tolerant, never raises."""
    return parse_with_status(text)[0]


def get_ci(d, key, default=None):
    """Case-insensitive dict lookup (Steam keys are case-insensitive)."""
    if not isinstance(d, dict):
        return default
    if key in d:
        return d[key]
    low = key.lower()
    for k, v in d.items():
        if isinstance(k, str) and k.lower() == low:
            return v
    return default


def load_file(path, max_bytes=4 * 1024 * 1024):
    """Read and parse a VDF file. Returns (dict, ok). Never raises."""
    try:
        with open(path, "rb") as fh:
            data = fh.read(max_bytes + 1)
    except (OSError, ValueError):
        return {}, False
    if len(data) > max_bytes:
        return {}, False
    return parse_with_status(data)
