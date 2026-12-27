"""Download real chest exams through the Hugging Face Hub API and read them with public models.

    pip install -e ".[real]"
    python scripts/fetch_real_cases.py --split development
    python scripts/fetch_real_cases.py --split test

Source: NIH ChestX-ray14 (Wang et al., CVPR 2017; data provider: NIH Clinical Center), from
the mirror ``timm/nih-chest-xray-14`` at a fixed revision. No account is needed. One pair of
consecutive exams is drawn per patient, so patients are independent. Only model scores and
the public metadata are written to ``data/``. Images stay in the download cache folder.
Inference only, CPU, no training. The analysis itself never needs this script.
"""
from __future__ import annotations

import argparse
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

META = ["image_id", "patient_id", "follow_up", "view_position"]


def read_metadata(paths, fs):
    import pyarrow.parquet as pq
    parts = []
    for path in paths:
        with fs.open(path) as f:
            table = pq.ParquetFile(f)
            rows = [table.metadata.row_group(i).num_rows for i in range(table.metadata.num_row_groups)]
            d = table.read(columns=META + ["label_names"]).to_pandas()
        d["path"], d["group"] = path, np.repeat(np.arange(len(rows)), rows)
        parts.append(d)
    return pd.concat(parts, ignore_index=True)


def draw_pairs(meta, seed, limit=None):
    """One random consecutive pair per patient, in random patient order."""
    meta = meta.sort_values(["patient_id", "follow_up"]).reset_index(drop=True)
    meta["effusion"] = [int("Effusion" in list(x)) for x in meta.label_names]
    before = meta.groupby("patient_id")[["image_id", "effusion", "view_position", "path", "group"]].shift()
    pairs = pd.concat([meta, before.add_prefix("prior_")], axis=1).dropna(subset=["prior_image_id"])
    pairs = pairs.sample(frac=1, random_state=seed).drop_duplicates("patient_id")
    return pairs.head(limit).reset_index(drop=True)


def load_images(wanted, fs, cache):
    """Fetch only the row groups that hold a wanted image and store 224-pixel copies."""
    import pyarrow.parquet as pq
    from PIL import Image
    cache.mkdir(parents=True, exist_ok=True)

    def one(key):
        (path, group), ids = key
        ids = [i for i in ids if not (cache / f"{i}.png").exists()]
        if ids:
            with fs.open(path) as f:
                d = pq.ParquetFile(f).read_row_group(int(group), columns=["image_id", "image"]).to_pandas()
            for i, im in zip(d.image_id, d.image):
                if i in ids:
                    Image.open(io.BytesIO(im["bytes"])).convert("L").resize((224, 224), Image.BILINEAR).save(cache / f"{i}.png")
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, [(k, list(g.image_id)) for k, g in wanted.groupby(["path", "group"])]))


def score(ids, names, reread, cache, batch=8):
    """Effusion score of every model on every image; ``reread`` is also run on the mirror image."""
    import os
    import torch
    import torchxrayvision as xrv
    from PIL import Image
    torch.set_num_threads(1)      # one thread per batch, several batches at once: much faster on CPU
    x = np.stack([np.asarray(Image.open(cache / f"{i}.png"), dtype=np.float32) for i in ids])
    x = torch.from_numpy(xrv.datasets.normalize(x, 255))[:, None]
    out = {}
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for name in names:
            model = xrv.models.DenseNet(weights=f"densenet121-res224-{name}").eval()
            k = list(model.pathologies).index("Effusion")

            def effusion(images):
                with torch.inference_mode():
                    return model(images)[:, k]
            for column, images in [(name, x)] + ([(f"{name}_mirror", x.flip(-1))] if name == reread else []):
                out[column] = torch.cat(list(pool.map(effusion, images.split(batch)))).numpy().round(6)
                print(f"{column}: {len(ids)} images", flush=True)
    return pd.DataFrame(out, index=ids)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--split", choices=["development", "test"], required=True)
    p.add_argument("--config", default="configs/real.json")
    p.add_argument("--cache", default="data/cache")
    a = p.parse_args()
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8"))
    from huggingface_hub import HfFileSystem
    fs, src = HfFileSystem(), cfg["source"]
    root = f"datasets/{src['dataset']}@{src['revision']}/data"
    meta = read_metadata([f"{root}/{f}" for f in src[a.split]], fs)
    pairs = draw_pairs(meta, cfg["seeds"][a.split], cfg["limit"][a.split])
    wanted = pd.concat([pairs[["image_id", "path", "group"]],
                        pairs[["prior_image_id", "prior_path", "prior_group"]].set_axis(["image_id", "path", "group"], axis=1)])
    print(f"{len(pairs)} patients, {len(wanted)} images")
    cache = Path(a.cache)
    load_images(wanted, fs, cache)
    models = [cfg["agent"], *cfg["monitors"]]
    s = score(list(wanted.image_id), models, cfg["agent"], cache)
    out = pd.DataFrame({
        "patient_id": pairs.patient_id, "prior_image": pairs.prior_image_id, "current_image": pairs.image_id,
        "prior_view": pairs.prior_view_position, "current_view": pairs.view_position,
        "prior_label": pairs.prior_effusion.astype(int), "current_label": pairs.effusion})
    for c in s:
        out[f"prior_{c}"], out[f"current_{c}"] = s.loc[pairs.prior_image_id, c].values, s.loc[pairs.image_id, c].values
    path = Path("data") / f"real_{a.split}.csv"
    out.to_csv(path, index=False, lineterminator="\n")
    print("wrote", path)


if __name__ == "__main__":
    main()
