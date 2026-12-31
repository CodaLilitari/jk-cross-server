"""The bridge without Wine, between a stand-in broker and an OpenDPlay guest. No game is started."""
import ctypes
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "directplay"
TOKEN = "0123456789abcdef-test"
JK = bytes.fromhex("c01306bf79ded01199c900a02476ad4b")
IDLE, DATA, JOINED, LEFT, LOST = range(5)


class Session(ctypes.Structure):
    _fields_ = [("application", ctypes.c_uint8 * 16), ("instance", ctypes.c_uint8 * 16), ("name", ctypes.c_uint16 * 96),
                ("flags", ctypes.c_uint32), ("max_players", ctypes.c_uint32), ("num_players", ctypes.c_uint32),
                ("user", ctypes.c_uint32 * 4)]


class Player(ctypes.Structure):
    _fields_ = [("id", ctypes.c_uint32), ("name", ctypes.c_uint16 * 32)]


class Event(ctypes.Structure):
    _fields_ = [("player", ctypes.c_uint32), ("recipient", ctypes.c_uint32), ("size", ctypes.c_size_t),
                ("data", ctypes.c_uint8 * 4096)]


def text(units):
    return bytes(units).decode("utf-16-le").split("\0")[0]


def entry(title="Red's room", episode="JK1MP", level="m4.jkl", password=""):
    """The 240-byte listing that the engine hands out, with recognizable numbers."""
    data = bytearray(240)
    struct.pack_into("<I", data, 16, 9)
    data[24:24 + 2 * len(title)] = title.encode("utf-16-le")
    data[88:88 + len(episode)] = episode.encode()
    data[120:120 + len(level)] = level.encode()
    data[152:152 + 2 * len(password)] = password.encode("utf-16-le")
    struct.pack_into("<5I", data, 220, 0x1234, 7, 0x100, 9, 10)
    return bytes(data)


