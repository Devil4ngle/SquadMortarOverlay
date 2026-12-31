import asyncio
import json
from concurrent.futures import Future
import websockets
import threading
from websockets.server import serve
import tkinter as tk
from image_layering import capture_screenshot, overlay_images, get_cached_image
from feedback import play_shutter_sound, play_error_sound, CaptureNotification
import keyboard
from urllib.parse import urlsplit
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

# Set as soon as the hotkey is pressed, so keys pressed right after it can't hide it
hotkey_pressed = False
app_settings = {}

# Called with a message when a screenshot fails, and with None when one works. Set by main.py
on_capture_result = lambda error: None

def same_key(a, b):
    """Ignores case, so 'F8' matches 'f8' and letters still match with CapsLock on"""
    return bool(a and b) and keyboard.normalize_name(a).lower() == keyboard.normalize_name(b).lower()

async def reject_other_sites(path, headers):
    """Only SquadCalc (or a local copy of it) may connect"""
    host = urlsplit(headers.get("Origin", "")).hostname or ""
    if host in ("squadcalc.app", "localhost", "127.0.0.1") or host.endswith(".squadcalc.app"):
        return None
    return 403, [], b"Origin not allowed"

def capture_failed(message):
    play_error_sound()
    on_capture_result(message)

def on_key_press(event):
    global hotkey_pressed
    if same_key(event.name, app_settings.get("hotkey")):
        hotkey_pressed = True

keyboard.on_press(on_key_press)

class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/health':
            self.send_response(200)
            self.send_header('Content-type', 'text/plain')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(b"healthy")
        else:
            self.send_response(404)
            self.end_headers()
    
    def log_message(self, format, *args):
        pass

def start_health_server():
    # Threaded: browsers open spare connections, and one idle connection would block all others
    server = ThreadingHTTPServer(('localhost', 12347), HealthCheckHandler)
    server.serve_forever()

def run_in_gui(function, *args):
    """Runs function in the GUI thread. A window created from another thread can flash on
    screen before the code that hides it has run."""
    future = Future()
    def run():
        try:
            future.set_result(function(*args))
        except Exception as e:
            future.set_exception(e)
    tk._default_root.after(0, run)
    return future

class CoordinateWindow:
    def __init__(self, settings):
        self.window = tk.Toplevel()
        self.window.withdraw()
        self.settings = settings
        self.last_response = ""
        self.setup_window()
        
    def setup_window(self):
        self.window.overrideredirect(True)
        # Set geometry before other window attributes
        self.window.geometry(f"+{self.settings['coordinates_x']}+{self.settings['coordinates_y']}")
        self.window.lift()
        self.window.wm_attributes("-topmost", True)
        self.window.wm_attributes("-disabled", True)
        self.window.wm_attributes("-transparentcolor", "white")
        self.window.wm_attributes("-toolwindow", True)
        
        self.label = tk.Label(self.window, font=("Open Sans", self.settings["font_size"]))
        self.label.pack()
        
        # Stay hidden until there are coordinates to show
        self.update_display()
        
    def update_settings(self, settings):
        self.settings = settings
        self.label.config(font=("Open Sans", settings["font_size"]))
        self.window.geometry(f"+{settings['coordinates_x']}+{settings['coordinates_y']}")
        self.update_display()
        
    def update_display(self):
        if not self.settings['coordinates_visible'] or not self.last_response:
            self.window.withdraw()
        else:
            self.label.config(text=self.last_response)
            # Make sure window position is updated before showing
            self.window.geometry(f"+{self.settings['coordinates_x']}+{self.settings['coordinates_y']}")
            self.window.deiconify()
            self.window.lift()  # Ensure window stays on top
            
    def update_coordinates(self, response):
        self.last_response = response
        self.update_display()

# Global list to track all coordinate windows
coordinate_windows = []
# Open connections that send coordinates, one per SquadCalc tab, and the event loop they run in
coordinate_sockets = []
coordinate_loop = None
# Singleton toast that confirms a screenshot was taken (sound + on-screen text).
_capture_notifier = None

def register_coordinate_window(window):
    coordinate_windows.append(window)

def update_all_windows(settings):
    for window in coordinate_windows:
        window.update_settings(settings)

def notify_capture(settings):
    global _capture_notifier
    play_shutter_sound()
    try:
        if _capture_notifier is None:
            _capture_notifier = run_in_gui(CaptureNotification, settings).result(timeout=5)
        _capture_notifier.notify()
    except Exception:
        pass
