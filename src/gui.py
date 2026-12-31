import ctypes
import tkinter as tk
from tkinter import font, simpledialog, messagebox
import webbrowser
import keyboard
import requests
from functools import lru_cache
from urllib.parse import quote
from PIL import Image, ImageDraw, ImageTk
from config import VERSION, save_config, get_icon_path, is_map_configured

BG, CARD, CONTROL, HOVER = "#121212", "#1d1d1d", "#2e2e2e", "#3b3b3b"
TEXT, MUTED = "#f2f2f2", "#9a9a9a"
ACCENT, ACCENT_HOVER = "#ffc400", "#ffd84d"  # same yellow as the capture icon
FONT, FONT_BOLD = "Segoe UI", "Segoe UI Semibold"

SETUP_STEPS = (
    "In SquadCalc, open Settings > Mortars and tick \"Squad Mortar Overlay connector\".",
    "Click Allow when the browser asks to access apps on this device.",
    "Click Minimap region, then drag a box over Squad's CapsLock map and press Enter.",
)
USAGE_HINT = "In game, open the CapsLock map and press the hotkey. Avoid zooming fully in or out."

class MapCoordinateSelector:
    def __init__(self):
        self.root = tk.Tk()
        self.root.attributes('-alpha', 0.3)
        self.root.attributes('-topmost', True)
        self.root.attributes('-fullscreen', True)
        
        # Create transparent canvas
        self.canvas = tk.Canvas(self.root, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        # Variables to store coordinates
        self.start_x = None
        self.start_y = None
        self.current_rect = None
        
        # Bind mouse events
        self.canvas.bind('<Button-1>', self.start_selection)
        self.canvas.bind('<B1-Motion>', self.update_selection)
        self.canvas.bind('<ButtonRelease-1>', self.end_selection)
        
        # Add instructions label
        instructions = ("Click and drag to select the map area.\n"
                       "Press Enter to confirm or Escape to cancel.")
        self.label = tk.Label(self.root, text=instructions, 
                            bg='black', fg='white', pady=10)
        self.label.place(relx=0.5, rely=0.1, anchor='center')
        
        # Bind keyboard events
        self.root.bind('<Return>', self.confirm_selection)
        self.root.bind('<Escape>', self.cancel_selection)
        
        self.coordinates = None

    def start_selection(self, event):
        self.start_x = event.x
        self.start_y = event.y
        if self.current_rect:
            self.canvas.delete(self.current_rect)
        self.current_rect = self.canvas.create_rectangle(
            event.x, event.y, event.x, event.y,
            outline='red', width=2
        )

    def update_selection(self, event):
        if self.current_rect:
            self.canvas.coords(
                self.current_rect,
                self.start_x, self.start_y,
                event.x, event.y
            )

    def end_selection(self, event):
        if self.current_rect:
            coords = self.canvas.coords(self.current_rect)
            if abs(coords[2] - coords[0]) < 50 or abs(coords[3] - coords[1]) < 50:
                self.coordinates = None
                self.label.config(text="Too small. Click and drag a box over the whole map area.")
                return
            self.coordinates = {
                "left": int(min(coords[0], coords[2])),
                "top": int(min(coords[1], coords[3])),
                "right": int(max(coords[0], coords[2])),
                "bottom": int(max(coords[1], coords[3]))
            }

    def confirm_selection(self, event=None):
        if self.coordinates:
            save_config("map_coordinates", self.coordinates)
            self.root.quit()
            self.root.destroy()

    def cancel_selection(self, event=None):
        self.coordinates = None
        self.root.quit()
        self.root.destroy()

    def get_coordinates(self):
        self.root.mainloop()
        return self.coordinates

def version_tuple(version):
    return tuple(int(part) for part in version.split("."))

def check_version():
    api_url = "https://api.github.com/repos/Devil4ngle/SquadMortarOverlay/releases/latest"
    try:
        response = requests.get(api_url, timeout=5)
        response.raise_for_status()
        latest_version = response.json()["tag_name"].lstrip("v")

        if version_tuple(latest_version) <= version_tuple(VERSION):
            messagebox.showinfo("Up to Date", "The application is up to date.")
        else:
            messagebox.showinfo(
                "Update available",
                f"Latest version: {latest_version}. Download the latest version."
            )
            webbrowser.open("https://github.com/Devil4ngle/SquadMortarOverlay/releases")
    except Exception as e:
        messagebox.showerror(
            "Error",
            f"An error occurred while checking for updates: {str(e)}"
        )

def squadcalc_url(server):
    return "https://squadcalc.app/" + (f"?server={quote(server['id'])}" if server else "")

class SettingsCallbacks:
    def __init__(self, settings, update_gui):
        self.settings = settings
        self.update_gui = update_gui
        self.countdown_window = None

    def ask_font_size(self):
        font_size = simpledialog.askinteger("Input", "Enter the Font Size:", minvalue=6, maxvalue=100)
        if font_size:
            self.settings["font_size"] = font_size
            save_config("font_size", font_size)
            from server import update_all_windows
            update_all_windows(self.settings)
            self.update_gui()

    def ask_hotkey(self):
        new_hotkey = simpledialog.askstring("Input", "Enter the hotkey (one key, for example F8):")
        if new_hotkey:
            try:
                new_hotkey = keyboard.normalize_name(new_hotkey.strip())
                if len(new_hotkey) > 1:
                    keyboard.key_to_scan_codes(new_hotkey)  # raises ValueError for unknown names
            except ValueError:
                messagebox.showerror("Hotkey", f"'{new_hotkey}' is not a single key. Combinations like ctrl+m don't work.")
                return
            self.settings["hotkey"] = new_hotkey
            save_config("hotkey", new_hotkey)
            self.update_gui()

    def ask_coordinates(self):
        new_x = simpledialog.askinteger("Input", "Enter Coordinates X:")
        if new_x is None:
            return
        new_y = simpledialog.askinteger("Input", "Enter Coordinates Y:")
        if new_y is not None:
            self.settings["coordinates_x"] = new_x
            self.settings["coordinates_y"] = new_y
            save_config("coordinates_x", new_x)
            save_config("coordinates_y", new_y)
            from server import update_all_windows
            update_all_windows(self.settings)
            self.update_gui()

    def toggle_coordinate_window(self):
        new_state = not self.settings["coordinates_visible"]
        self.settings["coordinates_visible"] = new_state
        save_config("coordinates_visible", new_state)
        from server import update_all_windows
        update_all_windows(self.settings)
        self.update_gui()
    
    def toggle_quality(self):
        new_state = not self.settings["high_quality"]
        self.settings["high_quality"] = new_state
        save_config("high_quality", new_state)
        self.update_gui()

    def choose_server(self, button):
        from server import request_servers
        button.config(state=tk.DISABLED)  # until SquadCalc has answered
        request_servers(lambda servers: self.show_server_menu(button, servers))

    def show_server_menu(self, button, servers):
        button.config(state=tk.NORMAL)
        menu = tk.Menu(button, tearoff=0, bg=CARD, fg=TEXT, activebackground=HOVER, activeforeground=TEXT)

        def add(label, server):
            menu.add_command(label=label, command=lambda: self.set_server(server))

        if servers is None:
            menu.add_command(label="No answer from SquadCalc. Is it open and connected?", state=tk.DISABLED)
        else:
            if servers["selected"]:
                add(f"Selected now: {servers['selected']['name']}", servers["selected"])
            else:
                menu.add_command(label="No server selected in SquadCalc", state=tk.DISABLED)
            if servers["favorites"]:
                menu.add_separator()
            for favorite in servers["favorites"]:
                add(f"\u2605 {favorite['name']}", favorite)
        menu.add_separator()
        add("Open without a server", None)
        menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())

    def set_server(self, server):
        self.settings["server"] = server
        save_config("server", server)
        self.update_gui()

    def select_map_area(self):
        if self.countdown_window and self.countdown_window.winfo_exists():
            return
        countdown_window = self.countdown_window = tk.Toplevel()
        countdown_window.title("Countdown")
        countdown_window.geometry("200x100")
        countdown_window.attributes('-topmost', True)
        
        label = tk.Label(countdown_window, text="Starting in: 3", font=("Arial", 20))
        label.pack(expand=True)
        
        def update_countdown(count):
            if not countdown_window.winfo_exists():  # closed by the user
                return
            if count > 0:
                label.config(text=f"Starting in: {count}")
                countdown_window.after(1000, update_countdown, count - 1)
            else:
                countdown_window.destroy()
                selector = MapCoordinateSelector()
                new_coordinates = selector.get_coordinates()
                if new_coordinates:
                    messagebox.showinfo(
                        "Success",
                        "Map coordinates have been updated."
                    )
                    self.update_gui()
        
        update_countdown(3)

