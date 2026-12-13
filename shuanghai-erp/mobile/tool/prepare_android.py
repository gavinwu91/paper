"""Generate the Android runner using the installed Flutter SDK."""

from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET


ANDROID_NS = "http://schemas.android.com/apk/res/android"
ET.register_namespace("android", ANDROID_NS)


def android_attribute(name):
    return f"{{{ANDROID_NS}}}{name}"


def configure_manifests(android):
    main = android / "app/src/main/AndroidManifest.xml"
    manifest = ET.parse(main)
    root = manifest.getroot()
    permission = "android.permission.INTERNET"
    if not any(item.get(android_attribute("name")) == permission for item in root.findall("uses-permission")):
        root.insert(0, ET.Element("uses-permission", {android_attribute("name"): permission}))
    application = root.find("application")
    if application is None:
        raise RuntimeError("Flutter template did not provide an Android application element")
    application.set(android_attribute("label"), "双海进销存")
    application.set(android_attribute("allowBackup"), "false")
    application.set(android_attribute("usesCleartextTraffic"), "false")
    ET.indent(manifest)
    manifest.write(main, encoding="utf-8", xml_declaration=True)

    debug = android / "app/src/debug/AndroidManifest.xml"
    debug_manifest = ET.parse(debug)
    debug_application = debug_manifest.getroot().find("application")
    if debug_application is None:
        debug_application = ET.SubElement(debug_manifest.getroot(), "application")
    tools = "http://schemas.android.com/tools"
    ET.register_namespace("tools", tools)
    debug_application.set(android_attribute("usesCleartextTraffic"), "true")
    debug_application.set(f"{{{tools}}}replace", "android:usesCleartextTraffic")
    ET.indent(debug_manifest)
    debug_manifest.write(debug, encoding="utf-8", xml_declaration=True)


def main():
    app = Path(__file__).resolve().parents[1]
    destination = app / "android"
    if destination.exists():
        if (destination / "app/src/main/AndroidManifest.xml").is_file():
            print("Android runner already exists.")
            return
        raise SystemExit(f"Incomplete Android runner at {destination}. Move it aside before retrying.")
    flutter = shutil.which("flutter")
    if flutter is None:
        raise SystemExit("Flutter SDK was not found on PATH.")
    with TemporaryDirectory(prefix="shuanghai-flutter-") as temporary:
        template = Path(temporary) / "erp_mobile"
        subprocess.run([
            flutter, "create", "--platforms=android", "--org", "cn.shuanghai",
            "--project-name", "erp_mobile", "--no-pub", str(template),
        ], check=True)
        runner = template / "android"
        configure_manifests(runner)
        shutil.copytree(runner, destination, ignore=shutil.ignore_patterns("local.properties", "*.iml", ".gradle"))
    print(f"Android runner prepared at {destination}")


if __name__ == "__main__":
    main()
