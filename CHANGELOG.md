# Changelog

All notable changes to Kenwood USB Movie Converter will be recorded here.

Versions follow major.minor.patch: major changes for breaking changes, minor for new features, and patch for fixes. A published version is preserved as its own GitHub release.

## [2.3.0] — 2026-12-16

### Added
- TRIM panel with source duration detection, IN/OUT sliders, exact timestamp fields, highlighted retained range and full-movie reset.
- Apply a contiguous range before conversion; chapter offsets, space estimates, progress and test mode use the selected source range.
- Source-specific saved trim settings with size and modification time checks. New source selection resets the range.
- Trim validation, chapter-offset and actual encoding tests.

The original source is not changed. The existing Kenwood output profiles and verified USB player remain intact.

## [2.2.0] — 2026-12-16

### Added
- PLAYER and PREVIEW USB controls with real FFmpeg decoding of converted MPG files, audio, 480 × 234 LCD preview and Full/Normal modes.
- USB folder/chapter list, play/pause, previous/next, repeat and folder repeat, FNC overlay and USB suspend controls.
- Conversion manifest with per-file SHA-256, size, profile and duration; only recorded, verified files are offered. Older outputs require reconversion.
- Optional full decode check and persistent playback position, volume and display choices.
- Playback and conversion are mutually exclusive; USB removal and exit stop the decoder first.
- Playback catalogue, validation, decoder command and persistence tests, plus actual MPEG-1/MPEG-2 encoding and dual-pipe video/PCM decoding tests. Packaged GUI smoke test checks overlay controls and PortAudio library availability (not a physical sound device).

The approved radio artwork, encoding profiles and non-overwriting copy behaviour are retained. The manifest is a checksum record, not signed provenance. Software preview is not a guarantee of physical receiver compatibility.

## [2.1.0] — 2026-12-16

### Added
- Centred startup on the primary monitor's usable work area, excluding the Windows taskbar.
- Automatic local saving for profile, chapters, test mode, last existing movie, USB identity, illumination, scanlines, brightness and proportional window size.
- Restore remembered USB by unique volume identity, never merely by drive letter; existing confirmation and validation remain mandatory.
- Validated defaults and atomic settings writes.
- Settings round-trip, USB identity, geometry and GUI restoration tests.

The radio opens on USB every time. It never restores or starts an active conversion automatically. The design and conversion engine are unchanged.

## [2.0.1] — 2026-12-16

### Changed
- Removed the standard Windows title bar and window borders.
- Transparent exterior on Windows: only the drawn radio silhouette remains visible.
- OFF OPEN/CLOSE button and its printed label now close the application using the existing safe-close logic.
- Drag the top monitor casing to move the window; drag the lower-right edge to resize proportionally.
- Alt+F4 remains a backup exit shortcut. Closing is blocked during active conversion until cancellation/cleanup completes.
- Added packaged GUI checks for the transparent window, drag hit regions and safe physical power-button exit.
- Corrected the startup test for the visible borderless window; source and packaged tests now report tracebacks without blocking on a hidden error dialog. Updated CI actions to Node.js 24-compatible versions.

The radio artwork, conversion engine, encoding profiles and USB safety checks are unchanged. Transparency depends on Windows colour-key support; a dark exterior is retained when unavailable.

## [2.0.0] — 2026-12-16

### Changed
- Replaced the plain Windows form with a hand-drawn Kenwood KVT-526DVD-inspired interface, based on the approved interactive design.
- Fixed 784:700 radio proportions, matte casing, asymmetric recessed controls, curved DVD slot and vector red transport symbols.
- USB converter opens directly; separate VIDEO, SETUP and INFO panels only. No unrelated radio source menus.
- Cyan/red/green/amber illumination, scanline toggle, appearance reset, hover-only help and live clock.
- Physical-style controls navigate the app, select MPEG-2, change chapters and show safe-removal guidance.
- Native Tk input controls use the existing conversion variables, progress, USB detection and FFmpeg installation callbacks.
- Added packaged GUI tests for panel navigation, proportional resizing, alignment and appearance changes.

The conversion engine, encoding defaults, validation and non-destructive USB copying remain unchanged. No photographs or raster art. The previous v1.2.1 release is retained.

## [1.2.1] — 2026-12-16

### Fixed
- Restored a clean, aligned form with consistent field positions and equally sized Browse and Refresh buttons.
- Replaced boxed help buttons with small, borderless circled information icons.
- Removed click-to-open help dialogs; tooltips appear on hover and dismiss when the mouse leaves or clicks.
- Kept the Install FFmpeg button a constant size, with a separate fixed-width status label showing Checking, Already installed, Not installed or Installing.
- Added GUI regression checks for alignment, consistent control sizes and hover-only help.

Automatic FFmpeg detection, conversion defaults, encoding and USB safety checks remain unchanged.

## [1.2.0] — 2026-12-16

### Added
- Automatically checks for working FFmpeg and FFprobe when the program opens, without blocking the interface.
- Greys out the install button and displays **FFmpeg already installed** when both tools are ready.
- Rechecks after installation, after Refresh, and periodically while FFmpeg is missing.
- Reads updated Windows PATH entries to detect new installations without a restart in normal cases.
- Prevents conversion until both tools are ready. Installation still requires user approval.
- Tests for dependency detection and button states.

The conversion engine, chapter splitting and USB safety checks are unchanged.

## [1.1.0] — 2026-12-16

### Added
- Hoverable information icons beside Movie file, USB drive, Video profile, Chapter length, Test mode and Install FFmpeg.
- Plain-language help explaining what each setting does, when to use it and why it matters.
- Clickable and keyboard-accessible help dialogs, in addition to hover tooltips.
- Packaged GUI smoke tests for tooltip creation, cancellation and dismissal.

The conversion engine, defaults and USB safety checks are unchanged.

## [1.0.0] — 2026-12-16

**First/base version**

### Added
- Windows desktop interface for choosing a movie and a removable USB drive.
- MPEG-2 and MPEG-1 conversion profiles for the Kenwood KVT-526DVD.
- Automatic storage-aware bitrate selection and output-size budgeting.
- Optional 5-, 15- and 30-minute chapters, or whole-movie mode with automatic splitting when required.
- 60-second compatibility test mode, conversion progress and cancellation.
- Aspect-ratio preservation, audio conversion and encoded output validation.
- Safe copying to a new movie folder without formatting or overwriting existing files.
- FFmpeg installation helper, portable Windows EXE build and automated software tests.
- Visible version number in the program and Windows executable properties.

### Known limitations
- Physical playback on the receiver has not been verified by automated tests.
- In-file fast-forward/rewind is not documented for USB playback on this model.
- FFmpeg is a separate dependency; subtitles and HDR tone mapping are not included.
- Some USB devices reporting as fixed disks are excluded.

### Earlier builds
The unversioned build-1 and build-2 releases are retained as historical builds of the base application, not separate feature versions.

[1.0.0]: https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/tag/v1.0.0

[1.1.0]: https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/tag/v1.1.0

[1.2.0]: https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/tag/v1.2.0

[1.2.1]: https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/tag/v1.2.1

[2.0.0]: https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/tag/v2.0.0

[2.0.1]: https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/tag/v2.0.1

[2.1.0]: https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/tag/v2.1.0

[2.2.0]: https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/tag/v2.2.0

[2.3.0]: https://github.com/JasieK-13/Kenwood-KVT-526DVD---USB-Formater/releases/tag/v2.3.0
