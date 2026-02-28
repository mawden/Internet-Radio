# Symon's Internet Radio Player v4.0.0

A modern, feature-rich desktop application for streaming and recording internet radio stations.

![Version](https://img.shields.io/badge/version-4.0.0-blue)
![Python](https://img.shields.io/badge/python-3.7+-green)

## 🎵 Features

- **Stream Radio** - High-quality streaming with VLC
- **Record Streams** - MP3 recording with FFmpeg (128kbps)
- **Schedule** - Automated recording and playback
- **Alarm Clock** - Gradual volume wake-up
- **Library** - Organize and play recordings
- **Track Logging** - Automatic track capture
- **Favorites** - Quick station access
- **Metadata** - Real-time artist/track display

## 📋 Requirements

- Python 3.7+
- VLC Media Player
- FFmpeg
- python-vlc package
- mutagen package (optional)

## 🔧 Installation

**Install System Dependencies:**

Windows: Download VLC and FFmpeg  
macOS: `brew install vlc ffmpeg`  
Linux: `sudo apt-get install vlc ffmpeg`

**Install Python Packages:**
```bash
pip install python-vlc mutagen
```

**Run:**
```bash
python main.py
```

## 🎯 Quick Start

**Play:** Select station → Click Play  
**Record:** Play station → Click Record  
**Schedule:** Schedule tab → Add Schedule  
**Library:** Library tab → View recordings

## ⌨️ Shortcuts

`Space` Play/Pause | `Ctrl+S` Stop | `Ctrl+R` Record  
`F1` Help | `F5` Refresh | `Ctrl+Q` Quit

## 📁 Built-in Stations

- Planet Rock
- Absolute Classic Rock
- Absolute Radio 90s
- Radio Paradise (3 mixes)
- KEXP 90.3 FM

## 🔍 Troubleshooting

**No Sound:** Check volume, verify VLC installed  
**Recording Fails:** Ensure FFmpeg installed and in PATH  
**Schedule Fails:** Check time, verify station name

See F1 Help for detailed troubleshooting.

## 📂 Files

`Recordings/` - Your recordings  
`stations.json` - Station list  
`schedules.json` - Schedules

---

**Enjoy your radio!** 🎵
