# Changelog

All notable changes to Kenwood USB Movie Converter will be recorded here.

Versions follow major.minor.patch: major changes for breaking changes, minor for new features, and patch for fixes. A published version is preserved as its own GitHub release.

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
