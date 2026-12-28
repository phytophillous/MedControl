"""Create a synthetic team review queue using the local research API."""
import argparse
import os
from pathlib import Path

import httpx

from medcontrol import MedControl


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8000)
    args = parser.parse_args()
    token = os.environ.get("MEDCONTROL_RESEARCHER_TOKEN")
    if not token:
        raise SystemExit("Set MEDCONTROL_RESEARCHER_TOKEN.")
    data = MedControl().load_data(Path(__file__).resolve().parents[1]/"examples/predictions.csv",
                                  source="synthetic-team-demo")
    with httpx.Client(base_url=f"http://127.0.0.1:{args.port}",timeout=10,
                      trust_env=False,follow_redirects=False,
                      headers={"Authorization":"Bearer "+token}) as client:
        dataset = client.post("/datasets",json=data.model_dump(mode="json"))
        dataset.raise_for_status()
        queue = client.post("/reviews",json=dict(dataset_id=dataset.json()["id"],label="target",
                                                 agent="a",monitor="b",budget=2))
        queue.raise_for_status()
        print(queue.json()["id"])
