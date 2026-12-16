# Kenwood USB Movie Converter

[![Download for Windows](https://img.shields.io/badge/Download-Windows%20EXE-blue?style=for-the-badge)](https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/latest)
[![Windows build](https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/actions/workflows/windows.yml/badge.svg)](https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/actions/workflows/windows.yml)

Want to watch movies on your **Kenwood KVT-526DVD** using a USB stick, but the radio won't play your MP4 files?

This little Windows app takes care of the conversion for you. Just choose a video, select your USB stick and let it do the rest. No complicated FFmpeg commands or manual video settings.

## Versions

**Latest project version: v2.3.0 — source video trimming.** [Download the latest published EXE](https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/latest) (new versions appear there once their builds pass).

| Version | Summary |
| --- | --- |
| v2.3.0 | Non-destructive source trimming, precise start/end fields and adjustable IN/OUT sliders. |
| v2.2.0 | Built-in Kenwood-style player, converted-file checksums, USB folder navigation, playback memory and full decode verification. |
| v2.1.0 | Centred startup, saved encoding choices, last movie, USB identity, window size and display preferences. |
| v2.0.1 | Removed Windows title bar, made the area outside the radio transparent and wired OFF OPEN/CLOSE to exit. Drag the top casing to move and the lower-right corner to resize. |
| v2.0.0 | Complete hand-drawn radio-style interface, with fixed proportions, USB conversion, output details, display setup and help. Same conversion engine. |
| v1.2.1 | Restored clean alignment, removed boxes around information icons and made help hover-only. FFmpeg status is separate from the fixed-size install button. |
| v1.2.0 | Automatically checks whether FFmpeg is ready, greys out the install button when installed, and rechecks after installation. |
| v1.1.0 | Added small information icons beside the main settings. Hover for quick explanations or click to read the help in a separate window. |
| v1.0.0 | First version: automatic movie conversion and USB copying, adjustable chapters, storage-aware compression, MPEG-1/2 profiles and a 60-second test mode. |
| build-1 / build-2 | Earlier unversioned builds of the same base application; retained for reference. |

See the [full changelog](CHANGELOG.md) for details. The version number is visible inside the radio display and in Windows executable properties.

## Saved preferences

Profile, chapter length, test mode, last movie (if still available), illumination colour, scanlines, brightness and radio size are saved automatically on this PC in %LOCALAPPDATA%\KenwoodConverter\settings.json. Replacing the EXE does not reset them. The radio always opens centred on the primary monitor, on the USB conversion screen. A remembered USB is selected only when a unique matching volume serial, label and filesystem is detected; otherwise choose manually. Conversion never starts automatically and still requires confirmation. Invalid settings fall back to defaults. No settings are uploaded.

## New look

The app now looks like a KVT-526DVD head unit: matte graphite casing, recessed controls, illuminated red transport symbols and a cyan scanline display. Everything is drawn in code using Tkinter canvas shapes and native controls. No photographs, raster artwork, emojis or web browser runtime are needed.

- **USB:** select your movie and drive, choose settings, and start/stop real conversion.
- **PLAYER:** play verified converted MPEG files directly from the selected USB drive.
- **SETUP:** change illumination, toggle scanlines, reset appearance or refresh FFmpeg/USB detection.
- **INFO:** help and compatibility notes.

The lower radio buttons also navigate between panels, adjust display accents, select the recommended profile or change chapter length. Eject only shows safe-removal instructions; it does not eject a drive. The radio floats directly on your Windows desktop without a title bar. Drag the top casing to move it, or drag the lower-right edge to resize while keeping the 784:700 proportions. Click the illuminated **OFF OPEN/CLOSE** control to exit (Alt+F4 is a backup); active conversions must finish or be cancelled first. Transparency uses Windows colour-key support; unsupported platforms fall back to a dark background. The classic interface remains available in the [v1.2.1 release](https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/tag/v1.2.1).

## Trim a source movie

Select your movie on CONVERT, then open TRIM. The app reads the source duration using FFprobe. Use the IN and OUT sliders or type exact timestamps (seconds, MM:SS or HH:MM:SS.mmm). The highlighted bar shows the part retained. Click APPLY RANGE to return to CONVERT; FULL MOVIE followed by APPLY RANGE removes trimming. Only the applied range is converted. Chapter lengths, space budgeting and progress use the selected duration; test mode converts up to 60 seconds starting at IN. Original video is never edited. Trim points are remembered only for the matching source path, size and modification time, and reset when a different movie is selected. The USB PLAYER still only plays verified converter outputs. The trim editor uses timestamps, not original-video playback or a frame preview.

## USB playback preview

After converting a movie with v2.2.0 or newer, select its USB drive on CONVERT, open PLAYER (or PREVIEW USB), then LOAD USB. The player automatically checks and starts the first recorded chapter, or resumes the matching previous chapter. Touch the preview to fill the LCD. FNC shows the easy controls; touch the centre to hide them. Use FLIST to browse movie folders, PREV/NEXT to change chapters, REP/F-REP to repeat, and SCRN in full-screen to switch Full/Normal. Lower transport buttons control playback while PLAYER is open. USB OFF stops access; use Windows Safely Remove Hardware after it reports suspended.

Only MPG files recorded in a completed conversion's KENWOOD_PLAYBACK.json manifest are accepted. The player checks file size, SHA-256, MPEG program stream, video/audio profile, frame rate, reported bitrate and duration before decoding. Older outputs without this manifest need reconversion; incomplete conversions are not offered. The manifest is an ordinary checksum record, not a signed authenticity certificate. It does not change the MPG files. VERIFY performs an optional full audio/video decode check (can take time for long chapters). No original MP4 is played. Playback uses the installed FFmpeg decoder and bundled audio/rendering libraries, not VLC. The preview renders to 480 × 234 logical LCD pixels. Position, volume and display/repeat choices persist locally in playback.json; matching USB identity and chapter checksum are required for resume.

This is a software approximation of the documented KVT-526DVD controls, not original firmware or hardware decoder emulation. Successful PC playback does not guarantee playback on the physical Kenwood. Actual playback and audio-device behaviour require Windows testing.

[Original Kenwood instruction manual](https://kasc.kenwood.com/files/prod/1704/5/Instruction_Manual-ENG.pdf), especially pp. 25–27, 36–38 and 92.

## Getting started

1. Open the [latest release](https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/latest) and download **KenwoodConverter.exe** under Assets.
2. Open the app. It automatically checks for FFmpeg. If the greyed-out Install FFmpeg button has **Already installed** next to it, you're ready. Otherwise click **Install FFmpeg** and follow the prompts; the app checks again after installation. No restart is normally needed.
3. Plug in your USB stick. It should have one FAT32 partition.
4. Browse for your movie and select the USB drive.
5. Keep MPEG-2 selected and choose a chapter length.
6. Leave the 60-second test enabled for your first attempt, then click **CONVERT TO USB**.
7. Once the test plays with picture and sound on your Kenwood, turn off test mode and convert the full movie.

That's it! Safely eject the USB stick, connect it to your Kenwood and select the USB source. Only watch videos while safely parked.

You don't need Python to run the downloaded EXE. The app uses FFmpeg to convert videos.

## Not sure what a setting does?

Hover over the small ⓘ icon next to a setting to see what it does, why it matters and which option to choose. The icons are hover-only: moving your mouse away dismisses the tooltip, and clicking never opens a separate window. Help is available for the movie file, USB drive, video profile, chapter length, test mode and FFmpeg installation.

## What does it do?

- Converts common video formats such as MP4, MKV, AVI and MOV into MPG files intended for the Kenwood.
- Automatically adjusts video quality to fit the available space on your USB.
- Keeps the original video and its proportions intact.
- Splits long movies into smaller chapters if you want.
- Shows conversion progress and lets you cancel.
- Checks the converted video before copying it.
- Creates a separate folder for each movie without overwriting existing files.

The app does **not** format your USB stick, change your radio's firmware or delete your existing movies.

## Why split a movie into chapters?

Older Kenwood units let you skip between video files, but fast-forwarding and rewinding within a USB video isn't documented for this model. Splitting a movie into numbered files makes it easier to find your place using the previous and next buttons.

For example, a five-hour video would look like this:

| Chapter length | Number of files | Skip interval |
| --- | ---: | --- |
| 5 minutes | 60 | 5 minutes |
| 15 minutes (default) | 20 | 15 minutes |
| 30 minutes | 10 | 30 minutes |
| Whole movie | As few as possible | Depends on file size |

Files may have a short pause between them. Turn off shuffle and repeat if you want to watch the chapters in order. The Kenwood manual also describes resuming USB playback when the contents of the stick haven't changed.

## Which USB stick should I use?

A normal 8, 16 or 32 GB USB stick with a single FAT32 partition is a good starting point. These capacities are suggestions, not official compatibility limits.

If Windows shows your stick as NTFS or exFAT, the converter will refuse to write to it. Back up your files before formatting it separately in Windows. Formatting erases the stick.

## Troubleshooting

| Problem | What to try |
| --- | --- |
| FFmpeg is missing | Click Install FFmpeg and follow the prompts; the app rechecks when installation finishes. If WinGet is unavailable, get a Windows build from [ffmpeg.org](https://ffmpeg.org/download.html) and put ffmpeg.exe and ffprobe.exe beside the converter, then click Refresh. |
| USB doesn't appear | Plug it in again and click Refresh. The app deliberately excludes drives Windows reports as fixed disks. |
| Video won't play | Try a 60-second sample using the MPEG-1 profile instead. |
| Not enough space | Free up space on your USB or use a larger stick. Also check free space on your PC for temporary files. |
| No sound | Check the original video has sound and test the converted file. The app uses the default or first audio track. |
| Windows shows a security warning | The EXE is unsigned. Verify that you downloaded it from this repository's successful release and check the SHA-256 checksum before running it. |

This project targets the KVT-526DVD. Other Kenwood models might work too, but are not confirmed. Protected, damaged or unsupported input files may fail to convert. Subtitles and HDR tone mapping are not currently supported. Always try a short sample on your own radio first.

## Technical details

For anyone interested in how the conversion works:

| Setting | MPEG-2 (recommended) | MPEG-1 (fallback) |
| --- | --- | --- |
| Output | MPG program stream | MPG program stream |
| Resolution | 720 × 576 (PAL) | 352 × 288 (PAL) |
| Frame rate | 25 fps | 25 fps |
| Display aspect ratio | 16:9 | 4:3 |
| Target video bitrate | Up to 1,800 kbps | Up to 1,350 kbps |
| Configured maximum bitrate | 1,850 kbps | 1,400 kbps |
| Audio | MP3 stereo | MP2 stereo |
| Audio settings | 128 kbps, 48 kHz | 128 kbps, 48 kHz |

The app budgets storage with a 12% margin and 32 MiB reserve, uses a conservative 1.8 GB per-file cap (not an official Kenwood limit), checks the USB volume identity before copying and validates the encoded media. If there isn't enough space for reasonable quality, it stops rather than proceeding.

## For developers

The app is written in Python using Tkinter and FFmpeg. The radio artwork and interface are in radio_ui.py; conversion and USB safety logic remain in KenwoodConverter.py. GitHub Actions runs automated tests, builds the Windows EXE with PyInstaller and publishes a successful build to Releases when its version is new. FFmpeg is installed separately and retains its own license.

To run from source, install Python 3.12 with Tk and FFmpeg, then open **Open Converter.cmd**. To build an EXE locally, run **Build EXE.cmd**. The output is in the dist folder. For a new release, update version.py, the README version table and CHANGELOG.md together. Existing versioned releases are preserved.

Run the automated tests with:

```bash
python -m unittest discover -s tests -v
```

The tests cover storage calculations, safe copying, both encoding profiles and packaged GUI startup through CI. Hardware playback is not verified by those tests.

## Feedback and references

If something doesn't work or you have an idea for an improvement, [open an issue](https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/issues) with your radio model, video profile and any error message. Don't upload private movies.

- [Kenwood KVT-526DVD file compatibility](https://www.kenwood.com/cs/ce/audiofile/index.php?lang=english&model=KVT-526DVD)
- [Kenwood instruction manual](https://www.manualslib.com/manual/86300/Kenwood-Kvt-526dvd.html) (pages 6, 12 and 36–38)

An independent project, not affiliated with Kenwood.
