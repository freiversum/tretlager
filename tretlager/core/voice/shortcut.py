"""Global shortcut for the voice chat through the GlobalShortcuts portal (xdg-desktop-portal).

Works while Zwift has the focus, under Wayland and in the Flatpak. The desktop asks the user once
to confirm (Plasma: a dialog where the key can be changed); the binding is then kept by the
desktop. Runs its own asyncio loop with dbus-fast in a thread.
"""

from __future__ import annotations

import asyncio
import logging
import os
import secrets
import threading
from typing import Callable

log = logging.getLogger("tretlager.app")

PORTAL = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
IFACE = "org.freedesktop.portal.GlobalShortcuts"
REQUEST = "org.freedesktop.portal.Request"
SHORTCUT_ID = "voice-chat"
PREFERRED = "LOGO+space"
APP_ID = "de.linuxundich.Tretlager"


class GlobalShortcut:
    """`on_activated()` is called from the shortcut thread; `on_change()` when the state changed."""

    def __init__(self, description: str, on_activated: Callable[[], None],
                 on_change: Callable[[], None] = lambda: None) -> None:
        self.description = description
        self.on_activated = on_activated
        self.on_change = on_change
        self.trigger = ""       # what the desktop shows, e.g. "Meta+Space"
        self.error = ""
        self.active = False
        self._loop: asyncio.AbstractEventLoop | None = None
        self._stop: asyncio.Event | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=lambda: asyncio.run(self._main()), name="voice-shortcut", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._loop and self._stop and not self._loop.is_closed():
            try:
                self._loop.call_soon_threadsafe(self._stop.set)
            except RuntimeError:
                pass
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(3)
        self._thread = None

    async def _main(self) -> None:
        try:
            from dbus_fast import BusType, Message, MessageType, Variant
            from dbus_fast.aio import MessageBus
        except ImportError:
            self._fail("dbus-fast missing")
            return
        self._loop = asyncio.get_running_loop()
        self._stop = asyncio.Event()
        try:
            bus = await MessageBus(bus_type=BusType.SESSION).connect()
        except Exception as e:  # noqa: BLE001 - any connection problem ends the shortcut, not the app
            self._fail(f"session bus: {e}")
            return
        responses: dict[str, asyncio.Future] = {}
        session = ""

        def handler(msg) -> None:
            if msg.message_type != MessageType.SIGNAL:
                return
            if msg.interface == REQUEST and msg.member == "Response" and msg.path in responses:
                fut = responses.pop(msg.path)
                if not fut.done():
                    fut.set_result(msg.body)
            elif msg.interface == IFACE and msg.member == "Activated" and msg.body and msg.body[0] == session:
                if len(msg.body) > 1 and msg.body[1] == SHORTCUT_ID:
                    self.on_activated()
            elif msg.interface == IFACE and msg.member == "ShortcutsChanged" and msg.body and msg.body[0] == session:
                self._read_trigger(msg.body[1] if len(msg.body) > 1 else [])

        bus.add_message_handler(handler)

        async def call(member: str, signature: str, body: list, iface: str = IFACE, path: str = PORTAL_PATH):
            reply = await bus.call(Message(destination=PORTAL, path=path, interface=iface, member=member,
                                           signature=signature, body=body))
            if reply.message_type == MessageType.ERROR:
                raise RuntimeError(f"{member}: {reply.error_name} {reply.body}")
            return reply.body

        async def request(member: str, signature: str, body_fn) -> dict:
            token = "tretlager_" + secrets.token_hex(6)
            sender = bus.unique_name[1:].replace(".", "_")
            path = f"{PORTAL_PATH}/request/{sender}/{token}"
            fut = asyncio.get_running_loop().create_future()
            responses[path] = fut
            await bus.call(Message(destination="org.freedesktop.DBus", path="/org/freedesktop/DBus",
                                   interface="org.freedesktop.DBus", member="AddMatch", signature="s",
                                   body=[f"type='signal',interface='{REQUEST}',path='{path}'"]))
            await call(member, signature, body_fn(token))
            code, results = await asyncio.wait_for(fut, 300)   # the user may take a while in the dialog
            if code != 0:
                raise RuntimeError(f"{member}: {'cancelled' if code == 1 else 'failed'}")
            return results

        try:
            if not os.path.exists("/.flatpak-info"):
                try:   # host programs name themselves to the portal (newer xdg-desktop-portal)
                    await bus.call(Message(destination=PORTAL, path=PORTAL_PATH,
                                           interface="org.freedesktop.host.portal.Registry", member="Register",
                                           signature="sa{sv}", body=[APP_ID, {}]))
                except Exception:  # noqa: BLE001 - older portals have no registry
                    pass
            await bus.call(Message(destination="org.freedesktop.DBus", path="/org/freedesktop/DBus",
                                   interface="org.freedesktop.DBus", member="AddMatch", signature="s",
                                   body=[f"type='signal',interface='{IFACE}'"]))
            res = await request("CreateSession", "a{sv}", lambda t: [{
                "handle_token": Variant("s", t), "session_handle_token": Variant("s", "tretlager_voice")}])
            session = str(res["session_handle"].value)
            res = await request("BindShortcuts", "oa(sa{sv})sa{sv}", lambda t: [
                session, [[SHORTCUT_ID, {"description": Variant("s", self.description),
                                         "preferred_trigger": Variant("s", PREFERRED)}]],
                "", {"handle_token": Variant("s", t)}])
            self._read_trigger(res.get("shortcuts").value if "shortcuts" in res else [])
            self.active, self.error = True, ""
            log.info("Voice chat: shortcut bound (%s)", self.trigger or "no key yet")
            self.on_change()
            await self._stop.wait()
        except Exception as e:  # noqa: BLE001
            self._fail(str(e))
        finally:
            self.active = False
            bus.disconnect()
            self.on_change()

    def _read_trigger(self, shortcuts) -> None:
        for sid, props in shortcuts or []:
            if sid == SHORTCUT_ID:
                v = props.get("trigger_description")
                self.trigger = str(v.value if v is not None else "")
        self.on_change()

    def _fail(self, text: str) -> None:
        self.error = text
        log.warning("Voice chat: no global shortcut (%s)", text)
        self.on_change()
