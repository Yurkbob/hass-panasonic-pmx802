Panasonic SC-PMX802 for Home Assistant

🇷🇺 Русская документация (README_RU.md[https://github.com/Yurkbob/hass-panasonic-pmx802/blob/main/README_RU.md])
Custom Home Assistant integration for full local control of the Panasonic SC-PMX802 micro Hi-Fi system (and compatible Panasonic StreamSDK / AllJoyn models) without cloud dependencies.
It unites Panasonic's local AllJoyn HTTP bridge with Home Assistant's DLNA DMR and Google Cast entities in one unified player.

Key Features

• Unified Media Player: Controls power, all 9 inputs, physical transport (CD, USB, Bluetooth, DAB+), volume, and displays live track info and artwork from DLNA, Google Cast, and Airable internet radio.
• Smart Setup & Entity Auto-Discovery: Validates device reachability by IP and automatically detects linked dlna_dmr and cast entities during initial setup.
• Scheduled Volume Limit: Protects against accidental volume spikes during custom hours (e.g. 23:00–09:00, capped at 12/50 or 24%), catching both UI slider changes and physical remote/Cast adjustments.
• 30 FM Presets & Auto-RDS: Supports up to 30 tuner slots with one-click frequency import from device memory and automatic station naming from RDS broadcasts.
• Favorites & DSP Controls: Quick playback of Fav slots 1–9 with auto-fetched station titles, active source sensor, EQ modes, Bass/Treble sliders (-4..+4), and switches for D.Bass, Surround, High-Res Re-Master, and Dimmer.



Installation & Setup

Prerequisites
1. Assign a static IP address (DHCP reservation) to the stereo on your router.
2. Enable Network Standby on the unit (SETUP → Network Standby → ON) so it stays reachable when turned off.
Step 1. Install via HACS
1. Open HACS → Integrations → three dots (top right) → Custom repositories.
2. Add your repository URL with the Integration category, install it, and restart Home Assistant.
Step 2. Add & Configure
1. Make sure Home Assistant's built-in DLNA DMR (and optionally Google Cast) integration is added for your stereo.
2. Go to Settings → Devices & Services → Add Integration → Panasonic SC-PMX802.
3. Enter the stereo's IP address — the wizard will verify the connection and auto-detect your DLNA and Google Cast entities on the next step.
4. Open Configure on the integration card to import stored FM frequencies (1–30), enable Auto-RDS naming, or set a scheduled volume limit.
