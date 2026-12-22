"""Builds the files of a rahl-tajweed release (run by .github/workflows/build.yml on Windows, with the Python it packs):

  runtime.zip          the Python (3.12, from python-build-standalone) with the packages of requirements.txt installed
                       in it, ready to run from any folder; python.exe at its top
  model.<file>         the files of the Quran Muaalem model (obadx/muaalem-model-v3_2, MIT), as Hugging Face has them;
                       a file over GitHub's 2 GB limit for one file is cut into parts, model.<file>.001, .002...
  manifest.json        every file: its place once installed, size and SHA-256, and the parts it comes in; what the
                       release holds (Python, package versions, the model's revision) and how much it downloads
                       and takes up once installed. Rahl reads this first.
  NOTICE.md            whose each part is, and its licence

Before anything is written, the Python is tried: the model is loaded from the downloaded folder and run on three
seconds of silence, and quran-transcript writes the phonetic script of al-Fatihah's first ayah.

  python build_release.py --pydir <the Python's folder> --out <folder for the release's files>
"""
import argparse
import hashlib
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import time
import zipfile

MODEL = "obadx/muaalem-model-v3_2"
PART = 1_500_000_000            # GitHub keeps release files under 2 GiB each
HERE = pathlib.Path(__file__).resolve().parent


