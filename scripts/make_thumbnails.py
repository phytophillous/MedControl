"""Save small pictures of a random sample of test patients (after fetch_real_cases.py).

Do not take the first rows instead: the table lists patients with many exams earlier.
"""
from pathlib import Path

import pandas as pd
from PIL import Image

PATIENTS, SIDE = 120, 176
out = Path("dashboard/cases")
out.mkdir(parents=True, exist_ok=True)
table = pd.read_csv("data/real_test.csv").sample(PATIENTS, random_state=1)
for name in [*table.prior_image, *table.current_image]:
    Image.open(f"data/cache/{name}.png").resize((SIDE, SIDE), Image.LANCZOS).save(out / f"{name}.jpg", quality=62, optimize=True)
print(len(list(out.glob("*.jpg"))), "pictures")
