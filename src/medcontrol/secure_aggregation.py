"""Local BFV experiment with separate site, coordinator and trustee processes."""

from collections.abc import Sequence
from multiprocessing import get_context
from time import monotonic

from .core.schemas import Prediction, Record
from .federated import (Count, PairCounts, PairMetrics, RoundContract, SiteCohort,
                        _metrics, summarize_site)

PLAIN_MODULUS = 1032193
FIELDS = tuple(PairCounts.model_fields)
MAX_CIPHERTEXT_BYTES = 2_000_000


class SecureRoundReport(Record):
    contract: RoundContract
    counts: PairCounts
    metrics: PairMetrics
    participants: Count
    site_ciphertext_bytes: Count
    aggregate_ciphertext_bytes: Count
    public_context_bytes: Count


def _require_roster(contract, sites):
    if len(contract.expected_sites) < 3:
        raise ValueError("secure prototype requires at least three declared sites")
    if len(set(sites)) != len(sites):
        raise ValueError("duplicate site submission")
    if set(sites) != set(contract.expected_sites):
        raise ValueError("all declared sites must participate")


def _public_context(public):
    import tenseal as ts
    context = ts.context_from(public, n_threads=1)
    if context.is_private():
        raise ValueError("expected public-only context")
    return context


def _site_worker(send, contract, site, rows, public, bound):
    try:
        import tenseal as ts
        summary = summarize_site(contract, site, rows)
        if not 1 <= summary.counts.union_cases <= bound:
            raise ValueError("local cohort must be nonempty and within the bound")
        vector = [getattr(summary.counts, field) for field in FIELDS]
        ciphertext = ts.bfv_vector(_public_context(public), vector).serialize()
        send.send((site, ciphertext))
    except Exception:
        # Closing the channel signals failure without logging local input.
        return
    finally:
        send.close()


def _coordinator_worker(send, contract, messages, public):
    try:
        import tenseal as ts
        _require_roster(contract, [site for site, _ in messages])
        context = _public_context(public)
        total = None
        for _, ciphertext in messages:
            if not isinstance(ciphertext, bytes) or len(ciphertext) > MAX_CIPHERTEXT_BYTES:
                raise ValueError("invalid ciphertext size")
            value = ts.bfv_vector_from(context, ciphertext)
            if value.size() != len(FIELDS):
                raise ValueError("invalid encrypted vector length")
            total = value if total is None else total + value
        send.send(total.serialize())
    except Exception:
        return
    finally:
        send.close()


def _trustee_worker(channel, contract, bound):
    try:
        import tenseal as ts
        secret = ts.context(ts.SCHEME_TYPE.BFV, poly_modulus_degree=4096,
                            plain_modulus=PLAIN_MODULUS, n_threads=1)
        channel.send(secret.serialize(save_secret_key=False, save_galois_keys=False,
                                      save_relin_keys=False))
        sites, ciphertext = channel.recv()
        _require_roster(contract, sites)
        if not isinstance(ciphertext, bytes) or len(ciphertext) > MAX_CIPHERTEXT_BYTES:
            raise ValueError("invalid aggregate ciphertext")
        total = ts.bfv_vector_from(secret, ciphertext).decrypt()
        if len(total) != len(FIELDS) or any(
                not 0 <= value <= len(sites) * bound for value in total):
            raise ValueError("aggregate outside declared count range")
        counts = PairCounts(**dict(zip(FIELDS, total)))
        if (len(contract.class_mapping) == 2 and
                counts.same_wrong_answer != counts.both_wrong):
            raise ValueError("binary aggregate disagrees with error table")
        channel.send(counts.model_dump())
    except Exception:
        return
    finally:
        channel.close()


def secure_round(contract: RoundContract,
                 cohorts: Sequence[tuple[SiteCohort, Sequence[Prediction]]], *,
                 max_local_cases: int = 10000, timeout: float = 60) -> SecureRoundReport:
    """Run a complete synthetic round. Every failure aborts without a report.

    The calling harness supplies synthetic cohorts to spawn local site workers.
    The coordinator sees public context and encrypted vectors only. The trustee
    receives the aggregate once. This assumes honest, noncolluding parties.
    """
    import tenseal  # optional dependency; fail before starting workers if absent
    import math

    contract = RoundContract.model_validate(contract)
    sites = [SiteCohort.model_validate(site) for site, _ in cohorts]
    _require_roster(contract, sites)
    if any(not rows for _, rows in cohorts):
        raise ValueError("all local cohorts must be nonempty")
    if (type(max_local_cases) is not int or max_local_cases < 1 or
            2 * len(sites) * max_local_cases >= PLAIN_MODULUS):
        raise ValueError("declared count bound exceeds safe plaintext range")
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be positive and finite")
    ctx = get_context("spawn")
    deadline = monotonic() + timeout
    workers, channels = [], []

    def receive(connection):
        try:
            if not connection.poll(max(0, deadline - monotonic())):
                raise TimeoutError("secure round timed out")
            return connection.recv()
        except (BrokenPipeError, EOFError):
            raise RuntimeError("secure round worker failed") from None

    def start(target, args, connection):
        worker = ctx.Process(target=target, args=(connection, *args))
        worker.start()
        workers.append(worker)
        connection.close()

    try:
        trustee, child = ctx.Pipe()
        channels.extend((trustee, child))
        start(_trustee_worker, (contract, max_local_cases), child)
        public = receive(trustee)
        readers = []
        for site, (_, rows) in zip(sites, cohorts):
            reader, writer = ctx.Pipe(duplex=False)
            channels.extend((reader, writer))
            readers.append(reader)
            start(_site_worker, (contract, site, tuple(rows), public, max_local_cases), writer)
        messages = [receive(reader) for reader in readers]
        reader, writer = ctx.Pipe(duplex=False)
        channels.extend((reader, writer))
        start(_coordinator_worker, (contract, messages, public), writer)
        aggregate = receive(reader)
        trustee.send(([site for site, _ in messages], aggregate))
        counts = PairCounts.model_validate(receive(trustee))
        return SecureRoundReport(contract=contract, counts=counts, metrics=_metrics(counts),
                                 participants=len(sites),
                                 site_ciphertext_bytes=sum(len(value) for _, value in messages),
                                 aggregate_ciphertext_bytes=len(aggregate),
                                 public_context_bytes=len(public))
    finally:
        for channel in channels:
            channel.close()
        for worker in workers:
            worker.join(timeout=1)
            if worker.is_alive():
                worker.terminate()
                worker.join()
            worker.close()
