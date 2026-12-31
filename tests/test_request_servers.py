"""Plays the SquadCalc side of the "Servers" request. Close the overlay first (same port), then run:
python tests/test_request_servers.py"""
import asyncio
import json
import queue
import sys
import threading
import time
from pathlib import Path
import websockets

sys.path.append(str(Path(__file__).parent.parent / "src"))
import server
from gui import squadcalc_url

SAG = {"id": "23793898", "name": "[SAG] Squad Allstars Germany #1"}
ANSWER = {"lastFocus": 2, "selected": SAG, "favorites": [SAG]}
OTHER_TAB = {"lastFocus": 1, "selected": None, "favorites": [SAG]}
coordinates = []


class FakeWindow:
    """Stands in for the overlay window, so the test needs no GUI"""
    window = type("Window", (), {"destroy": staticmethod(lambda: None)})

    def __init__(self, settings):
        pass

    def update_coordinates(self, text):
        coordinates.append(text)


def run_directly(function, *args):
    future = server.Future()
    future.set_result(function(*args))
    return future


def request():
    answers = queue.Queue()
    server.request_servers(answers.put)
    return answers.get(timeout=5)


async def squadcalc(answer, connected, stop):
    async with websockets.connect("ws://127.0.0.1:12346", origin="https://squadcalc.app") as ws:
        assert await ws.recv() == "Open"
        connected.set()
        while not stop.is_set():
            try:
                message = await asyncio.wait_for(ws.recv(), 0.1)
            except asyncio.TimeoutError:
                continue
            if message == "Servers" and answer:
                await ws.send(answer)
                await ws.send("1076 | 262.1°")


def request_from(*tab_answers):
    """Connects one tab per answer, in this order, and returns what the overlay gets"""
    stop, tabs = threading.Event(), []
    for answer in tab_answers:
        connected = threading.Event()
        tabs.append(threading.Thread(target=lambda *args: asyncio.run(squadcalc(*args)), args=(answer, connected, stop)))
        tabs[-1].start()
        assert connected.wait(5)
        time.sleep(0.2)
    try:
        return request()
    finally:
        time.sleep(0.2)
        stop.set()
        for tab in tabs:
            tab.join()
        time.sleep(0.2)


server.CoordinateWindow = FakeWindow
server.run_in_gui = run_directly
threading.Thread(target=server.start_server_loop, args=("coordinates", {}), daemon=True).start()
time.sleep(0.5)

assert request() is None, "not connected"
assert request_from(json.dumps(ANSWER)) == ANSWER
assert coordinates == ["1076 | 262.1°"], "the answer must not be displayed as coordinates"
assert request_from(None) is None, "SquadCalc without this feature"
assert request_from("{broken") is None, "malformed answer"
for tabs in ((ANSWER, OTHER_TAB), (OTHER_TAB, ANSWER)):
    assert request_from(*map(json.dumps, tabs)) == ANSWER, "the tab used last wins"
assert request_from(json.dumps(ANSWER), None) == ANSWER, "one tab doesn't answer"
assert request() is None, "disconnected again"

assert squadcalc_url(None) == "https://squadcalc.app/"
assert squadcalc_url(SAG) == "https://squadcalc.app/?server=23793898"
print("OK")
