Panasonic SC-PMX802 for Home Assistant

🇷🇺 Русская документация (README_RU.md)
Custom Home Assistant integration for full local control of the Panasonic SC-PMX802 micro Hi-Fi system (and compatible Panasonic StreamSDK / AllJoyn models) without cloud dependencies.
The integration combines Panasonic's proprietary local AllJoyn HTTP bridge (panaext:set/alljoyn) with Home Assistant's built-in DLNA Digital Media Renderer into a unified media player entity and audio control suite.

Features

• Power & Input Selection (media_player): Power ON/Standby control and switching across all 9 inputs (CD, USB, Bluetooth, FM, DAB+, PC, Optical, Network, AUX).
• Playback Transport Control:
	• Direct transport commands (Play/Pause, Stop, Next, Previous) on physical inputs (CD, USB, Bluetooth, DAB+) via proprietary SetControl actions.
	• Cycling through saved FM presets using Next / Previous buttons in FM mode.
	• Volume control, Mute, metadata/album art, and audio streaming via the linked dlna_dmr entity.
• Scheduled Maximum Volume Limit: Optional night-mode protection (e.g. 23:00 – 09:00, max level 12 on the PMX-802 scale / 24% in HA) that prevents accidental volume spikes both from the Home Assistant UI slider and from the physical remote or smartphone Cast.
• 30 FM Presets Configuration (Options Flow):
	• Customize labels for all 30 FM tuner memory slots directly from the UI.
	• One-click Frequency Import: Automatically reads stored frequencies (1..30) from the PMX-802 memory via GetFolderMusicInfo.
	• Auto-RDS Naming: Automatically appends station names from RDS broadcasts upon first listen.
	• Two-way synchronization with the physical remote when switching FM stations.
• Favorites (select — Favorites Fav 1–9): Trigger stored favorite slots (SetFavPlay) with automatic station title fetching (GetFavListInfo + favoritesList).
• Sound & DSP Controls:
	• Equalizer presets (FLAT, HEAVY, SOFT, CLEAR, VOCAL, MANUAL).
	• Two-way Bass and Treble tone sliders (-4..+4).
	• Switches for D.Bass, Surround, High-Res Re-Master, and Dimmer (display brightness).

Installation & Setup


Prerequisites

1. Assign a static IP address (DHCP reservation) to your Panasonic SC-PMX802 on your router.
2. Enable Network Standby on the stereo system (SETUP → Network Standby → ON) so it remains reachable over the network when turned off.

Step 1. Install via HACS

1. Open HACS → Integrations → three dots (top right) → Custom repositories.
2. Add https://github.com/Yurkbob/hass-panasonic-pmx802 with category Integration.
3. Download Panasonic SC-PMX802 and restart Home Assistant.

Step 2. Configure Entities

1. First, set up the built-in DLNA Digital Media Renderer integration for your Panasonic SC-PMX802 (required for volume control and network media metadata).
2. Go to Settings → Devices & Services → Add Integration → Panasonic SC-PMX802.
3. Enter the device's static IP address and select the linked DLNA Media Player entity.

Step 3. Import FM Presets & Configure Options

1. Open Settings → Devices & Services → Panasonic SC-PMX802 → Configure.
2. Enable Fetch FM frequencies from PMX-802 memory and click Submit to populate your stored frequencies (1..30), configure night volume limits if desired, and click Submit again to save.
