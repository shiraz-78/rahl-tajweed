# What these files are, and whose

These are the files of the Tajweed Checker in **Rahl for Windows**, the free Qur'an reader and memorization app of
Haider Apps. Rahl downloads them itself when the reader chooses to install the checker. Nothing in them was changed;
they were gathered here so that Rahl downloads them from one place, checked by SHA-256 (see `manifest.json`).

## The model: `model.*`

Quran Muaalem, [obadx/muaalem-model-v3_2](https://huggingface.co/obadx/muaalem-model-v3_2), revision
`{{model_revision}}`, by its authors, under the **MIT licence**. The model card is `model.README.md`. Its files are
as Hugging Face has them; `model.safetensors` (over GitHub's 2 GB limit for one file) is in parts, joined again by Rahl.

## The Python: `runtime.zip`

Python {{python}} from [python-build-standalone](https://github.com/astral-sh/python-build-standalone), under the
Python Software Foundation License (`LICENSE.txt` inside the zip), with these packages installed from PyPI, unchanged
(each package's licence is inside the zip, in `Lib/site-packages/<package>-<version>.dist-info/`). Among them:
PyTorch (BSD-3-Clause), transformers (Apache-2.0), NumPy (BSD-3-Clause), quran-muaalem (MIT), quran-transcript (MIT).
To save room, PyTorch's C++ headers and import libraries (used only to build other software against it) were left out.

| Package | Version |
|---|---|
{{packages}}