def use_dark_title_bar(root):
    """Windows 10 20H1+ only; older versions keep the default title bar"""
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
    except Exception:
        pass

@lru_cache(maxsize=None)
def rounded(width, height, radius, color, bg, knob=None):
    """Anti-aliased rounded rectangle; knob ("left"/"right") turns it into a switch"""
    k = 4
    image = Image.new("RGB", (width * k, height * k), bg)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width * k - 1, height * k - 1), radius * k, fill=color)
    if knob:
        gap = height * k // 7
        size = height * k - 2 * gap
        x = gap if knob == "left" else width * k - gap - size
        draw.ellipse((x, gap, x + size, gap + size), fill=BG if color in (ACCENT, ACCENT_HOVER) else TEXT)
    return ImageTk.PhotoImage(image.resize((width, height), Image.LANCZOS))

def image_button(parent, command, **options):
    bg = parent["bg"]
    return tk.Button(
        parent, command=command, compound="center", bg=bg, activebackground=bg,
        fg=TEXT, activeforeground=TEXT, relief=tk.FLAT, bd=0, padx=0, pady=0,
        highlightthickness=0, cursor="hand2", **options
    )

def paint(button, width, height, radius, color, hover, knob=None):
    """Sets the button background, including its hover state"""
    normal, hovered = (rounded(width, height, radius, c, button["bg"], knob) for c in (color, hover))
    fg = BG if color == ACCENT else TEXT
    button.config(image=normal, fg=fg, activeforeground=fg)
    button.bind("<Enter>", lambda _: button.config(image=hovered))
    button.bind("<Leave>", lambda _: button.config(image=normal))

