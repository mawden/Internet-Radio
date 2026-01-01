# Internet Radio Player v1.5.4
## Installation & Quick Start Guide

---

## Table of Contents
1. [System Requirements](#system-requirements)
2. [Installation Steps](#installation-steps)
3. [Quick Start](#quick-start)
4. [Common Issues](#common-issues)
5. [First-Time Setup](#first-time-setup)

---

## System Requirements

### Minimum Requirements
- **Operating System**: Windows 10+, macOS 10.13+, or Linux (Ubuntu 18.04+)
- **Python**: Version 3.7 or higher
- **RAM**: 512 MB available
- **Disk Space**: 100 MB for application + space for recordings
- **Internet**: Broadband connection (1 Mbps minimum)

### Recommended Requirements
- **Python**: Version 3.9 or higher
- **RAM**: 1 GB available
- **Disk Space**: 5 GB for recordings
- **Internet**: 5 Mbps or higher for best quality

### Required Software
1. **Python 3.7+** - Programming language runtime
2. **VLC Media Player** - Audio backend
3. **FFmpeg** - Recording functionality (optional but recommended)

---

## Installation Steps

### Step 1: Install Python

#### Windows
1. Download Python from https://www.python.org/downloads/
2. Run installer
3. ✅ CHECK "Add Python to PATH"
4. Click "Install Now"
5. Verify installation:
   ```cmd
   python --version
   ```

#### macOS
```bash
# Using Homebrew (recommended)
brew install python3

# Verify
python3 --version
```

#### Linux (Ubuntu/Debian)
```bash
sudo apt-get update
sudo apt-get install python3 python3-pip
python3 --version
```

### Step 2: Install VLC Media Player

#### Windows
1. Download from https://www.videolan.org/vlc/
2. Run installer with default settings
3. VLC will be detected automatically

#### macOS
```bash
brew install --cask vlc
```

#### Linux
```bash
sudo apt-get install vlc
```

### Step 3: Install Python VLC Library

Open terminal/command prompt:

```bash
pip install python-vlc
```

Or if using Python 3 specifically:

```bash
pip3 install python-vlc
```

### Step 4: Install FFmpeg (Required for Recording)

#### Windows
**Method 1: Direct Download**
1. Go to https://ffmpeg.org/download.html
2. Click "Windows" → Download build
3. Extract ZIP to `C:\ffmpeg`
4. Add to PATH:
   - Open "Environment Variables"
   - Edit "Path" under System Variables
   - Add: `C:\ffmpeg\bin`
   - Click OK
5. Restart terminal/command prompt
6. Verify:
   ```cmd
   ffmpeg -version
   ```

**Method 2: Using Chocolatey**
```cmd
choco install ffmpeg
```

#### macOS
```bash
brew install ffmpeg
ffmpeg -version
```

#### Linux
```bash
sudo apt-get install ffmpeg
ffmpeg -version
```

### Step 5: Download Radio Player

1. Download `internet_radio_player_v1.5.4.py`
2. Save to your desired location (e.g., `Documents/RadioPlayer/`)

### Step 6: Verify Installation

Run this test command:
```bash
python internet_radio_player_v1.5.4.py
```

If the application opens, installation is successful! ✅

---

## Quick Start

### Starting the Application

#### Windows
```cmd
cd path\to\radio\player
python internet_radio_player_v1.5.4.py
```

#### macOS/Linux
```bash
cd path/to/radio/player
python3 internet_radio_player_v1.5.4.py
```

### First Play (30 Seconds to Music!)

1. **Launch Application** ✅
2. **Select Station**: Click "Planet Rock" in the list
3. **Click Play**: Press the green "▶ Play" button
4. **Adjust Volume**: Use slider (starts at 70%)
5. **Enjoy!** 🎵

### Recording Your First Stream

1. **Start Playing**: Select and play any station
2. **Click Record**: Press red "⬤ Record" button
3. **Recording Status**: Button changes to "⬛ Stop Rec"
4. **Stop Recording**: Click "⬛ Stop Rec" button
5. **Find Recording**: 
   - Go to File → Open Recordings Folder
   - Or navigate to `~/RadioRecordings/`

---

## Common Issues

### Issue 1: "No module named 'vlc'"

**Problem**: Python-VLC not installed

**Solution**:
```bash
pip install python-vlc
# or
pip3 install python-vlc
```

### Issue 2: "FFmpeg Not Found"

**Problem**: FFmpeg not installed or not in PATH

**Solution**:
1. Install FFmpeg (see Step 4 above)
2. Restart terminal/application
3. Verify: `ffmpeg -version`
4. If still failing, check PATH settings

### Issue 3: Application Won't Start

**Problem**: Missing dependencies or Python version issue

**Solution**:
```bash
# Check Python version
python --version  # Should be 3.7+

# Reinstall VLC library
pip uninstall python-vlc
pip install python-vlc

# Try running with python3 explicitly
python3 internet_radio_player_v1.5.4.py
```

### Issue 4: No Audio Playing

**Problem**: VLC not properly installed or audio device issue

**Solution**:
1. Verify VLC is installed
2. Test VLC directly with a media file
3. Check system audio settings
4. Restart application
5. Try different station

### Issue 5: Recording Creates Empty Files

**Problem**: FFmpeg not working properly or permissions issue

**Solution**:
1. Verify FFmpeg: `ffmpeg -version`
2. Check disk space
3. Check permissions on RadioRecordings folder
4. Try recording to different location
5. Reinstall FFmpeg

### Issue 6: Station Won't Connect

**Problem**: Network, firewall, or station offline

**Solution**:
1. Check internet connection
2. Try different station
3. Check firewall settings
4. Some stations may be temporarily offline
5. Wait and retry (automatic reconnection enabled)

---

## First-Time Setup

### Recommended Configuration

1. **Test Playback**
   - Play Planet Rock to verify basic functionality
   - Adjust volume to comfortable level
   - Let play for 1-2 minutes to test stability

2. **Test Recording**
   - Record 30 seconds of any station
   - Stop recording
   - Check RadioRecordings folder
   - Verify file plays correctly

3. **Customize Stations**
   - Go to File → Station Manager
   - Add your favorite stations
   - Find stream URLs online (search "[station] stream URL mp3")

4. **Configure Audio**
   - Go to Audio → Equalizer
   - Try different presets
   - Choose favorite (Rock recommended for rock stations)

5. **Explore Features**
   - Browse Help → Troubleshooting
   - Read Help → About for feature list
   - Familiarize with menu options

### Performance Optimization

1. **For Best Audio Quality**
   - Use stations with 192 kbps or higher
   - Enable Rock or Flat equalizer preset
   - Keep volume below 85% to prevent distortion

2. **For Stable Connection**
   - Use wired internet if possible
   - Close bandwidth-heavy applications
   - Automatic reconnection handles temporary drops

3. **For Recording**
   - Ensure 1 GB free disk space minimum
   - Don't run multiple recordings simultaneously
   - Stop recording before closing application

---

## Creating Desktop Shortcut

### Windows
1. Right-click `internet_radio_player_v1.5.4.py`
2. Create Shortcut
3. Right-click shortcut → Properties
4. In Target, add `python` before path:
   ```
   python "C:\path\to\internet_radio_player_v1.5.4.py"
   ```
5. Change icon if desired
6. Move shortcut to Desktop

### macOS
1. Create file: `RadioPlayer.command`
2. Contents:
   ```bash
   #!/bin/bash
   cd /path/to/radio/player
   python3 internet_radio_player_v1.5.4.py
   ```
3. Make executable: `chmod +x RadioPlayer.command`
4. Double-click to run

### Linux
1. Create file: `RadioPlayer.desktop`
2. Contents:
   ```
   [Desktop Entry]
   Type=Application
   Name=Radio Player
   Exec=python3 /path/to/internet_radio_player_v1.5.4.py
   Icon=audio-headphones
   Terminal=false
   ```
3. Make executable: `chmod +x RadioPlayer.desktop`

---

## Upgrading from Previous Version

### From v1.5.x
1. Stop old version
2. Replace Python file with v1.5.4
3. Restart application
4. Stations automatically preserved

### From v1.4.x or earlier
1. Backup `.radio_stations.json` from home directory
2. Install v1.5.4
3. Stations will be preserved automatically

---

## Uninstallation

1. Delete application file: `internet_radio_player_v1.5.4.py`
2. Optional: Delete recordings: `~/RadioRecordings/`
3. Optional: Delete stations: `~/.radio_stations.json`
4. Optional: Uninstall Python VLC: `pip uninstall python-vlc`

---

## Getting Help

### Resources
1. **Troubleshooting Guide**: Help → Troubleshooting in app
2. **About Dialog**: Help → About for version info
3. **README**: Full documentation
4. **Changelog**: Version history and changes

### Support Checklist
Before seeking help, verify:
- [ ] Python 3.7+ installed
- [ ] VLC installed
- [ ] python-vlc library installed
- [ ] FFmpeg installed (for recording)
- [ ] Internet connection active
- [ ] Tried multiple stations
- [ ] Checked troubleshooting guide

---

## Next Steps

Now that you're set up:

1. **Explore Stations**: Try all 8 pre-loaded stations
2. **Add Favorites**: Use Station Manager to add custom stations
3. **Record**: Capture your favorite shows or music
4. **Customize**: Adjust equalizer and volume to your taste
5. **Enjoy**: Rock on! 🎸

---

**Installation Support**: Check troubleshooting guide in Help menu  
**Version**: 1.5.4  
**Last Updated**: December 30, 2024

Happy listening! 🎵