async def handle_map(websocket, settings):
    try:
        await websocket.send("Open")
        global hotkey_pressed
        hotkey_pressed = False  # ignore presses from before connecting
        current_map_name = None
        
        while True:
            if hotkey_pressed:
                hotkey_pressed = False
                try:
                    zoomed_in_image = capture_screenshot()
                except Exception as e:
                    capture_failed(str(e))
                    continue
                notify_capture(settings) 
                
                await websocket.send("Map")
                new_map_name = await websocket.recv()
                image_data = None
                if new_map_name != current_map_name or get_cached_image(new_map_name) is None:
                    await websocket.send("MapData")
                    image_data = await websocket.recv()
                    current_map_name = new_map_name
                
                try:
                    modified_image_data = overlay_images(
                        image_data if image_data is not None else b"",
                        zoomed_in_image,
                        current_map_name,
                        "quality" if settings.get("high_quality") else "speed"
                    )
                except Exception:
                    capture_failed("Screenshot failed: could not match it to the SquadCalc map.")
                    hotkey_pressed = False
                    continue
                on_capture_result(None)
                await websocket.send(modified_image_data)
                hotkey_pressed = False  # ignore presses made while this one was being processed
                await asyncio.sleep(0.5)
            await asyncio.sleep(0.1)
    except websockets.exceptions.ConnectionClosed:
        pass
def request_servers(callback):
    """Asks SquadCalc for its selected server and favorites, and the tab used last wins. Calls
    callback in the GUI thread with {"selected": server or None, "favorites": [server, ...]},
    each server being {"id", "name"}, or with None if there is no answer. One request at a time."""
    sockets = list(coordinate_sockets)
    if not sockets:
        callback(None)
        return

    async def ask(websocket):
        websocket.servers_answer = asyncio.get_running_loop().create_future()
        await websocket.send("Servers")
        return json.loads(await asyncio.wait_for(websocket.servers_answer, 2))

    async def ask_all():
        # SquadCalc versions without this feature never answer: their timeout ends up in here too
        answers = await asyncio.gather(*map(ask, sockets), return_exceptions=True)
        answers = [answer for answer in answers if isinstance(answer, dict)]
        run_in_gui(callback, max(answers, key=lambda a: a.get("lastFocus", 0), default=None))
    asyncio.run_coroutine_threadsafe(ask_all(), coordinate_loop)

async def handle_coordinates(websocket, settings):
    coordinate_window = None
    try:
        await websocket.send("Open")
        coordinate_window = await asyncio.wrap_future(run_in_gui(CoordinateWindow, settings))
        register_coordinate_window(coordinate_window)
        websocket.servers_answer = None
        coordinate_sockets.append(websocket)
        
        while True:
            response = await websocket.recv()
            if response.startswith("{"):  # the answer to "Servers", coordinates never start like this
                if websocket.servers_answer and not websocket.servers_answer.done():
                    websocket.servers_answer.set_result(response)
                continue
            coordinate_window.update_coordinates(response)
            
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        if websocket in coordinate_sockets:
            coordinate_sockets.remove(websocket)
        if coordinate_window:
            coordinate_windows.remove(coordinate_window)
            run_in_gui(coordinate_window.window.destroy)

def start_server_loop(server_type, settings):
    async def start_map_server():
        async with serve(
            lambda ws: handle_map(ws, settings),
            "localhost",
            12345,
            max_size=10 * 1024 * 1024,
            process_request=reject_other_sites
        ):
            await asyncio.Future()

    async def start_coordinate_server():
        global coordinate_loop
        coordinate_loop = asyncio.get_running_loop()
        async with serve(
            lambda ws: handle_coordinates(ws, settings),
            "localhost",
            12346,
            process_request=reject_other_sites
        ):
            await asyncio.Future()

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    if server_type == "map":
        loop.run_until_complete(start_map_server())
    else:
        loop.run_until_complete(start_coordinate_server())

def start_websocket_servers(settings):
    """Starts websocket servers and health check server in separate threads"""
    global app_settings
    app_settings = settings
    # Start health check HTTP server
    health_thread = threading.Thread(target=start_health_server)
    health_thread.daemon = True
    health_thread.start()

    # Start WebSocket servers
    websocket_thread_map = threading.Thread(
        target=start_server_loop,
        args=("map", settings)
    )
    websocket_thread_map.daemon = True
    websocket_thread_map.start()

    websocket_thread_coordinates = threading.Thread(
        target=start_server_loop,
        args=("coordinates", settings)
    )
    websocket_thread_coordinates.daemon = True
    websocket_thread_coordinates.start()

    return (websocket_thread_map, websocket_thread_coordinates)