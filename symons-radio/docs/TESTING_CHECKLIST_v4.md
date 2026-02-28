# Testing Checklist - v4.0.0

## Pre-Release Testing Guide

This document provides a comprehensive testing checklist to ensure all functionality works correctly.

## 🔧 Environment Setup

### Prerequisites Check
- [ ] Python 3.7+ installed: `python --version`
- [ ] VLC installed: Launch VLC separately
- [ ] FFmpeg installed: `ffmpeg -version`
- [ ] python-vlc installed: `pip show python-vlc`
- [ ] mutagen installed: `pip show mutagen`
- [ ] Clean test environment (no old data)

### Directory Check
- [ ] Recordings/ directory exists or can be created
- [ ] Library/ directory exists or can be created
- [ ] Write permissions for current directory

## ✅ Functional Testing

### 1. Application Launch
- [ ] Application starts without errors
- [ ] Window appears at correct size (600x500)
- [ ] All tabs are visible (Player, Library, Schedule, Stations, Log)
- [ ] No exceptions in Log tab
- [ ] Menu bar displays (File, View, Help)

### 2. Player Tab - Basic Playback

**Test Case: Play Built-in Station**
- [ ] Select "Planet Rock" from dropdown
- [ ] Click Play button
- [ ] Playback starts within 5 seconds
- [ ] Play button changes to "Pause"
- [ ] Status shows "Playing" in green
- [ ] Metadata displays (may take 10-15 seconds)
- [ ] Volume slider responds
- [ ] Volume percentage updates
- [ ] Click Stop button
- [ ] Playback stops
- [ ] Button resets to "Play"
- [ ] Status shows "Stopped" in gray

**Test Case: Volume Control**
- [ ] Start playing a station
- [ ] Move volume slider to 0%
- [ ] Audio mutes
- [ ] Move slider to 100%
- [ ] Audio at maximum
- [ ] Move slider to 50%
- [ ] Audio at medium volume
- [ ] Volume label updates correctly

**Test Case: Station Switching**
- [ ] Play "Planet Rock"
- [ ] Wait for audio to start
- [ ] Select "Absolute Classic Rock"
- [ ] Click Play
- [ ] Previous station stops
- [ ] New station starts playing
- [ ] Metadata updates to new station

**Test Case: Favorites**
- [ ] Favorites dropdown populated
- [ ] Select station from favorites
- [ ] Station loads in main dropdown
- [ ] Click Play
- [ ] Station plays correctly

### 3. Player Tab - Recording

**Test Case: Basic Recording**
- [ ] Play a station
- [ ] Click Record button
- [ ] Button changes to "Stop Recording"
- [ ] Status shows "Recording..." in red
- [ ] Wait 30 seconds
- [ ] Click Stop Recording
- [ ] Recording stops
- [ ] File appears in Recordings/ folder
- [ ] File has timestamp in name
- [ ] File is playable MP3

**Test Case: Recording with Metadata**
- [ ] Play station with metadata (Planet Rock)
- [ ] Wait for metadata to display
- [ ] Start recording
- [ ] Wait for track change
- [ ] Stop recording
- [ ] Check .txt file exists
- [ ] Check .txt file has track entries
- [ ] Check MP3 has ID3 tags

**Test Case: Recording Error Handling**
- [ ] Try recording without playing
- [ ] Error message should appear
- [ ] Recording should not start
- [ ] Try recording when already recording
- [ ] Warning message should appear
- [ ] Second recording should not start

### 4. Library Tab

**Test Case: Library Display**
- [ ] Switch to Library tab
- [ ] Recordings list populates
- [ ] File names display
- [ ] Track info displays (if tagged)
- [ ] Artist info displays (if tagged)
- [ ] File size displays
- [ ] Station displays
- [ ] Status shows count correctly

**Test Case: Play Recording**
- [ ] Select a recording
- [ ] Click Play button
- [ ] Recording plays (TODO: implement)
- [ ] Error handling if not implemented

**Test Case: Delete Recording**
- [ ] Select a recording
- [ ] Click Delete button
- [ ] Confirmation dialog appears
- [ ] Click Yes
- [ ] Recording removed from list
- [ ] File deleted from disk
- [ ] Count updates
- [ ] Click Cancel in another delete
- [ ] Recording not deleted

**Test Case: Refresh Library**
- [ ] Note current recording count
- [ ] Manually add MP3 to Recordings/
- [ ] Click Refresh button
- [ ] New recording appears
- [ ] Count updates

### 5. Schedule Tab

**Test Case: View Schedules**
- [ ] Switch to Schedule tab
- [ ] Empty list displays initially
- [ ] Status shows "0 schedules"
- [ ] Add button visible
- [ ] Edit button visible
- [ ] Delete button visible

