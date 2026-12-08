"""Bridge runner: engine + Bluetooth peripheral + optional OpenBikeControl server on one loop.

`BridgeRunner` is what the shells use. `run()` blocks (command line); `start_thread()` runs the
loop in a background thread for Qt/tray programs, which then only call the thread-safe methods.
"""

from __future__ import annotations

import asyncio
import logging
import socket
import threading
from concurrent.futures import Future
from pathlib import Path
from typing import Callable

from . import __version__
from .announce import Announcer, default_announcer
from .ble import Peripheral, PeripheralError, default_peripheral
from .companion import CompanionLink
from .config import Config
from .engine import Engine, Event
from .obc import ObcServer
from .steering import SteeringServer
from .protocol import Command, State, encode_command, encode_haptic
from .sinks import KeySink, default_sink

log = logging.getLogger(__name__)

POLL = 1.0


class BridgeRunner:
    def __init__(self, config: Config | None = None, config_path: Path | None = None,
                 sink: KeySink | None = None, announcer: Announcer | None = None,
                 peripheral_factory: Callable[..., Peripheral] | None = None,
                 token_provider: Callable[[], str | None] | None = None,
                 steering_loopback: bool = False) -> None:
        self.config_path = config_path
        self.config = config or Config.load(config_path)
        self._sink = sink
        self._announcer = announcer
        self._peripheral_factory = peripheral_factory or default_peripheral
        self.engine: Engine | None = None
        self.peripheral: Peripheral | None = None
        self.obc: ObcServer | None = None
        self.companion: CompanionLink | None = None
        self.steering: SteeringServer | None = None
        self.token_provider = token_provider   # blocking; Zwift access token for the Companion link
        # announce the Sterzo on 127.0.0.1 (Zwift on this computer, e.g. next to Tretlager's bridge)
        self.steering_loopback = steering_loopback
        self.loop: asyncio.AbstractEventLoop | None = None
        self.thread: threading.Thread | None = None
        self.error = ""                   # last fatal error, for the user interface
        self.running = False
        self._stop: asyncio.Event | None = None
        self.on_event: list[Callable[[Event], None]] = []
        self.on_state: list[Callable[[State], None]] = []
        self.on_status: list[Callable[[], None]] = []   # running/error/watch changes
        self.handlers: dict[int, Callable[[int], bool]] = {}   # see Engine.handlers; set before start

    # --- Lifecycle on the loop ---

    async def _main(self) -> None:
        self._stop = asyncio.Event()
        sink = self._sink or default_sink()
        self.engine = Engine(sink, self.config)
        self.engine.handlers.update(self.handlers)
        self.engine.listeners += [lambda ev: [cb(ev) for cb in self.on_event]]
        self.engine.state_listeners += [lambda s: [cb(s) for cb in self.on_state]]
        info = f"Wristpilot {__version__} · {socket.gethostname()}".encode()
        self.peripheral = self._peripheral_factory(self.engine.handle_write, info, adapter=self.config.adapter)
        try:
            await self.peripheral.start()
            await self._apply_obc()
            await self._apply_companion()
            await self._apply_steering()
            self.running, self.error = True, ""
            self._changed()
            watch = False
            while not self._stop.is_set():
                msg = await self.engine.poll_state()
                if msg:
                    await self.peripheral.notify(msg)
                msg = self.engine.poll_game()   # turn choices expire after a while
                if msg:
                    await self.peripheral.notify(msg)
                if watch != self.engine.watch_connected:
                    watch = self.engine.watch_connected
                    log.info("watch %s", "connected" if watch else "gone")
                    self._changed()
                try:
                    await asyncio.wait_for(self._stop.wait(), POLL)
                except asyncio.TimeoutError:
                    pass
        except PeripheralError as e:
            self.error = str(e)
            log.error("Bluetooth: %s", e)
        finally:
            self.running = False
            if self.obc:
                await self.obc.stop()
                self.obc = None
            if self.companion:
                await self.companion.stop()
                self.companion = None
            if self.steering:
                await self.steering.stop()
                self.steering = None
            await self.peripheral.stop()
            self.engine.close()
            sink.close()
            self._changed()

    async def _apply_obc(self) -> None:
        want = self.config.obc
        if want and not self.obc:
            self.obc = ObcServer(self.config.obc_port, announcer=self._announcer or default_announcer(),
                                 on_haptic=self._haptic)
            self.obc.watch_connected = lambda: bool(self.engine and self.engine.watch_connected)
            try:
                await self.obc.start()
            except OSError as e:
                log.warning("OBC: port %d: %s", self.config.obc_port, e)
                self.obc = None
        elif not want and self.obc:
            await self.obc.stop()
            self.obc = None
        if self.engine:
            self.engine.obc = self.obc

    async def _apply_companion(self) -> None:
        want = self.config.companion and self.token_provider is not None
        if want and not self.companion:
            capture = Path(self.config.companion_capture).expanduser() if self.config.companion_capture else None
            self.companion = CompanionLink(self.token_provider, self.config.companion_port,
                                           on_change=self._game_changed, capture=capture)
            try:
                await self.companion.start()
            except OSError as e:
                log.warning("Companion: %s", e)
                self.companion = None
        elif not want and self.companion:
            await self.companion.stop()
            self.companion = None
        if self.engine:
            self.engine.companion = self.companion
            self._game_changed()

    async def _apply_steering(self) -> None:
        want = self.config.steering
        if want and not self.steering:
            # own announcer (one mDNS entry each); none when a test injected its own announcer
            self.steering = SteeringServer(self.config.steering_port,
                                           announcer=None if self._announcer
                                           else default_announcer(loopback=self.steering_loopback),
                                           angle=self.config.steering_angle,
                                           duration=self.config.steering_time)
            try:
                await self.steering.start()
            except OSError as e:
                log.warning("steering: port %d: %s", self.config.steering_port, e)
                self.steering = None
        elif not want and self.steering:
            await self.steering.stop()
            self.steering = None
        elif self.steering:
            self.steering.angle = self.config.steering_angle
            self.steering.duration = self.config.steering_time
        if self.engine:
            self.engine.steering = self.steering

    def _game_changed(self) -> None:
        """Push the game state to the watch at once (junctions do not wait for the next poll)."""
        if self.loop and self.engine and self.peripheral:
            msg = self.engine.poll_game()
            if msg:
                self.loop.create_task(self.peripheral.notify(msg))
        self._changed()

    def _haptic(self, pattern: int) -> None:
        if self.peripheral and self.loop:
            self.loop.create_task(self.peripheral.notify(encode_haptic(pattern)))

    def _changed(self) -> None:
        for cb in self.on_status:
            cb()

    # --- Blocking and threaded use ---

    def run(self) -> None:
        asyncio.run(self._run_loop())

    async def _run_loop(self) -> None:
        self.loop = asyncio.get_running_loop()
        await self._main()

    def start_thread(self) -> None:
        if self.thread and self.thread.is_alive():
            return
        self.thread = threading.Thread(target=self.run, name="wristpilot-bridge", daemon=True)
        self.thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        # After a fatal start error (e.g. no Bluetooth) the loop has already finished and is closed.
        if self.loop and self._stop and not self.loop.is_closed():
            try:
                self.loop.call_soon_threadsafe(self._stop.set)
            except RuntimeError:
                pass
        if self.thread and self.thread is not threading.current_thread():
            self.thread.join(timeout)
        self.thread = None

    def _submit(self, coro) -> Future | None:
        if not self.loop or not self.running:
            coro.close()
            return None
        return asyncio.run_coroutine_threadsafe(coro, self.loop)

    def update_config(self, **changes) -> None:
        """Change settings from any thread; saved immediately."""
        for k, v in changes.items():
            setattr(self.config, k, v)
        self.config.save(self.config_path)
        self._submit(self._apply_obc())
        self._submit(self._apply_companion())
        self._submit(self._apply_steering())
        self._changed()

    def set_steering_loopback(self, on: bool) -> Future | None:
        """Switch the Sterzo announcement between 127.0.0.1 and the LAN addresses from any thread,
        e.g. when Tretlager's bridge changes between "this computer" and "also in the network".
        A running Sterzo is announced again; Zwift reconnects to it."""
        if on == self.steering_loopback:
            return None
        self.steering_loopback = on
        return self._submit(self._reannounce_steering())

    async def _reannounce_steering(self) -> None:
        if self.steering:
            await self.steering.stop()
            self.steering = None
        await self._apply_steering()
        self._changed()

    def send_chat(self, text: str) -> Future | None:
        """Send a chat message to the riders nearby over the Companion link (Future of bool)."""
        if not self.companion:
            return None
        return self._submit(self.companion.chat(text))

    @property
    def chat_ready(self) -> bool:
        return bool(self.companion and self.companion.linked)

    def test_action(self, action: int, value: int = 1) -> Future | None:
        """Run an action as if the watch had sent it ("Test actions" in the shells)."""
        return self._submit(self.engine.handle_write(encode_command(Command(0, action, value))))

    @property
    def watch_connected(self) -> bool:
        return bool(self.engine and self.engine.watch_connected)

    @property
    def zwift_state(self) -> State:
        """Last state seen by the loop (window checks must stay on the loop thread)."""
        return (self.engine._last_state if self.engine else None) or State(0)
