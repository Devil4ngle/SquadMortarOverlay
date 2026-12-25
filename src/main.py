import socket
import tkinter as tk
from tkinter import messagebox
import server
from gui import create_gui
from config import load_config

def already_running():
    """The first instance keeps the port, so a second one could never connect"""
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", 12345))
        except OSError:
            return True
    return False

def main():
    if already_running():
        tk.Tk().withdraw()
        messagebox.showinfo("Squad Mortar Overlay", "Squad Mortar Overlay is already running.")
        return
    # Load configuration
    config = load_config()
    # The window must exist before a browser can connect: the servers open overlay windows on it
    root = create_gui(config)
    server.on_capture_result = root.show_capture_result
    # Start websocket servers in separate threads
    server.start_websocket_servers(config)
    root.mainloop()

if __name__ == "__main__":
    main()