**Test Case: Add Schedule (Manual)**
*Note: This requires dialog implementation*
- [ ] Click Add Schedule
- [ ] Dialog appears (if implemented)
- [ ] Fill in details
- [ ] Save schedule
- [ ] Schedule appears in list
- [ ] Status count updates

**Test Case: Delete Schedule**
- [ ] Create a schedule first
- [ ] Select schedule
- [ ] Click Delete button
- [ ] Confirmation appears
- [ ] Click Yes
- [ ] Schedule removed
- [ ] Count updates

**Test Case: Schedule Execution**
- [ ] Create schedule for 2 minutes from now
- [ ] Action: Play, Duration: 1 minute
- [ ] Wait for schedule time
- [ ] Playback starts automatically
- [ ] Schedule row turns red (active)
- [ ] After 1 minute, playback stops
- [ ] Row returns to normal color
- [ ] Check Log tab for execution messages

**Test Case: Recording Schedule**
- [ ] Create schedule for 2 minutes from now
- [ ] Action: Record, Duration: 1 minute
- [ ] Wait for schedule time
- [ ] Playback and recording start
- [ ] Recording progresses
- [ ] After 1 minute, both stop
- [ ] Recording file created
- [ ] Check Library tab

### 6. Stations Tab

**Test Case: View Stations**
- [ ] Switch to Stations tab
- [ ] Built-in stations display
- [ ] Planet Rock visible
- [ ] Absolute Classic Rock visible
- [ ] Radio Paradise stations visible
- [ ] KEXP visible
- [ ] Count shows 7+ stations

**Test Case: Toggle Favorite**
- [ ] Select Planet Rock
- [ ] Click Toggle Favorite
- [ ] Star/indicator appears
- [ ] Check Player tab favorites dropdown
- [ ] Station appears in favorites
- [ ] Toggle again
- [ ] Favorite removed

**Test Case: Add Custom Station (Manual)**
*Note: Requires dialog implementation*
- [ ] Click Add Station
- [ ] Dialog appears (if implemented)
- [ ] Enter name, URL, genre
- [ ] Save
- [ ] Station appears in list
- [ ] Station works in Player tab

**Test Case: Delete Station**
- [ ] Select a custom station
- [ ] Click Delete
- [ ] Confirmation appears
- [ ] Confirm deletion
- [ ] Station removed
- [ ] Cannot delete built-in stations

### 7. Log Tab

**Test Case: Log Display**
- [ ] Switch to Log tab
- [ ] Previous messages visible
- [ ] Timestamps present
- [ ] Log levels indicated [INFO], [ERROR], etc.
- [ ] Messages are readable
- [ ] Clear Log button visible

**Test Case: Real-time Logging**
- [ ] Watch Log tab
- [ ] Switch to Player tab
- [ ] Play a station
- [ ] Switch back to Log tab
- [ ] See "Playing: [station]" message
- [ ] Stop playback
- [ ] See "Playback stopped" message

**Test Case: Clear Log**
- [ ] Log has several entries
- [ ] Click Clear Log
- [ ] All entries removed
- [ ] New entries still appear

### 8. Menu Bar

**Test Case: File Menu**
- [ ] Click File menu
- [ ] "Open Recordings Folder" visible
- [ ] Click it
- [ ] File manager opens to Recordings/
- [ ] "Exit" option visible
- [ ] Clicking Exit closes app

**Test Case: View Menu**
- [ ] Click View menu
- [ ] "Refresh" option visible
- [ ] Click it (on Library tab)
- [ ] Library refreshes
- [ ] "Show Log" option visible (TODO)

**Test Case: Help Menu**
- [ ] Click Help menu
- [ ] "Help" option visible
- [ ] Click it
- [ ] Help dialog appears
- [ ] Multiple tabs in dialog
- [ ] Content is readable
- [ ] Close button works
- [ ] "Keyboard Shortcuts" option visible
- [ ] Opens shortcuts dialog
- [ ] "About" option visible
- [ ] Opens About dialog
- [ ] Shows version, dependencies

### 9. Keyboard Shortcuts

**Test Case: Playback Shortcuts**
- [ ] Play a station
- [ ] Press Space
- [ ] Playback pauses/resumes (TODO)
- [ ] Press Ctrl+S
- [ ] Playback stops
- [ ] Play again
- [ ] Press Ctrl+R
- [ ] Recording toggles

**Test Case: Application Shortcuts**
- [ ] Press F5 (on Library tab)
- [ ] Library refreshes
- [ ] Press F1
- [ ] Help dialog appears
- [ ] Press Ctrl+Q
- [ ] Application exits (if confirmed)

### 10. Error Handling

**Test Case: Invalid Station URL**
- [ ] Add station with invalid URL
- [ ] Try to play it
- [ ] Error dialog appears
- [ ] Message is user-friendly
- [ ] Log shows detailed error

**Test Case: No Internet**
- [ ] Disconnect internet
- [ ] Try to play station
- [ ] Error message about connection
- [ ] Re-connect internet
- [ ] Try again
- [ ] Should work