@unittest.skipUnless(sys.platform == "linux" and shutil.which("cc"), "needs Linux and a C compiler")
class RetailBridgeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        out = Path(cls.work.name)
        flags = ["cc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-I", SOURCE / "opendplay"]
        subprocess.run([*flags, "-o", out / "retail-bridge", SOURCE / "bridge.c", SOURCE / "protocol.c",
                        SOURCE / "opendplay/opendplay.c"], check=True)
        subprocess.run([*flags, "-shared", "-fPIC", "-o", out / "guest.so", SOURCE / "opendplay/opendplay.c"], check=True)
        cls.dp = ctypes.CDLL(str(out / "guest.so"))
        cls.dp.odp_create.restype = ctypes.c_void_p
        cls.dp.odp_players.restype = ctypes.c_size_t
        for name in ("odp_find", "odp_join_start", "odp_join_poll", "odp_players", "odp_send", "odp_poll", "odp_close"):
            getattr(cls.dp, name).argtypes = [ctypes.c_void_p] + {
                "odp_find": [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p],
                "odp_join_start": [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p],
                "odp_join_poll": [ctypes.c_void_p], "odp_players": [ctypes.c_void_p, ctypes.c_size_t],
                "odp_send": [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t], "odp_poll": [ctypes.c_void_p],
                "odp_close": []}[name]

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def setUp(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            try:
                probe.bind(("", 47624))
            except OSError:
                self.skipTest("another DirectPlay host uses UDP port 47624")
        self.guests = []
        self.addCleanup(self.stop)
        listener = socket.create_server(("127.0.0.1", 0))
        self.bridge = subprocess.Popen(
            [Path(self.work.name) / "retail-bridge", "--port", str(listener.getsockname()[1]), "--pool", "3"],
            env={"JK_GATEWAY_TOKEN": TOKEN}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        listener.settimeout(5)
        self.broker = listener.accept()[0]
        listener.close()
        self.broker.settimeout(5)
        self.assertEqual(self.frame(), (1, 0, 0, TOKEN.encode()))
        self.assertEqual(self.frame()[0], 2)
        self.send(101, 0, 0, struct.pack("<I", 1))
        self.send(102, 0, 0, struct.pack("<I", 0) + entry())
        kind, _, _, ids = self.frame()
        self.assertEqual(kind, 8)
        self.pool = list(struct.unpack("<3I", ids))
        self.send(108, 0, 0, struct.pack("<I", 3))

    def stop(self):
        for guest in self.guests:
            self.dp.odp_close(guest)
        self.broker.close()
        try:
            self.bridge.wait(10)
        except subprocess.TimeoutExpired:
            self.bridge.kill()
            self.bridge.wait()
        self.bridge.stdout.close()

    def send(self, kind, src=0, dst=0, payload=b""):
        self.broker.sendall(struct.pack("<4I", 12 + len(payload), kind, src, dst) + payload)

    def frame(self):
        def read(size):
            data = b""
            while len(data) < size:
                part = self.broker.recv(size - len(data))
                self.assertTrue(part, "The bridge closed the connection")
                data += part
            return data
        while True:
            body = read(struct.unpack("<I", read(4))[0])
            kind, src, dst = struct.unpack_from("<3I", body)
            if kind != 7:  # a ping every ten seconds
                return kind, src, dst, body[12:]

    def wait(self, step, seconds=8):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            result = step()
            if result:
                return result
            time.sleep(0.002)
        self.fail("Nothing happened in time")

    def find(self, guest):
        found = Session()
        self.wait(lambda: self.dp.odp_find(guest, b"127.0.0.1", JK, ctypes.byref(found)) == 1)
        return found

    def join(self):
        guest = self.dp.odp_create()
        self.guests.append(guest)
        found, own = self.find(guest), ctypes.c_uint32()
        name = (ctypes.c_uint16 * 32)(*b"Retail Kyle")
        self.assertEqual(self.dp.odp_join_start(guest, found.instance, None, name), 0)
        self.wait(lambda: self.dp.odp_join_poll(guest, ctypes.byref(own)) == 0)
        self.assertEqual(self.frame(), (3, own.value, own.value, b""))
        self.send(103, own.value, own.value, struct.pack("<I", 0))
        return guest, own.value, found

    def event(self, guest):
        event = Event()

        def poll():
            return self.dp.odp_poll(guest, ctypes.byref(event))
        kind = self.wait(poll)
        return kind, event.player, event.recipient, bytes(event.data[:event.size])

    def roster(self, guest):
        players = (Player * 32)()
        return {p.id: text(p.name) for p in players[:self.dp.odp_players(guest, players, 32)]}

    def test_listing_and_messages_in_both_directions(self):
        guest, own, found = self.join()
        self.assertEqual(text(found.name), "Red's room:JK1MP:m4.jkl")
        self.assertEqual(list(found.user), [0x1234, 0x100, 7 | 10 << 16, 9])
        roster = self.roster(guest)
        self.assertEqual(len(roster), 5)
        self.assertEqual([roster[i] for i in self.pool], [f"Transport slot {n}" for n in (1, 2, 3)])
        host = next(i for i, name in roster.items() if name == "JK Cross Server")
        said = b"\2\0\0\0hello"
        for to, seen in ((0, 0), (host, 1), (self.pool[1], self.pool[1])):
            self.assertEqual(self.dp.odp_send(guest, to, said, len(said)), 0)
            self.assertEqual(self.frame(), (5, own, seen, said))
        for src, dst, seen in ((1, own, host), (self.pool[2], own, self.pool[2]), (1, 0, host)):
            self.send(105, src, dst, said)
            self.assertEqual(self.event(guest), (DATA, seen, dst, said))

    def test_renewed_slot_new_map_and_departures(self):
        guest, own, _ = self.join()
        old = self.pool[0]
        self.send(113, old)
        kind, src, request, payload = self.frame()
        fresh, = struct.unpack("<I", payload)
        self.assertEqual((kind, src), (10, old))
        self.assertNotIn(fresh, self.pool)
        self.send(112, old, request, payload)
        self.assertEqual(self.event(guest)[:2], (LEFT, old))
        self.assertEqual(self.event(guest)[:2], (JOINED, fresh))
        self.send(102, 0, 0, struct.pack("<I", 0) + entry(level="m2.jkl"))
        late = self.dp.odp_create()
        self.guests.append(late)
        self.wait(lambda: text(self.find(late).name).endswith(":m2.jkl"))
        # A packet for somebody who left, or from a replaced slot, is dropped.
        self.send(105, old, own, b"\2\0\0\0late")
        self.guests.remove(guest)
        self.dp.odp_close(guest)
        self.assertEqual(self.frame()[:3], (4, own, 0))
        self.send(105, 1, own, b"\2\0\0\0late")
        self.broker.shutdown(socket.SHUT_RDWR)
        self.assertEqual(self.bridge.wait(5), 0, self.bridge.stdout.read())


if __name__ == "__main__":
    unittest.main()
