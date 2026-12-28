"""Synthetic site-to-coordinator exchange over local process IPC."""
import argparse
import json
from multiprocessing import get_context
from pathlib import Path
from secrets import token_hex

from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem

from medcontrol.core.schemas import Model, Prediction
from medcontrol.federated import RoundContract, SiteCohort, summarize_site
from medcontrol.integrity import ReplayLedger, TrustedKeyRegistry
from medcontrol.secure_messages import MAX_WIRE, open_site_summary, seal_site_summary


def _receiver(pipe, contract, site, signing_public, ledger_path):
    try:
        receiver = mlkem.MLKEM768PrivateKey.generate()
        registry = TrustedKeyRegistry()
        registry.register(site.site_id, mldsa.MLDSA65PublicKey.from_public_bytes(signing_public))
        ledger = ReplayLedger(ledger_path)
        # The trusted local harness provisions public keys across this pipe.
        pipe.send_bytes(receiver.public_key().public_bytes_raw())
        wire = pipe.recv_bytes(MAX_WIRE)
        result = open_site_summary(wire, contract=contract, site=site, recipient="coordinator",
                                   receiver_key=receiver, registry=registry, ledger=ledger)
        pipe.send({"accepted": True, "wire_bytes": len(wire), "labeled": result.counts.labeled})
    finally:
        pipe.close()


def demonstrate(ledger_path: Path, timeout: float = 30) -> dict:
    site = SiteCohort(site_id="synthetic-site", cohort_id="synthetic-cohort")
    models = (Model(agent_id="a", model_version="1"),
              Model(agent_id="b", model_version="1", role="monitor"))
    contract = RoundContract(round_id=token_hex(16), task="toy", endpoint="target",
                             first=models[0], second=models[1], class_mapping=("no", "yes"),
                             reference_definition="synthetic", expected_sites=(site,))
    rows = [Prediction(**model.model_dump(), case_id="synthetic-case", task="toy",
                       prediction=i, reference_label=0) for i, model in enumerate(models)]
    summary = summarize_site(contract, site, rows)
    signer = mldsa.MLDSA65PrivateKey.generate()
    ctx = get_context("spawn")
    sender, receiver_pipe = ctx.Pipe()
    worker = ctx.Process(target=_receiver, args=(receiver_pipe, contract, site,
                         signer.public_key().public_bytes_raw(), ledger_path))
    worker.start()
    receiver_pipe.close()
    try:
        if not sender.poll(timeout):
            raise TimeoutError("receiver key provisioning timed out")
        receiver = mlkem.MLKEM768PublicKey.from_public_bytes(sender.recv_bytes(1184))
        wire = seal_site_summary(summary, recipient="coordinator",
                                 receiver_key=receiver, signing_key=signer)
        sender.send_bytes(wire)
        if not sender.poll(timeout):
            raise TimeoutError("receiver acknowledgement timed out")
        return sender.recv()
    finally:
        sender.close()
        worker.join(timeout=1)
        if worker.is_alive():
            worker.terminate()
            worker.join()
        worker.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ledger", type=Path)
    args = parser.parse_args()
    print(json.dumps(demonstrate(args.ledger), indent=2))
