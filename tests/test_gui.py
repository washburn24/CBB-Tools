import inspect

import pytest

gui = pytest.importorskip("atstools.gui")  # Needs tkinter, which some Python builds leave out


def _param(annotation, default=inspect.Parameter.empty):
    return inspect.Parameter("x", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=annotation, default=default)


def test_convert_value():
    assert gui.convert_value("3.5", _param(float)) == 3.5
    assert gui.convert_value("", _param(float, 90.0)) == 90.0
    assert gui.convert_value("[1, 2]", _param(list)) == [1, 2]
    with pytest.raises(ValueError):
        gui.convert_value("abc", _param(float))
    with pytest.raises(ValueError):
        gui.convert_value("", _param(str))


def test_every_registered_function_has_defaults_or_choices():
    for name, entry in gui.FUNCTIONS.items():
        for p in inspect.signature(entry["func"]).parameters.values():
            assert p.default is not inspect.Parameter.empty, f"{name}: {p.name} needs a default"
            if p.name in entry["choices"]:
                assert str(p.default) in entry["choices"][p.name], f"{name}: default {p.default} not in choices"


class _StubApp:
    """Just enough of the app for _worker: runs `after` callbacks immediately."""
    def __init__(self):
        self.output, self.finished = [], None

    def after(self, _delay, func, *args):
        func(*args)

    def append_output(self, text, tag=None):
        self.output.append((text, tag))

    def _finish(self, name, ok, elapsed):
        self.finished = ok


@pytest.mark.parametrize("error", [SystemExit(1), RuntimeError("boom"), ValueError("Error! bad input")])
def test_worker_always_finishes(error):
    """A failing analysis (even one calling exit()) must re-enable the Run button."""
    def analysis():
        raise error
    app = _StubApp()
    gui.CollegeBasketballApp._worker(app, "test", analysis, {})
    assert app.finished is False
    assert app.output and app.output[-1][1] == "error"
