"""Compile native/red_tactics_v2.inc on Linux and verify bit-exact Python<->C integer parity."""
import hashlib
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bots.brain_v2 import HID_DIM, IN_DIM, NUM_HEADS, TacticsV2Model


class NativeRedTacticsV2(unittest.TestCase):
    def test_bit_exact_cross_language_parity_and_rejection(self):
        source = Path(__file__).resolve().parents[1]
        rng = random.Random(20261128)
        model = TacticsV2Model(
            center=[rng.randint(-1000, 5000) for _ in range(IN_DIM)],
            scale=[rng.randint(1, 2000) for _ in range(IN_DIM)],
            b1=[rng.randint(-33554432, 33554432) for _ in range(HID_DIM)],
            w1=[[rng.randint(-16384, 16384) for _ in range(IN_DIM)] for _ in range(HID_DIM)],
            b2=[rng.randint(-33554432, 33554432) for _ in range(NUM_HEADS)],
            w2=[[rng.randint(-16384, 16384) for _ in range(HID_DIM)] for _ in range(NUM_HEADS)],
        )
        raw = model.encode()
        digest = model.sha256()
        self.assertEqual(TacticsV2Model.decode(raw), model)

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            c_src = tmp / "test_v2.c"
            exe = tmp / "test_v2"
            wpath = tmp / "tactics_v2.weights"
            c_src.write_text(
                '#define RED_TACTICS_V2_TEST\n'
                '#include "red_tactics_v2.inc"\n'
                'int main(int argc, char **argv) {\n'
                '    RedTacticsV2 net; char digest[65]; int x[RED_V2_IN]; int64_t out[RED_V2_HEADS];\n'
                '    if (argc != 3 || !RedV2_Load(argv[1], argv[2], &net, digest)) return 2;\n'
                '    while (scanf("%d", &x[0]) == 1) {\n'
                '        for (int i = 1; i < RED_V2_IN; ++i) if (scanf("%d", &x[i]) != 1) return 3;\n'
                '        RedV2_Forward(&net, x, out);\n'
                '        printf("%" PRId64 " %" PRId64 " %" PRId64 " %" PRId64 "\\n", out[0], out[1], out[2], out[3]);\n'
                '    }\n'
                '    return 0;\n'
                '}\n'
            )
            subprocess.run(
                ["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-I", str(source), str(c_src), "-lcrypto", "-o", str(exe)],
                check=True,
            )
            wpath.write_bytes(raw)
            observations = [
                [0] * IN_DIM,
                list(model.center),
                [2147483647] * IN_DIM,
                [-2147483648] * IN_DIM,
            ] + [[rng.randint(-10000, 20000) for _ in range(IN_DIM)] for _ in range(400)]

            inp = "".join(" ".join(map(str, x)) + "\n" for x in observations)
            res = subprocess.run([str(exe), str(wpath), digest], input=inp, text=True, capture_output=True, check=True)
            c_rows = [[int(tok) for tok in line.split()] for line in res.stdout.strip().splitlines()]
            py_rows = [model.forward_logits(x) for x in observations]
            self.assertEqual(py_rows, c_rows)

            # Wrong SHA-256 rejected
            self.assertEqual(subprocess.run([str(exe), str(wpath), "0" * 64]).returncode, 2)
            # Corrupt / truncated / zero-scale / wrong-dim / null-byte payloads rejected
            bad_payloads = [
                raw + b" 0",
                raw + b"\x00",
                raw[:-12],
                raw.replace(b"RED_TACTICS_V2 16 24 4", b"RED_TACTICS_V2 15 24 4", 1),
                b"x" * 33000,
            ]
            for bad in bad_payloads:
                wpath.write_bytes(bad)
                bad_sha = hashlib.sha256(bad).hexdigest()
                self.assertEqual(subprocess.run([str(exe), str(wpath), bad_sha]).returncode, 2)


if __name__ == "__main__":
    unittest.main()
