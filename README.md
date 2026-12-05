# SiruiLights

Win98-style Windows control panel for SIRUI T60X / C60X Bluetooth studio lights.

- `sirui_gui.py` — the window (tkinter)
- `sirui_link.py` — Bluetooth connection manager (bleak); picks a relay light automatically
- Every push to `main` builds `SiruiLights.exe` on GitHub Actions (see the **Releases** page, tag `latest`).
- `build_SiruiLights.bat` — build it locally instead, on any Windows PC.