def shorten(text, text_font, width):
    """A button grows with its text, which would widen the whole window"""
    while text_font.measure(text) > width:
        text = text[:-2] + "\u2026"
    return text

def create_gui(settings):
    root = tk.Tk()
    root.title(f"Squad Mortar Overlay {VERSION}")
    root.resizable(width=False, height=False)
    root.iconbitmap(get_icon_path())
    use_dark_title_bar(root)

    scale = root.winfo_fpixels("1i") / 96
    def px(size):
        return round(size * scale)

    root.configure(bg=BG, padx=px(12), pady=px(12))

    def card(column, width):
        frame = tk.Frame(root, bg=CARD, width=px(width), height=px(212))
        # Its own widget: a Label holding the content itself would paint over it when redrawn
        tk.Label(frame, bd=0, image=rounded(px(width), px(212), px(10), CARD, BG)).place(x=0, y=0)
        frame.grid(row=0, column=column, padx=(px(10) if column else 0, 0))
        frame.grid_propagate(False)
        frame.columnconfigure(1, weight=1)
        return frame

    # Settings card: one row per setting, caption left and control right
    options = card(0, 300)
    options.rowconfigure((0, 7), minsize=px(7))
    controls = {}

    def update_gui_elements():
        hint.config(text=USAGE_HINT, fg=MUTED)
        server_name = settings["server"]["name"] if settings["server"] else "none"
        server.config(text=shorten(f"Server: {server_name}", font.Font(font=server["font"]), px(142)))
        for name in ("coordinates_visible", "high_quality"):
            on = settings[name]
            paint(controls[name], px(40), px(22), px(11), ACCENT if on else CONTROL,
                  ACCENT_HOVER if on else HOVER, "right" if on else "left")

        map_set = is_map_configured()
        for name, value, highlight in (
            ("font_size", f"{settings['font_size']} px", False),
            ("position", f"{settings['coordinates_x']}, {settings['coordinates_y']}", False),
            ("hotkey", settings["hotkey"], False),
            ("map_region", "Change" if map_set else "Not set", not map_set),
        ):
            controls[name].config(text=value)
            paint(controls[name], px(92), px(26), px(6), ACCENT if highlight else CONTROL,
                  ACCENT_HOVER if highlight else HOVER)

    callbacks = SettingsCallbacks(settings, update_gui_elements)
    for row, (name, caption, command) in enumerate((
        ("coordinates_visible", "Show overlay", callbacks.toggle_coordinate_window),
        ("high_quality", "High quality (slower)", callbacks.toggle_quality),
        ("font_size", "Text size", callbacks.ask_font_size),
        ("position", "Overlay position", callbacks.ask_coordinates),
        ("hotkey", "Screenshot hotkey", callbacks.ask_hotkey),
        ("map_region", "Minimap region", callbacks.select_map_area),
    ), 1):
        options.rowconfigure(row, weight=1, uniform="rows")
        tk.Label(options, text=caption, bg=CARD, fg=TEXT, font=(FONT, 10)).grid(
            row=row, column=0, sticky="w", padx=(px(16), 0))
        controls[name] = image_button(options, command, font=(FONT, 10))
        controls[name].grid(row=row, column=1, sticky="e", padx=(0, px(16)))

    # Setup card
    setup = card(1, 320)
    tk.Label(setup, text="First-time setup", bg=CARD, fg=ACCENT, font=(FONT_BOLD, 11)).grid(
        row=0, column=0, columnspan=2, sticky="w", padx=px(16), pady=(px(10), px(2)))
    for row, step in enumerate(SETUP_STEPS, 1):
        tk.Label(setup, text=row, bg=CARD, fg=ACCENT, font=(FONT_BOLD, 8), bd=0, compound="center",
                 image=rounded(px(18), px(18), px(9), CONTROL, CARD)).grid(
            row=row, column=0, sticky="n", padx=(px(16), px(8)), pady=(px(4), 0))
        tk.Label(setup, text=step, bg=CARD, fg=TEXT, font=(FONT, 9), justify=tk.LEFT,
                 wraplength=px(262)).grid(row=row, column=1, sticky="w", pady=px(2))
    hint = tk.Label(setup, text=USAGE_HINT, bg=CARD, fg=MUTED, font=(FONT, 9), justify=tk.LEFT,
                    wraplength=px(286))
    hint.grid(row=4, column=0, columnspan=2, sticky="w", padx=px(16), pady=(px(6), 0))

    # The hint doubles as the place where a failed screenshot is reported
    root.show_capture_result = lambda error: root.after(
        0, lambda: hint.config(text=error or USAGE_HINT, fg=ACCENT if error else MUTED))

    # Links
    links = tk.Frame(root, bg=BG)
    links.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(px(10), 0))
    squadcalc = image_button(links, lambda: webbrowser.open(squadcalc_url(settings["server"])),
                             text="Open SquadCalc", font=(FONT_BOLD, 10))
    paint(squadcalc, px(140), px(30), px(6), ACCENT, ACCENT_HOVER)
    squadcalc.pack(side=tk.RIGHT)
    server = image_button(links, lambda: callbacks.choose_server(server), font=(FONT, 10))
    paint(server, px(158), px(30), px(6), CONTROL, HOVER)
    server.pack(side=tk.RIGHT, padx=(0, px(8)))
    for text, width, command in (
        ("GitHub", 76, lambda: webbrowser.open("https://github.com/Devil4ngle/SquadMortarOverlay")),
        ("Discord", 76, lambda: webbrowser.open("https://discord.gg/ghrksNETNA")),
        ("Check for updates", 136, check_version),
    ):
        link = image_button(links, command, text=text, font=(FONT, 10))
        paint(link, px(width), px(30), px(6), CONTROL, HOVER)
        link.pack(side=tk.LEFT, padx=(0, px(8)))

    update_gui_elements()
    return root
