# Squad Mortar Overlay

<a href="https://github.com/Devil4ngle/SquadMortarOverlay/blob/master/LICENSE.md"><img src="https://img.shields.io/github/license/Naereen/StrapDown.js.svg" alt="LICENSE"></a>

[![Watch the video](https://img.youtube.com/vi/DTWZH9Qxk6E/hqdefault.jpg)](https://www.youtube.com/watch?v=DTWZH9Qxk6E)
## Features
![image](https://github.com/Devil4ngle/SquadMortarOverlay/assets/101042789/34f153d2-f65e-4a15-89bc-21046b297dad)

## How to make it run?
1. Go to [https://github.com/Devil4ngle/SquadMortarOverlay/releases](https://github.com/Devil4ngle/SquadMortarOverlay/releases).
2. Download `squadMortarOverlay.exe`.
3. Run `squadMortarOverlay.exe`.
   
![image](https://github.com/Devil4ngle/SquadMortarOverlay/assets/101042789/2debdd3f-e5a2-4f13-9a59-fb48c6bd3b72)

## Connect SquadCalc
The connector is off by default, so you need to turn it on once in your browser:
1. Open [SquadCalc](https://squadcalc.app/) and go to **Settings > Mortars**.
2. Under **Other**, tick **Squad Mortar Overlay connector**.
3. Click **Allow** when the browser asks to access other apps and services on this device. **It won't connect without this.** Older versions ask to connect to devices on your local network instead.

![Tick the connector in Settings > Mortars, then click Allow](docs/squadcalc-connector.png)

With `squadMortarOverlay.exe` running, the label next to the setting changes from "Connecting..." to "Connected".

Clicked Block by mistake? Click the icon to the left of the address bar, allow the permission again and reload the page.

## Set the minimap region
Do this once, and again if you change your resolution:
1. Open the CapsLock map in Squad.
2. In the app, click the button next to **Minimap region** and switch back to Squad. You have 3 seconds.
3. Drag a box over the whole map area and press **Enter** (**Escape** cancels).

This works with any screen size.

## How to use it
1. Pick the same map in SquadCalc as in your game.
2. Open the CapsLock map in Squad and press the hotkey (`!` by default).
3. You hear a shutter sound and see a yellow camera icon. A few seconds later your in-game map, with all its markers, is on SquadCalc.
4. Place your mortar and targets in SquadCalc. The elevation and bearing of each target show up on top of Squad, for example `1076 | 262.1°`.

The first screenshot on each map takes a little longer.

## Settings
![The app window](docs/app.png)

| Setting | What it does |
| --- | --- |
| **Show overlay** | Shows or hides the elevation and bearing on top of Squad. It stays hidden while there are no targets. |
| **High quality** | Sharper map on SquadCalc, but each screenshot takes longer. |
| **Text size** | Size of the overlay text. |
| **Overlay position** | Where the overlay text is on your screen, in pixels from the left and from the top. |
| **Screenshot hotkey** | The key that takes the screenshot. One key only, for example `F8`. Combinations like `ctrl+m` don't work. |
| **Minimap region** | The part of your screen that is captured. |
| **Server** | Which server **Open SquadCalc** starts with: the one selected in SquadCalc right now or one of your SquadCalc favorites. SquadCalc must be connected to choose one. |
| **Check for updates** | Tells you if there is a newer version. |

Settings are saved in the `config` folder, in the folder you start the app from.

## Something doesn't work?
| Problem | Fix |
| --- | --- |
| SquadCalc stays on "Connecting..." | Check that the app is running and that you clicked **Allow** in the browser. Brave is not supported. |
| "Could not match it to the SquadCalc map" | Check that SquadCalc is on the same map as your game, the CapsLock map is open and the minimap region is right. Try zooming in or out a bit. |
| "Set the minimap region first" | See [Set the minimap region](#set-the-minimap-region). |
| Error sound after the hotkey | The screenshot failed. The reason is shown in the app window, and SquadCalc keeps showing the previous screenshot. |
| "Already running" | The app is already open. Only one can run at a time. |
| The HD button on SquadCalc is disabled | HD maps don't work together with the overlay. |

Still stuck? Ask on the [Squadmortar Overlay Discord](https://discord.gg/Qc5y4satdz).

## Will this program get you banned?
No, this program won't get you banned. Here's why it's completely safe:

The program is just a transparent window that sits on top of your screen, similar to having a calculator window open. It never interacts with Squad in any way - it doesn't inject code, read memory, or send inputs/keystrokes to the game. 

Looking at the code:
- It only takes screenshots of what's already on your screen using pyautogui.screenshot() in image_layering.py [(look here)](https://github.com/Devil4ngle/SquadMortarOverlay/blob/main/src/image_layering.py) - no different than using Windows' built-in screenshot tools like PrintScreen or Snipping Tool

- Creates a transparent overlay window using standard Windows functionality (tkinter)

This program simply displays the same information that SquadCalc provides in a different format. According to the definition of cheating - "using a third party tool to gain an unfair advantage" - SquadCalc is technically cheating since it provides advantages through automated calculations. However, all players don't view it as such and it's widely accepted as a legitimate tool, and that's why this program is completely fine too.

## Credits
This project uses [SquadCalc](https://squadcalc.app/), created by [@sh4rkman](https://github.com/sh4rkman). 

The source code can be found at [SquadCalc GitHub](https://github.com/sh4rkman/SquadCalc).

Special thanks to  [@sh4rkman](https://github.com/sh4rkman) for not only creating the original SquadCalc but also for the help with  SquadCalc throughout the development of this project.

 ## Note
 - The frontend site of the project can be found on [SquadCalc->smcConnector.js](https://github.com/sh4rkman/SquadCalc/blob/master/src/js/smcConnector.js).
- Brave browser doesn't work with the Overlay


---

Buy Me a [Coffee](https://www.buymeacoffee.com/devil4ngle) :coffee: 
