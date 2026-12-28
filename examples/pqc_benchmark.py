"""Print local classical and post-quantum benchmark results as JSON."""
import argparse
import json

from medcontrol.crypto_benchmark import benchmark


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=30)
    parser.add_argument("--payload-size", type=int, default=1024)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.repetitions, args.payload_size), indent=2))
