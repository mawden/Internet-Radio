# Internet Radio Player v1.5.4

## Overview
A comprehensive Internet Radio Player application built with Python and Tkinter, featuring professional streaming capabilities with advanced recording functionality. Designed for rock music enthusiasts with pre-loaded stations including Planet Rock, Absolute Classic Rock, and more.

## Features

### Core Functionality
- **Stream Multiple Stations**: Pre-loaded with 8 popular rock and variety stations
- **High-Quality Streaming**: VLC-powered playback for reliable streaming
- **Professional GUI**: 600x500 pixel interface optimized to prevent taskbar overlap
- **Volume Control**: Smooth volume adjustment with real-time display

### Recording Features
- **MP3 Recording**: High-quality MP3 recording using FFmpeg
- **Automatic File Management**: Recordings saved to dedicated RadioRecordings folder
- **Smart Filename Generation**: Timestamps and station names automatically included
- **Recording Status Display**: Real-time recording indicator
- **Fallback Options**: Urllib backup if FFmpeg unavailable

### Advanced Features
- **Station Manager**: Add, edit, and delete custom stations
- **Audio Equalizer**: Multiple presets (Rock, Pop, Classical, Bass Boost, Flat)
- **Automatic Reconnection**: Monitors connection and reconnects if dropped
- **Track Logging**: Records all played tracks and recordings
- **Recording Scheduler**: Schedule recordings for future implementation
- **System Tray Integration**: Ready for system tray functionality

### User Interface
- **Large "Now Playing" Display**: 14pt font for easy viewing
- **Scrollable Station List**: Organized alphabetically with search capability
- **Menu Bar Interface**: File, Audio, and Help menus for space optimization
- **Color-Coded Buttons**: Intuitive play (green), stop (red), record (red) buttons
- **Status Bar**: Real-time status updates at bottom of window

## Pre-loaded Stations

1. **Planet Rock** - Classic and modern rock
2. **Absolute Classic Rock** - Greatest classic rock hits
3. **Kerrang! Radio** - Rock and alternative
4. **Radio Paradise - Main Mix** - Eclectic commercial-free
5. **Radio Paradise - Mellow Mix** - Smooth relaxing mix
6. **Radio Paradise - Rock Mix** - Rock-focused mix
7. **Nordic Lodge Copenhagen** - International variety
8. **1.FM Classic Rock** - 24/7 classic rock

## Installation

### Prerequisites
- Python 3.7 or higher
- VLC media player
- FFmpeg (for recording functionality)

### Required Python Packages
```bash
pip install python-vlc
```

### FFmpeg Installation

**Windows:**
1. Download from https://ffmpeg.org/download.html
2. Extract to C:\ffmpeg
3. Add C:\ffmpeg\bin to system PATH

**macOS:**
```bash
brew install ffmpeg
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get update
sudo apt-get install ffmpeg
```

## Usage

### Starting the Application
```bash
python internet_radio_player_v1.5.4.py
```

### Playing a Station
1. Select a station from the list
2. Click "▶ Play" button or double-click the station
3. Adjust volume using the slider

### Recording
1. Start playing a station
2. Click "⬤ Record" button
3. Recording saves automatically to RadioRecordings folder
4. Click "⬛ Stop Rec" to end recording

### Adding Custom Stations
1. Go to File → Station Manager
2. Enter station name and stream URL
3. Click "Add Station"
4. Station appears in main list

### Finding Stream URLs
Search online for: `[station name] stream URL mp3`
Example: "BBC Radio 1 stream URL mp3"

## Troubleshooting

### Playback Issues
**Problem**: Station won't play
**Solutions**:
- Check internet connection
- Verify station is online (try in web browser)
- Check firewall settings
- Try another station to test functionality

### Recording Issues
**Problem**: Recording creates zero-byte or corrupt files
**Solutions**:
- Verify FFmpeg is installed: `ffmpeg -version`
- Check disk space in recordings folder
- Ensure write permissions to RadioRecordings folder
- Try recording a different station
- Restart application

**Problem**: "FFmpeg Not Found" error
**Solutions**:
- Install FFmpeg (see Installation section)
- Verify FFmpeg is in system PATH
- Restart terminal/application after installation

### Connection Issues
**Problem**: Stream keeps disconnecting
**Solutions**:
- Check network stability
- Try stations with lower bitrate
- Automatic reconnection will attempt to restore connection
- Some stations have temporary outages

### Audio Quality
**Problem**: Poor audio quality or distortion
**Solutions**:
- Use equalizer presets (Audio → Equalizer)
- Adjust volume to prevent clipping
- Some streams have fixed quality
- Try different station with higher bitrate

## File Structure

```
RadioRecordings/               # Recordings folder (auto-created)
  ├── PlanetRock_20241230_143022.mp3
  └── AbsoluteClassicRock_20241230_150033.mp3

~/.radio_stations.json         # Saved custom stations
internet_radio_player_v1.5.4.py  # Main application
```

## Technical Details

### Recording Engine
- Uses FFmpeg for MP3 encoding
- Maximum recording duration: 1 hour per session
- Automatic file naming with timestamp
- Thread-based recording to prevent UI blocking
- Graceful termination on stop

### Connection Monitoring
- Checks connection every 5 seconds
- Automatic reconnection on stream loss
- Status updates in real-time
- No user intervention required

### Data Persistence
- Stations saved in JSON format
- Automatic loading on startup
- Track logging for all recordings
- Configuration stored in user home directory

## Keyboard Shortcuts
- **Double-click station**: Play selected station
- **Alt+F4** or Window Close: Safe exit with recording check

## Version History

### v1.5.4 (Current)
- Enhanced recording engine with improved error handling
- Optimized GUI layout (600x500 pixels)
- Improved "Now Playing" display with larger font
- Refined menu structure for better space utilization
- Updated troubleshooting documentation
- Better thread management for recordings

### v1.5.1
- Fixed critical recording issues (zero-byte file corruption)
- Complete rewrite of recording engine
- Added recordings subfolder structure
- Implemented FFmpeg-based recording
- Added comprehensive track logging

### v1.5.0
- Added Recording Scheduler interface
- Implemented System Tray integration framework
- Enhanced Station Manager
- Added audio equalizer with presets

### v1.0.0
- Initial release
- Basic streaming functionality
- VLC media player integration
- Pre-loaded stations

## Known Limitations

1. Recording duration limited to 1 hour per session
2. No metadata extraction from streams (ID3 tags)
3. Scheduler not yet fully implemented
4. System tray integration framework ready but not active
5. Some streams may require specific authentication

## Future Enhancements

- Full recording scheduler implementation
- Active system tray integration
- Metadata display and logging
- Playlist creation and management
- Sleep timer
- Visualization/spectrum analyzer
- Mobile companion app
- Cloud sync for stations

## Support

For issues, questions, or feature requests:
1. Check troubleshooting guide in Help menu
2. Verify FFmpeg installation
3. Test with multiple stations
4. Check application logs
5. Review version history for known issues

## License

This application is provided as-is for personal use. Rock on! 🎸

## Credits

- **VLC Media Player**: VideoLAN organization
- **FFmpeg**: FFmpeg team
- **Python**: Python Software Foundation
- **Station Sources**: Various radio stations and streaming services

---

**Enjoy your music!** 🎵