**Test Case: FFmpeg Not Found**
- [ ] Rename ffmpeg binary temporarily
- [ ] Try to record
- [ ] Error about FFmpeg
- [ ] Helpful message about installation
- [ ] Restore ffmpeg
- [ ] Try again
- [ ] Should work

**Test Case: Disk Full**
- [ ] Fill disk to nearly full (if possible)
- [ ] Try to record long stream
- [ ] Error handling is graceful
- [ ] No crash

### 11. Tooltips

**Test Case: Tooltip Display**
- [ ] Hover over Play button
- [ ] Tooltip appears after ~500ms
- [ ] Text is helpful
- [ ] Move away
- [ ] Tooltip disappears
- [ ] Test on other buttons
- [ ] All have tooltips

### 12. Progress and Dialogs

**Test Case: Progress Dialog**
- [ ] Trigger long operation (if any)
- [ ] Progress dialog appears
- [ ] Modal (can't interact with main window)
- [ ] Shows progress or spinner
- [ ] Closes when complete

**Test Case: About Dialog**
- [ ] Open About from Help menu
- [ ] App name displayed
- [ ] Version displayed
- [ ] Python version shown
- [ ] VLC/FFmpeg status shown
- [ ] Close button works

## 🧪 Edge Cases

### Metadata Handling
- [ ] Play station without metadata
- [ ] No crash, shows "—" for fields
- [ ] Play station with metadata
- [ ] Updates correctly
- [ ] Play Radio Paradise
- [ ] Handles quirky format correctly

### Long Running
- [ ] Play station for 1 hour
- [ ] No memory leaks
- [ ] No crashes
- [ ] Metadata continues updating
- [ ] Can stop cleanly

### Rapid Actions
- [ ] Quickly play/stop/play/stop
- [ ] No crashes
- [ ] State stays consistent
- [ ] UI updates correctly

### Multiple Recordings
- [ ] Record 5 short clips rapidly
- [ ] All files created
- [ ] All have unique names
- [ ] All are playable
- [ ] Library shows all

### Schedule Conflicts
- [ ] Create two schedules at same time
- [ ] Both execute (or second waits)
- [ ] No crash
- [ ] Logging shows behavior

## 📊 Performance Testing

### Startup Time
- [ ] Clean start: < 3 seconds
- [ ] With 100 stations: < 5 seconds
- [ ] With 100 schedules: < 5 seconds

### Memory Usage
- [ ] Initial: < 100 MB
- [ ] After 1 hour playing: < 150 MB
- [ ] After 10 recordings: < 200 MB

### CPU Usage
- [ ] Idle: < 5%
- [ ] Playing: < 10%
- [ ] Recording: < 15%

## 🔒 Cleanup & Shutdown

**Test Case: Clean Shutdown**
- [ ] Play a station
- [ ] Start recording
- [ ] Create some schedules
- [ ] Close application (X button)
- [ ] Recording stops cleanly
- [ ] Playback stops cleanly
- [ ] Files are closed
- [ ] No zombie processes
- [ ] No temp files left
- [ ] Can restart immediately

**Test Case: Crash Recovery**
- [ ] Play and record
- [ ] Kill process forcefully
- [ ] Restart application
- [ ] No corruption
- [ ] Stations still work
- [ ] Schedules still work
- [ ] Recordings intact

## ✅ Release Criteria

All of the following must pass:

### Critical (Must Pass)
- [ ] Application launches
- [ ] Can play stations
- [ ] Can record streams
- [ ] Recordings are created correctly
- [ ] Library displays recordings
- [ ] Schedules execute
- [ ] No crashes in normal use
- [ ] Graceful shutdown

### Important (Should Pass)
- [ ] All keyboard shortcuts work
- [ ] Tooltips display
- [ ] Error messages are helpful
- [ ] Help system works
- [ ] About dialog accurate
- [ ] Metadata displays
- [ ] ID3 tags written

### Nice to Have (Optional)
- [ ] Performance optimal
- [ ] All edge cases handled
- [ ] Perfect error recovery
- [ ] Beautiful UI polish

## 📝 Test Report Template

```
TEST REPORT - v4.0.0
Date: _____________
Tester: ___________
Environment:
  - OS: _____________
  - Python: _________
  - VLC: ____________
  - FFmpeg: _________

Test Results:
  Passed: _____ / _____
  Failed: _____ / _____
  Skipped: _____ / _____

Critical Issues:
  1. ________________
  2. ________________

Non-Critical Issues:
  1. ________________
  2. ________________

Notes:
  ____________________
  ____________________

Recommendation:
  [ ] Ready for release
  [ ] Minor fixes needed
  [ ] Major fixes needed
```

---

**Remember:** Testing reveals bugs. Finding bugs is SUCCESS, not failure! 🐛
