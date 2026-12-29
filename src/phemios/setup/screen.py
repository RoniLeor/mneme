"""Show pages on a full screen, below the living night sea."""

from collections.abc import Callable
from time import monotonic

from prompt_toolkit.application import Application
from prompt_toolkit.data_structures import Size
from prompt_toolkit.key_binding import KeyBindings, KeyPressEvent
from prompt_toolkit.layout import HSplit, Layout, Window

from .animation import HOLD, RELEASE, picture
from .page import Done, Drawing, Key, Line, Page, count_rows
from .sky import HEIGHT, WIDTH
from .style import color_depth, is_plain
from .window import build_window

PICTURE_ROWS: int = HEIGHT // 2
REFRESH_SECONDS: float = 0.1
# The picture moves more slowly than in the first animation.
PICTURE_SECONDS: float = 16
BACKGROUND: str = "bg:#0b1020 fg:#dfe5f0"


class Screen[T]:
    """Run pages until one returns an answer. Ctrl-C raises KeyboardInterrupt."""

    def __init__(self, page: Page[T]) -> None:
        """Prepare the first page."""
        self.page: Page[T] = page
        self.start: float = monotonic()
        self.drawing: Drawing = Drawing(body=[], footer=[])
        self.sea: list[Line] = []
        self.app: Application[T] = Application(
            layout=Layout(
                HSplit(
                    [
                        build_window(lambda: self.sea, fixed=True),
                        build_window(lambda: self.drawing.body, focus=lambda: self.drawing.focus),
                        build_window(lambda: self.drawing.footer, fixed=True),
                        Window(),
                    ],
                    style=BACKGROUND,
                )
            ),
            key_bindings=self._bindings(),
            full_screen=True,
            color_depth=color_depth(),
            refresh_interval=None if is_plain() else REFRESH_SECONDS,
            before_render=lambda _: self._guard(self._draw),
            after_render=lambda _: self._send(RELEASE),
        )
        self.app.ttimeoutlen = 0.05

    def run(self) -> T:
        """Return the answer. The normal screen comes back also after an error."""
        return self.app.run()

    def _draw(self) -> None:
        """Prepare one frame. Without enough space, the text is more important than the picture."""
        size: Size = self.app.output.get_size()
        seconds: float = 0 if is_plain() else monotonic() - self.start
        self.drawing = self.page.draw(size, seconds=seconds)
        rows: int = count_rows(self.drawing.body + self.drawing.footer, columns=size.columns)
        fits: bool = size.columns >= WIDTH and size.rows >= rows + PICTURE_ROWS
        self.sea = picture(1 + seconds / PICTURE_SECONDS) if fits and not is_plain() else []
        self._send(HOLD)

    def _press(self, key: Key) -> None:
        """Give a key to the page."""
        match self.page.press(key):
            case Done(value):
                self.app.exit(result=value)
            case page:
                self.page = page

    def _bindings(self) -> KeyBindings:
        """Connect the keys. An outside interrupt has the same effect as Ctrl-C."""
        bindings: KeyBindings = KeyBindings()

        def connect(key: Key) -> None:
            @bindings.add(key)
            def _(_event: KeyPressEvent) -> None:
                self._guard(lambda: self._press(key))

        for key in Key:
            connect(key)

        @bindings.add("c-c")
        @bindings.add("<sigint>")
        def _(event: KeyPressEvent) -> None:
            event.app.exit(exception=KeyboardInterrupt())

        return bindings

    def _guard(self, step: Callable[[], None]) -> None:
        """Close the screen on an error. The library would keep it open and wait for a key."""
        try:
            step()
        except Exception as error:
            if not self.app.is_done:
                self.app.exit(exception=error)

    def _send(self, code: str) -> None:
        """Send a terminal code that the library does not know."""
        if not is_plain():
            self.app.output.write_raw(code)
            if code == RELEASE:
                self.app.output.flush()
