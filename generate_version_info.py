"""Generate the PyInstaller Windows version resource from the app version."""
from pathlib import Path
import re
from version import VERSION

if not re.fullmatch(r"\d+\.\d+\.\d+", VERSION):
    raise ValueError("Expected a major.minor.patch version")
parts = tuple(map(int, VERSION.split("."))) + (0,)
if any(n > 65535 for n in parts):
    raise ValueError("Windows version components must fit in 16 bits")

resource = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={parts}, prodvers={parts}, mask=0x3f,
    flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0,0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('FileDescription', 'Kenwood USB Movie Converter'),
      StringStruct('FileVersion', '{VERSION}'),
      StringStruct('InternalName', 'KenwoodConverter'),
      StringStruct('OriginalFilename', 'KenwoodConverter.exe'),
      StringStruct('ProductName', 'Kenwood USB Movie Converter'),
      StringStruct('ProductVersion', '{VERSION}')
    ])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
Path(__file__).with_name("windows_version_info.txt").write_text(resource, encoding="utf-8")
