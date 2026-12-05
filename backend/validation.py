"""Checks an upload before any job is created (FR-SUB-02 to FR-SUB-08).

A file that fails here creates no job; the reason goes back to the developer.
Archive checks read only the zip's table of contents and never extract
anything, so a zip bomb or a path like ../../x cannot do harm here (NFR-SEC-03).
"""

import zipfile

from backend import config

# Archive limits (provisional, to be tuned on the test set).
MAX_ENTRIES = 20_000
MAX_UNCOMPRESSED_BYTES = 1024 * 1024 * 1024
MAX_RATIO = 100


class Rejected(Exception):
    """The upload cannot be analysed. The message is shown to the developer."""


def check_names(apk_name, source_name, authorised):
    """Checks that need only the form fields, in the same order as the mock API."""
    if not authorised:
        raise Rejected("Confirm that you own this app or are authorised to test it.")
    name = (apk_name or "").lower()
    if name.endswith(".aab"):
        raise Rejected("This is an .aab bundle. Upload a universal APK built from it.")
    if name.endswith((".apks", ".xapk")):
        raise Rejected("This is a split APK set. Upload a single universal APK instead.")
    if not name.endswith(".apk"):
        raise Rejected("This file is not an APK. Choose a .apk file.")
    if source_name and not source_name.lower().endswith(".zip"):
        raise Rejected("The source code must be a .zip archive.")


def check_size(size_bytes, what="APK"):
    if size_bytes > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise Rejected(f"The {what} is larger than the {config.MAX_UPLOAD_MB} MB limit.")


def check_archive(path, what):
    """Rejects a file that is not a zip, or whose contents look unsafe."""
    if not zipfile.is_zipfile(path):
        raise Rejected(f"The {what} is not a valid archive. It may be damaged.")
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
    if len(entries) > MAX_ENTRIES:
        raise Rejected(f"The {what} has too many files to analyse safely.")
    compressed = sum(e.compress_size for e in entries) or 1
    uncompressed = sum(e.file_size for e in entries)
    if uncompressed > MAX_UNCOMPRESSED_BYTES or uncompressed / compressed > MAX_RATIO:
        raise Rejected(f"The {what} expands to an unsafe size, so it was not opened.")
    for entry in entries:
        if entry.filename.startswith(("/", "\\")) or ".." in entry.filename.replace("\\", "/").split("/"):
            raise Rejected(f"The {what} contains a file path that points outside the archive.")
    return [e.filename for e in entries]


def check_apk(path):
    names = check_archive(path, "APK")
    if "AndroidManifest.xml" not in names:
        raise Rejected("The APK has no Android manifest, so it cannot be analysed.")
    if not any(n.startswith("classes") and n.endswith(".dex") for n in names):
        raise Rejected("The APK has no compiled code (classes.dex), so it cannot be analysed.")


def check_source(path):
    check_archive(path, "source archive")
