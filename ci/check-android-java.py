"""Compile the real SDL Java shell, then run the desktop seed-data check."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
sdk = Path(os.environ["ANDROID_HOME"])
java = Path(os.environ["JAVA_HOME"]) / "bin"
suffix = ".exe" if os.name == "nt" else ""
with tempfile.TemporaryDirectory(prefix="gk-java-check-") as tmp:
    sources = sorted((root / "android/java").rglob("*.java")) + sorted((root / "third_party/vita3k/external/sdl/android-project/app/src/main/java").rglob("*.java"))
    subprocess.run([str(java / ("javac" + suffix)), "-encoding", "UTF-8", "-source", "8", "-target", "8", "-classpath", str(sdk / "platforms/android-35/android.jar"), "-d", tmp, *map(str, sources)], check=True)
    subprocess.run([str(java / ("javac" + suffix)), "-encoding", "UTF-8", "-classpath", tmp, "-d", tmp, str(root / "ci/SeedFilesCheck.java")], check=True)
    subprocess.run([str(java / ("java" + suffix)), "-cp", tmp, "org.gakuenk.SeedFilesCheck"], check=True)
print("PASS Android shell compiles against API35 with unmodified SDL Java")
