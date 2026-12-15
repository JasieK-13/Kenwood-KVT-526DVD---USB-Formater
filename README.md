# Kenwood USB Movie Converter

A Windows desktop utility for preparing local movies for the **Kenwood KVT-526DVD**. Converts modern video formats to the radio's legacy MPEG formats, automatically budgets available USB space, and creates optional chapters for easy navigation.

[Download the latest Windows EXE](https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/latest) · [Build status and artifacts](https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/actions)

## Quick start (Windows 10/11, x64)

1. Download **KenwoodConverter.exe** from Releases and save it anywhere, e.g. your desktop. No Python is needed.
2. Double-click it. If FFmpeg is missing, click **Install FFmpeg** and approve the Windows Package Manager prompts. Restart the converter after installation. If WinGet is unavailable, download a Windows FFmpeg build from [ffmpeg.org](https://ffmpeg.org/download.html) and put ffmpeg.exe and ffprobe.exe beside the converter.
3. Insert a removable single-partition FAT32 USB stick.
4. Select a movie and the USB drive; keep the first 60-second test enabled initially.
5. Click Convert and copy to USB, confirm the destination, and safely eject when done.
6. Park safely, connect the USB to the Kenwood, choose USB source and open the movie folder. Try MPEG-1 if MPEG-2 does not play.
7. Disable test mode after confirming picture and sound. Choose 5/15/30-minute chapters or whole movie.

The executable is unsigned; Windows may display a SmartScreen warning. Only run a copy you obtained from the repository's own successful build. A checksum is included in each successful release.

## Features and safety

- Accepts local videos readable by FFmpeg, including MP4, MKV, MOV and AVI, with a known finite duration. No DRM bypass.
- Automatic bitrate calculation with 12% sizing margin and a 32 MiB reserve.
- Optional numbered chapters, progress, cancellation and output validation.
- Preserves source aspect ratio by letterboxing/pillarboxing.
- Only offers Windows removable drives; checks FAT filesystem and volume identity again before writing. Some USB sticks report as fixed disks and are deliberately excluded.
- Never formats a drive, updates firmware or overwrites existing files. Creates a fresh folder per job; completed chapters remain if cancelled or an error occurs.
- Temporary disk space is needed on your PC. Back up USB files; hardware failures are possible.
- Uses default/first audio track or generated silence. Subtitles and HDR tone mapping are not included.

## Target profiles

| | MPEG-2 (default) | MPEG-1 (fallback) |
|---|---|---|
| File | MPG program stream | MPG program stream |
| Resolution | PAL 720 x 576 | PAL 352 x 288 |
| Frame rate | 25 fps | 25 fps |
| Display aspect | 16:9 | 4:3 |
| Video rate | up to 1,800 kbps target | up to 1,350 kbps target |
| Configured maximum | 1,850 kbps | 1,400 kbps |
| Audio | MP3 stereo, 128 kbps, 48 kHz | MP2 stereo, 128 kbps, 48 kHz |

These are conservative encoding choices, not an assertion that every receiver will play every output. A 1.8 GB per-file cap is an application safety margin rather than a published Kenwood limitation. Low-space jobs may be refused rather than producing unusable video.

## Kenwood playback

Select USB source, open the folder list and select the movie. FNC opens controls; previous/next selects files; play/pause is supported. In-file seek is not documented for USB. Numbered chapters provide a practical workaround (turn off shuffle/repeat). The manual describes resuming from the last stopped position if USB contents have not changed. Use the receiver's USB suspend/remove control before unplugging. Watch video only when safely parked.

## Run from source / build locally

Install Python 3.12 with Tk and FFmpeg. Double-click **Open Converter.cmd** to run from source, or **Build EXE.cmd** to build the portable executable under dist. The build uses PyInstaller. To run tests:

    python -m unittest discover -s tests -v

The Windows CI workflow builds the executable, checks the GUI starts, runs storage and safety tests and encodes synthetic clips in both MPEG profiles. Successful main-branch builds are intended to publish a release. FFmpeg is installed separately rather than redistributed with the EXE; its own license applies. The executable has no Python installation requirement.

## Verification limits

Software tests are not a substitute for testing on the actual KVT-526DVD and a real USB stick. Physical receiver playback, USB power/partition count and all Windows configurations cannot be guaranteed. Keep the initial test mode enabled.

## References

- [Kenwood file compatibility specifications](https://www.kenwood.com/cs/ce/audiofile/index.php?lang=english&model=KVT-526DVD)
- [Kenwood instruction manual](https://www.manualslib.com/manual/86300/Kenwood-Kvt-526dvd.html), especially pages 6, 12 and 36–38.
