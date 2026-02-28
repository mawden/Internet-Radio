# Installation Instructions - Symon's Internet Radio Player v4.0.0

## Quick Install

### 1. Extract Archive

**Windows:**
```cmd
# Right-click the .zip file → Extract All
# Or use 7-Zip, WinRAR, etc.
```

**macOS/Linux:**
```bash
# For .tar.gz
tar -xzf symons-radio-player-v4.0.0.tar.gz

# For .zip
unzip symons-radio-player-v4.0.0.zip
```

### 2. Install System Dependencies

**Windows:**
1. Install [VLC Media Player](https://www.videolan.org/vlc/)
2. Install [FFmpeg](https://ffmpeg.org/download.html)
3. Add FFmpeg to system PATH

**macOS:**
```bash
brew install vlc ffmpeg
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get update
sudo apt-get install vlc ffmpeg python3 python3-pip
```

### 3. Install Python Dependencies

```bash
cd symons-radio-player-v4.0.0
pip install -r requirements.txt
```

Or manually:
```bash
pip install python-vlc mutagen
```

### 4. Run Application

```bash
python main.py
```

## Directory Structure

After extraction, you should see:

```
symons-radio-player-v4.0.0/
├── main.py                    # Application entry point
├── requirements.txt           # Python dependencies
├── README.md                  # User guide
├── LICENSE                    # MIT License
│
├── docs/                      # Documentation
│   ├── MIGRATION_GUIDE.md
│   ├── DEVELOPER_GUIDE.md
│   ├── TESTING_CHECKLIST.md
│   ├── PROJECT_COMPLETION.md
│   └── FINAL_SUMMARY.md
│
├── src/                       # Source code
│   ├── core/                  # Core logic modules
│   ├── ui/                    # UI components
│   └── utils/                 # Utility modules
│
└── data/                      # Data directories
    ├── Recordings/            # (created on first run)
    ├── Library/               # (created on first run)
    ├── stations.json          # (created on first run)
    └── schedules.json         # (created on first run)
```

## Verify Installation

Run these commands to verify dependencies:

```bash
# Check Python version (3.7+ required)
python --version

# Check VLC
vlc --version

# Check FFmpeg
ffmpeg -version

# Check Python packages
pip show python-vlc
pip show mutagen
```

## First Run

1. Launch the application:
   ```bash
   python main.py
   ```

2. You should see:
   - Application window opens
   - 7 built-in stations available
   - All tabs accessible (Player, Library, Schedule, Stations, Log)
   - No errors in Log tab

3. Test basic functionality:
   - Select "Planet Rock" from dropdown
   - Click Play button
   - Verify audio plays
   - Check metadata displays

## Troubleshooting

### "ModuleNotFoundError: No module named 'vlc'"
```bash
pip install python-vlc
```

### "VLC not found" error
- Ensure VLC is installed
- Add VLC to system PATH
- Windows: Restart terminal after VLC installation

### "FFmpeg not found" error
- Ensure FFmpeg is installed
- Add FFmpeg to system PATH
- Test with: `ffmpeg -version`

### Application won't start
1. Check Python version: `python --version` (need 3.7+)
2. Check all dependencies installed
3. Run from terminal to see error messages
4. Check LOG tab for details

## Uninstallation

To remove the application:

1. Delete the extracted directory
2. Optionally keep your recordings from `data/Recordings/`
3. Python packages remain (shared with other apps)

## Upgrading from v3.4.4

See `docs/MIGRATION_GUIDE.md` for detailed upgrade instructions.

Quick summary:
1. Backup your v3.4.4 Recordings folder
2. Install v4.0.0 as above
3. Copy recordings to new `data/Recordings/` folder
4. Manually re-create stations and schedules

## Getting Help

- Press **F1** in the application for built-in help
- Read **README.md** for user guide
- Check **docs/TESTING_CHECKLIST.md** for features
- Review **LOG** tab in application for errors

## Support

For issues:
1. Check the troubleshooting section above
2. Verify all dependencies are installed correctly
3. Check application LOG tab for error messages
4. Ensure you're using Python 3.7 or higher

---

**Enjoy your internet radio experience!** 🎵
