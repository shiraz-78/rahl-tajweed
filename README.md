# rahl-tajweed

The files of the **Tajweed Checker** in Rahl for Windows (the Qur'an reader and memorization app of Haider Apps), kept
in this repository's [Releases](../../releases) so that Rahl downloads them from one place.

When a reader chooses to install the Tajweed Checker (in Rahl's installer, or later in the app), Rahl downloads the
latest files it knows from here, checks each against the SHA-256 in `manifest.json`, and installs them in its own data
folder. The checker then runs on the reader's computer; no recitation is ever sent anywhere.

Each release holds:

- `runtime.zip`: Python 3.12 with PyTorch and the Quran Muaalem package, ready to run (Windows, 64-bit)
- `model.*`: the Quran Muaalem model ([obadx/muaalem-model-v3_2](https://huggingface.co/obadx/muaalem-model-v3_2), MIT),
  the largest file in parts under GitHub's 2 GB limit
- `manifest.json`: every file with its size, SHA-256 and parts
- `NOTICE.md`: whose each part is, and its licence

The release is built by [`.github/workflows/build.yml`](.github/workflows/build.yml) on a Windows machine: it installs
the pinned packages ([`build/requirements.txt`](build/requirements.txt)) into a standalone Python, downloads the model
from Hugging Face, tries the two together, and publishes them ([`build/build_release.py`](build/build_release.py)). It
runs when the build files change, or by hand (Actions › Build the Tajweed Checker's files › Run workflow); an existing
release is only replaced when asked to.
