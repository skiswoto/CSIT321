import io
import zipfile

import pytest

from backend import validation
from backend.validation import Rejected


def make_zip(path, names):
    with zipfile.ZipFile(path, "w") as z:
        for name in names:
            z.writestr(name, "x")
    return path


@pytest.mark.parametrize("name, message", [
    ("app.aab", ".aab bundle"),
    ("app.apks", "split APK set"),
    ("app.txt", "not an APK"),
])
def test_wrong_file_types_are_rejected(name, message):
    with pytest.raises(Rejected, match=message):
        validation.check_names(name, None, authorised=True)


def test_declaration_is_required():
    with pytest.raises(Rejected, match="authorised"):
        validation.check_names("app.apk", None, authorised=False)


def test_source_must_be_a_zip():
    with pytest.raises(Rejected, match=".zip"):
        validation.check_names("app.apk", "src.tar.gz", authorised=True)


def test_size_limit():
    with pytest.raises(Rejected, match="100 MB"):
        validation.check_size(101 * 1024 * 1024)


def test_valid_apk_layout_passes(tmp_path):
    validation.check_apk(make_zip(tmp_path / "a.apk", ["AndroidManifest.xml", "classes.dex"]))


def test_apk_without_manifest_or_code_is_rejected(tmp_path):
    with pytest.raises(Rejected, match="manifest"):
        validation.check_apk(make_zip(tmp_path / "a.apk", ["classes.dex"]))
    with pytest.raises(Rejected, match="classes.dex"):
        validation.check_apk(make_zip(tmp_path / "b.apk", ["AndroidManifest.xml"]))


def test_not_a_zip_is_rejected(tmp_path):
    path = tmp_path / "a.apk"
    path.write_bytes(b"not a zip")
    with pytest.raises(Rejected, match="not a valid archive"):
        validation.check_apk(path)


def test_path_outside_the_archive_is_rejected(tmp_path):
    with pytest.raises(Rejected, match="outside the archive"):
        validation.check_source(make_zip(tmp_path / "s.zip", ["../../etc/passwd"]))


def test_zip_bomb_is_rejected(tmp_path):
    path = tmp_path / "bomb.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("zeros", b"\0" * (20 * 1024 * 1024))  # compresses about 1000 to 1
    with pytest.raises(Rejected, match="unsafe size"):
        validation.check_source(path)