def sha256(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def tree_size(d: pathlib.Path) -> int:
    return sum(f.stat().st_size for f in d.rglob("*") if f.is_file())


def trim(pydir: pathlib.Path):
    """What running the checker never needs: C/C++ headers and import libraries (for building extensions), debug
    symbols, compiled-bytecode caches (Python makes them again as it goes)."""
    site = pydir / "Lib" / "site-packages" if (pydir / "Lib").exists() else next(pydir.glob("lib/python3.*/site-packages"))
    gone = 0
    for p in [site / "torch" / "include", site / "torch" / "share" / "cmake"]:
        if p.exists():
            gone += tree_size(p)
            shutil.rmtree(p)
    for pat in ["torch/lib/*.lib", "**/*.pdb"]:
        for f in site.glob(pat):
            gone += f.stat().st_size
            f.unlink()
    for d in list(pydir.rglob("__pycache__")):
        gone += tree_size(d)
        shutil.rmtree(d, ignore_errors=True)
    print(f"trimmed {gone / 1e6:.0f} MB")


def try_it(python: pathlib.Path, model_dir: pathlib.Path):
    code = r"""
import sys, time, numpy as np, torch
from quran_muaalem import Muaalem
from quran_muaalem.decode import phonemes_level_greedy_decode
from quran_transcript import Aya, MoshafAttributes, quran_phonetizer
t = time.time()
mu = Muaalem(model_name_or_path=sys.argv[1], device="cpu", dtype=torch.float32)
load = time.time() - t
feats = mu.processor([np.zeros(16000 * 3, dtype=np.float32)], sampling_rate=16000, return_tensors="pt")
with torch.no_grad():
    outs = mu.model(**{k: v.to("cpu", dtype=torch.float32) for k, v in feats.items()}, return_dict=False)[0]
assert "phonemes" in outs, list(outs)
probs = torch.nn.functional.softmax(outs["phonemes"], dim=-1)
heard = phonemes_level_greedy_decode(probs, mu.multi_level_tokenizer.id_to_vocab["phonemes"])[0]
moshaf = MoshafAttributes(rewaya="hafs", madd_monfasel_len=4, madd_mottasel_len=4, madd_mottasel_waqf=4, madd_aared_len=4)
ref = quran_phonetizer(Aya(1, 1).get().uthmani, moshaf, remove_spaces=True, sura_idx=1)
print(f"model loaded in {load:.1f} s; heard from silence: {heard!r}; al-Fatihah 1 as phonetic script: {ref.phonemes}")
"""
    t = time.time()
    r = subprocess.run([str(python), "-c", code, str(model_dir)], capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONUTF8": "1"})
    print(r.stdout[-3000:], r.stderr[-6000:])
    if r.returncode != 0:
        sys.exit("The Python and model do not work together: nothing is published.")
    print(f"tried in {time.time() - t:.0f} s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pydir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", default="1")
    a = ap.parse_args()
    pydir = pathlib.Path(a.pydir).resolve()
    out = pathlib.Path(a.out).resolve()
    work = out.parent / "work"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    work.mkdir(parents=True, exist_ok=True)
    python = pydir / "python.exe" if (pydir / "python.exe").exists() else pydir / "bin" / "python3"

    # the model, from Hugging Face, into a plain folder
    from huggingface_hub import HfApi, snapshot_download
    info = HfApi().model_info(MODEL)
    model_dir = work / "model"
    snapshot_download(MODEL, revision=info.sha, local_dir=model_dir)
    shutil.rmtree(model_dir / ".cache", ignore_errors=True)
    print(f"model {MODEL} at {info.sha}: {tree_size(model_dir) / 1e9:.2f} GB")

    trim(pydir)
    try_it(python, model_dir)
    for d in list(pydir.rglob("__pycache__")):      # (made again by the try)
        shutil.rmtree(d, ignore_errors=True)

    # what is in the Python
    import importlib.metadata as md
    packages = {d.metadata["Name"]: d.version for d in md.distributions()}
    pyver = platform.python_version()

    files = []

    def add(src: pathlib.Path, path: str, asset: str):
        size = src.stat().st_size
        parts = []
        if size <= PART:
            shutil.copyfile(src, out / asset)
            parts.append({"name": asset, "size": size})
        else:
            with open(src, "rb") as f:
                n = 0
                while True:
                    n += 1
                    name = f"{asset}.{n:03d}"
                    left, written = PART, 0
                    with open(out / name, "wb") as o:
                        while left:
                            b = f.read(min(left, 1 << 22))
                            if not b:
                                break
                            o.write(b)
                            left -= len(b)
                            written += len(b)
                    if not written:
                        (out / name).unlink()
                        break
                    parts.append({"name": name, "size": written})
        files.append({"path": path, "size": size, "sha256": sha256(src), "parts": parts})
        print(f"  {path}: {size / 1e6:.0f} MB in {len(parts)} part(s)")

    # the Python, zipped with python.exe at its top
    zpath = work / "runtime.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(pydir.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(pydir).as_posix())
    add(zpath, "runtime.zip", "runtime.zip")
    for f in sorted(model_dir.rglob("*")):
        if f.is_file() and not any(x.startswith(".") for x in f.relative_to(model_dir).parts):   # (not .gitattributes)
            rel = f.relative_to(model_dir).as_posix()
            add(f, f"model/{rel}", "model." + rel.replace("/", "."))

    download = sum(f["size"] for f in files)
    disk = tree_size(pydir) + tree_size(model_dir)
    manifest = {
        "name": "Rahl's Tajweed Checker",
        "version": a.version,
        "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": "windows-x86_64",
        "python": pyver,
        "packages": dict(sorted(packages.items(), key=lambda kv: kv[0].lower())),
        "model": {"repo": MODEL, "revision": info.sha, "license": "MIT", "url": f"https://huggingface.co/{MODEL}"},
        "download_bytes": download,
        "disk_bytes": disk,
        "files": files,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    notice = (HERE / "NOTICE.md").read_text(encoding="utf-8")
    pk = "\n".join(f"| {k} | {v} |" for k, v in manifest["packages"].items())
    (out / "NOTICE.md").write_text(notice.replace("{{python}}", pyver).replace("{{model_revision}}", info.sha)
                                   .replace("{{packages}}", pk), encoding="utf-8")
    (out / "NOTES.md").write_text(
        f"The Tajweed Checker for Rahl for Windows: Python {pyver} with PyTorch {packages.get('torch')} and "
        f"quran-muaalem {packages.get('quran-muaalem')} ready to run (runtime.zip), and the Quran Muaalem model "
        f"({MODEL} at {info.sha[:7]}). {download / 1e9:.1f} GB to download, {disk / 1e9:.1f} GB once installed. "
        "Rahl downloads these itself; see manifest.json for each file's size and SHA-256, and NOTICE.md for the licences.\n",
        encoding="utf-8")
    print(f"release files ready in {out}: {download / 1e9:.2f} GB to download, {disk / 1e9:.2f} GB installed")


if __name__ == "__main__":
    main()
