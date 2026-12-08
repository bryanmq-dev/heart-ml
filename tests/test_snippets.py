"""El sitio no puede mentir sobre el código: cada fragmento de la fase 2 se compara con train.py (o se ejecuta)."""
import re
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
TRAIN = (ROOT / "train.py").read_text(encoding="utf-8").splitlines()


class Figuras(HTMLParser):
    """Recoge, por cada <figure class="code">, el rótulo (span.src) y el <code> con sus atributos."""

    def __init__(self):
        super().__init__()
        self.figs, self._en = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "figure" and "code" in (a.get("class") or "").split():
            self.figs.append({"rotulo": "", "texto": "", "attrs": {}})
        elif tag == "span" and a.get("class") == "src" and self.figs:
            self._en = "rotulo"
        elif tag == "code" and "data-source" in a and self.figs:
            self.figs[-1]["attrs"] = a
            self._en = "texto"

    def handle_endtag(self, tag):
        if tag in ("span", "code"):
            self._en = None

    def handle_data(self, data):  # convert_charrefs: ya viene sin entidades HTML
        if self._en:
            self.figs[-1][self._en] += data


def figuras():
    p = Figuras()
    p.feed((ROOT / "static" / "index.html").read_text(encoding="utf-8"))
    return p.figs


def trozos(texto):
    """Líneas separadas por «…» → lista de trozos contiguos."""
    out, cur = [], []
    for l in texto.splitlines():
        if l.strip() == "…":
            out.append(cur); cur = []
        elif l.strip():
            cur.append(l.rstrip())
    out.append(cur)
    return [t for t in out if t]


def ubicar(trozo):
    """Número de línea (1-based) donde el trozo aparece contiguo en train.py, ignorando solo la sangría común."""
    sang = len(trozo[0]) - len(trozo[0].lstrip())
    for i in range(len(TRAIN) - len(trozo) + 1):
        pad = len(TRAIN[i]) - len(TRAIN[i].lstrip()) - sang
        if pad >= 0 and all(TRAIN[i + j].rstrip()[pad:] == t and not TRAIN[i + j][:pad].strip() for j, t in enumerate(trozo)):
            return i + 1, i + len(trozo)
    return None


def rotulo_esperado(rangos):
    n = sum(b - a + 1 for a, b in rangos)
    txt = ", ".join(f"{a}–{b}" if b > a else str(a) for a, b in rangos)
    return f"train.py · {'líneas' if n > 1 else 'línea'} {txt}"


TRAIN_FIGS = [f for f in figuras() if f["attrs"].get("data-source") == "train.py"]
PANDAS_FIGS = [f for f in figuras() if f["attrs"].get("data-source") == "pandas"]


def test_hay_fragmentos():
    assert len(TRAIN_FIGS) >= 5 and len(PANDAS_FIGS) >= 3


@pytest.mark.parametrize("fig", TRAIN_FIGS, ids=lambda f: f["rotulo"])
def test_fragmento_literal_en_train_py(fig):
    rangos = []
    for t in trozos(fig["texto"]):
        r = ubicar(t)
        assert r, f"no aparece literalmente en train.py: {t}"
        rangos.append(r)
    assert fig["rotulo"] == rotulo_esperado(rangos)
    assert fig["attrs"]["data-lines"] == ",".join(f"{a}-{b}" if b > a else str(a) for a, b in rangos)


@pytest.mark.parametrize("fig", PANDAS_FIGS, ids=lambda f: f["texto"].splitlines()[1])
def test_verificacion_pandas_da_el_valor_mostrado(fig, monkeypatch):
    monkeypatch.chdir(ROOT)
    ns = {"pd": pd}
    assert fig["rotulo"] == "verificación (pandas)"
    for l in fig["texto"].splitlines():
        if "# →" in l:
            expr, esperado = l.split("# →")
            assert str(eval(expr, ns)) == esperado.strip(), l
        elif l.strip():
            exec(l, ns)
