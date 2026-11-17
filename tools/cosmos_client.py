"""Small autonomous Chaos Cosmos client, through the owner's own local Cosmos service (stdlib only).

Cosmos (installed with V-Ray/Enscape) runs a local gRPC-web server for its own window; address in
%LOCALAPPDATA%\\Chaos\\Cosmos\\runtime.json. Calls used: PackagesAPI/FindPackages, FindPackageById, DownloadPackage,
ApplicationStateAPI/GetApplicationState + ChangeWorkingDirectory.
Never called: PaymentsAPI/* (spends credits), ImportAPI/* (places into the open SketchUp), AccountsAPI. No sign-in, no EULA click.
EULA: piece by piece only. One asset per download call, no crawling.

  py tools/cosmos_client.py search "boucle bench" [--material] [--limit 8]
  py tools/cosmos_client.py download <id> [--revision N]
  py tools/cosmos_client.py dir | restore     # show / restore Cosmos' previous working directory
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import struct
import sys
import time
import urllib.request

DL_ROOT = r"A:\SKETCHUP\Cosmos"
PKG_DIR = os.path.join(DL_ROOT, "Packages")
STATE = os.path.join(DL_ROOT, "cosmos_workdir.json")
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
SERVICE = "content.v1beta2."
# Package.PackageAvailabilityStatus, read from the descriptor embedded in cbservice.exe
AVAIL = {0: "INVALID", 1: "READY_TO_PURCHASE", 2: "READY_TO_DOWNLOAD", 3: "READY_TO_IMPORT", 4: "DOWNLOADING",
         5: "UNABLE_TO_DOWNLOAD", 6: "READY_TO_UPDATE", 7: "CREATING"}
BAD_STATUS = ("READY_TO_PURCHASE", "UNABLE_TO_DOWNLOAD", "INVALID", "PERMISSION_DENIED")
# FindPackages tag filter (mode 2) EXCLUDES the tag: exclude 38 "Materials" -> models, exclude 1 "3D Models" -> materials.
EXCLUDE_TAG = {"model": 38, "material": 1}


# ---------------- protobuf by hand ----------------
def vi(n: int) -> bytes:
    out = bytearray()
    while True:
        c = n & 0x7F
        n >>= 7
        if n:
            out.append(c | 0x80)
        else:
            out.append(c)
            return bytes(out)


def fld(f: int, payload) -> bytes:
    if isinstance(payload, str):
        payload = payload.encode()
    return vi(f << 3 | 2) + vi(len(payload)) + payload


def fv(f: int, v: int) -> bytes:
    return vi(f << 3) + vi(v)


def read_varint(s: bytes, i: int):
    v = sh = 0
    while True:
        c = s[i]
        i += 1
        v |= (c & 0x7F) << sh
        sh += 7
        if c < 0x80:
            return v, i


def parse(s: bytes):
    """[(field, wire, value)]: int for wire 0/1/5, bytes for wire 2. Stops quietly at garbage."""
    out, i = [], 0
    try:
        while i < len(s):
            key, i = read_varint(s, i)
            f, t = key >> 3, key & 7
            if f == 0:
                break
            if t == 0:
                v, i = read_varint(s, i)
            elif t == 1:
                v, i = struct.unpack_from("<Q", s, i)[0], i + 8
            elif t == 5:
                v, i = struct.unpack_from("<I", s, i)[0], i + 4
            elif t == 2:
                n, i = read_varint(s, i)
                if i + n > len(s):
                    break
                v, i = s[i:i + n], i + n
            else:
                break
            out.append((f, t, v))
    except (IndexError, struct.error):
        pass
    return out


def get(msg, *path):
    """First value at a nested field path, or None."""
    cur = msg
    for f in path:
        if not isinstance(cur, (bytes, bytearray)):
            return None
        cur = next((v for ff, _, v in parse(cur) if ff == f), None)
        if cur is None:
            return None
    return cur


def all_of(msg: bytes, f: int):
    return [v for ff, _, v in parse(msg) if ff == f]


def text(b) -> str:
    return b.decode("utf-8", "replace") if isinstance(b, (bytes, bytearray)) else ""


def is_text(b) -> bool:
    try:
        t = b.decode("utf-8")
    except (UnicodeDecodeError, AttributeError):
        return False
    return bool(t) and all(c.isprintable() or c in "\n\r\t" for c in t)


def _consumed(v: bytes) -> bool:
    """True when v parses cleanly as one whole protobuf message."""
    i = 0
    try:
        while i < len(v):
            key, i = read_varint(v, i)
            t = key & 7
            if key >> 3 == 0:
                return False
            if t == 0:
                _, i = read_varint(v, i)
            elif t == 1:
                i += 8
            elif t == 5:
                i += 4
            elif t == 2:
                n, i = read_varint(v, i)
                i += n
            else:
                return False
        return i == len(v)
    except IndexError:
        return False


def walk_strings(msg: bytes, depth=0):
    for f, t, v in parse(msg):
        if t == 2:
            if is_text(v):
                yield text(v)
            elif depth < 6 and _consumed(v):
                yield from walk_strings(v, depth + 1)


# ---------------- gRPC-web text transport ----------------
def port() -> int:
    p = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Chaos", "Cosmos", "runtime.json")
    with open(p) as f:
        return int(json.load(f)["servers"]["http"]["port"])


def frame(body: bytes) -> bytes:
    return b"\x00" + struct.pack(">I", len(body)) + body


def unframe(raw: bytes) -> list[bytes]:
    """Data-frame messages of a gRPC-web reply; raises on a non-zero grpc-status trailer."""
    msgs, i = [], 0
    while i + 5 <= len(raw):
        flag, n = raw[i], struct.unpack(">I", raw[i + 1:i + 5])[0]
        data = raw[i + 5:i + 5 + n]
        i += 5 + n
        if flag & 0x80:
            m = re.search(rb"grpc-status:\s*(\d+)", data)
            if m and m.group(1) != b"0":
                msg = re.search(rb"grpc-message:\s*([^\r\n]*)", data)
                raise RuntimeError(f"grpc-status {m.group(1).decode()}: {msg.group(1).decode() if msg else ''}")
        else:
            msgs.append(data)
    return msgs


def call(method: str, body: bytes, timeout=30) -> list[bytes]:
    req = urllib.request.Request(
        f"http://127.0.0.1:{port()}/{SERVICE}{method}", data=base64.b64encode(frame(body)),
        headers={"content-type": "application/grpc-web-text", "x-grpc-web": "1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return unframe(base64.b64decode(r.read()))


# ---------------- requests (field numbers from the descriptors embedded in cbservice.exe) ----------------
def find_request(query: str, size: int, kind: str = "model") -> bytes:
    """FindPackages body, same layout as the browser's (and extension/architect_ai/cosmos.rb) plus the tag filter."""
    q = fld(1, fv(1, 1) + fld(3, fv(1, 1) + fld(2, fv(1, 1) + fld(3, query)))
            + fld(3, fv(1, 1) + fld(2, fv(1, 2) + fv(2, EXCLUDE_TAG[kind]))))
    return fld(1, q + fld(3, b"\x01")) + fld(2, fv(1, 2) + fv(2, 2)) + fld(3, fv(2, size))


def id_request(pid: str, revision: int | None = None) -> bytes:  # FindPackageById: id=1, revision_number=2
    return fld(1, pid) + (fv(2, revision) if revision else b"")


def download_request(pid: str, revision: int | None = None) -> bytes:  # DownloadPackageRequest: id=1, rev=2, return_meta=3
    return id_request(pid, revision) + fv(3, 1)


# ---------------- replies ----------------
def describe(pk: bytes) -> dict:
    """Package: 1 visibility, 2 availability, 3 identification{1 id}, 4 details{1 name, 4 short_description,
    6 preview_images{1 path}, 7 tags{3{1 name}}, 8 current_revision{1 number}, 10 size, 15 paid}."""
    info = get(pk, 4) or b""
    avail = next((v for f, t, v in parse(pk) if f == 2 and t == 0), 0)
    rev = next((v for f, t, v in parse(get(info, 8) or b"") if f == 1 and t == 0), 0)
    tags = [n for n in (text(get(v, 3, 1)) for v in all_of(info, 7)) if n]
    previews = [text(get(v, 1)) for v in all_of(info, 6)]
    num = lambda f: next((v for ff, t, v in parse(info) if ff == f and t == 0), 0)  # noqa: E731
    return {"id": text(get(pk, 3, 1)), "name": text(get(info, 1)), "revision": rev,
            "thumbnail_url": previews[0] if previews else "",  # path on Cosmos' CDN, not a full URL
            "tags": tags, "availability": AVAIL.get(avail, str(avail)), "paid": bool(num(15)),
            "enscape_only": "Enscape3D" in tags, "size_bytes": num(10), "description": text(get(info, 4))[:200]}


def is_free(d: dict) -> bool:
    return d["availability"] not in BAD_STATUS and not d.get("paid")


def _find(query: str, kind: str, limit: int) -> list[dict]:
    out = []
    for m in call("PackagesAPI/FindPackages", find_request(query, limit, kind)):
        out += [describe(v) for f, t, v in parse(m) if f == 1 and t == 2]
    return [d for d in out if d["id"] and ("Materials" in d["tags"]) == (kind == "material")]


def search(query: str, kind: str = "model", limit: int = 12) -> list[dict]:
    """Free packages for the query (READY_TO_PURCHASE / paid / denied dropped). Cosmos ANDs the words, so a
    multi-word query with no hit falls back to one call per word, ranked by how many words a package matches."""
    if kind not in EXCLUDE_TAG:
        raise ValueError("kind must be 'model' or 'material'")
    limit = max(1, min(int(limit), 50))
    found = _find(query, kind, limit)
    words = [w for w in re.findall(r"\w+", query.lower()) if len(w) > 2]
    if not found and len(words) > 1:
        seen = {}
        for w in words:
            for d in _find(w, kind, 30):
                seen[d["id"]] = d
        found = sorted(seen.values(), key=lambda d: -sum(w in (d["name"] + " ".join(d["tags"])).lower() for w in words))
    return [d for d in found if is_free(d)][:limit]


def by_id(pid: str, revision: int | None = None) -> dict | None:
    for m in call("PackagesAPI/FindPackageById", id_request(pid, revision)):
        pk = get(m, 1)
        if pk:
            return describe(pk)
    return None


# ---------------- working directory (owner rule: downloads never on C:) ----------------
def current_dir() -> str | None:
    """ConfigurationInfo.working_directory (the Packages folder) from GetApplicationState."""
    for m in call("ApplicationStateAPI/GetApplicationState", b""):
        for s in walk_strings(m):
            if re.match(r"^[A-Za-z]:\\.*Packages$", s):
                return s
    return None


def ensure_dir():
    """Point Cosmos at A:\\SKETCHUP\\Cosmos\\Packages. The first previous dir is kept in STATE for restore_dir()."""
    os.makedirs(PKG_DIR, exist_ok=True)
    cur = current_dir()
    if cur and os.path.normcase(cur) == os.path.normcase(PKG_DIR):
        return cur, False
    if not os.path.exists(STATE):
        with open(STATE, "w") as f:
            json.dump({"previous": cur, "set_to": PKG_DIR, "at": time.strftime("%Y-%m-%d %H:%M:%S")}, f, indent=1)
    call("ApplicationStateAPI/ChangeWorkingDirectory", fld(1, DL_ROOT))  # Cosmos appends \Packages itself
    for _ in range(10):  # the switch is applied asynchronously
        if os.path.normcase(current_dir() or "") == os.path.normcase(PKG_DIR):
            return cur, True
        time.sleep(0.5)
    raise RuntimeError("Cosmos did not switch to the A: working directory; not downloading")


def restore_dir():
    with open(STATE) as f:
        prev = json.load(f)["previous"]
    call("ApplicationStateAPI/ChangeWorkingDirectory", fld(1, re.sub(r"[\/]Packages$", "", prev)))
    return prev


# ---------------- download ----------------
def snapshot(root: str) -> dict:
    return {os.path.join(d, n): (os.path.getmtime(os.path.join(d, n)), os.path.getsize(os.path.join(d, n)))
            for d, _, fs in os.walk(root) for n in fs}


def download(pid: str, revision: int | None = None, wait: int = 240) -> list[str]:
    """Download ONE free package into A:\\SKETCHUP\\Cosmos\\Packages; returns the files that appeared/changed."""
    if not UUID.match(pid):
        raise ValueError("id must be a Cosmos package UUID")
    d = by_id(pid, revision)
    if d is None:
        raise LookupError("package not found")
    if not is_free(d):
        raise PermissionError(f"not downloading: availability {d['availability']}, paid={d['paid']}")
    ensure_dir()
    before = snapshot(PKG_DIR)
    try:
        call("PackagesAPI/DownloadPackage", download_request(pid, revision or d["revision"]), timeout=wait)
    except RuntimeError as e:
        if "grpc-status 6" not in str(e):  # 6 = already downloaded: nothing new to report
            raise
        return []
    t0, last, stable = time.time(), before, 0
    while time.time() - t0 < wait:
        time.sleep(2)
        st = (by_id(pid) or {}).get("availability")
        cur = snapshot(PKG_DIR)
        stable = stable + 1 if cur == last else 0
        last = cur
        if st == "UNABLE_TO_DOWNLOAD":
            raise RuntimeError("Cosmos reports UNABLE_TO_DOWNLOAD")
        if st == "READY_TO_IMPORT" and stable >= 1:
            break
    return sorted(p for p, v in last.items() if before.get(p) != v)


# ---------------- import into OUR OWN hidden scratch SketchUp (never the owner's open model) ----------------
# tools/cosmos_scratch_host.ps1 starts SketchUp on the hidden desktop with tools/cosmos_import_host.rb; that host writes its
# pid to SCRATCH/host_status.json. Import is sent only to the importer whose process_id equals that pid.
SCRATCH = os.path.join(DL_ROOT, "scratch")
MODELS = os.path.join(DL_ROOT, "models")


def _host_status() -> dict:
    with open(os.path.join(SCRATCH, "host_status.json")) as f:
        return json.load(f)


def scratch_importer() -> bytes:
    """Raw ImporterInfo of the importer owned by our scratch SketchUp; refuses unless exactly one matches."""
    pid = _host_status()["pid"]
    hits = []
    for m in call("ImportAPI/ListImporters", b""):
        for f, t, v in parse(m):
            info = get(v, 1)
            if info and next((x for ff, _, x in parse(info) if ff == 3), None) == pid:
                hits.append(info)
    if len(hits) != 1:
        raise RuntimeError(f"expected exactly one importer for our scratch SketchUp (pid {pid}), found {len(hits)}; not importing")
    return hits[0]


def _cmd(cmd: dict, wait: int = 120) -> dict:
    cf = os.path.join(SCRATCH, "cmd.json")
    open(cf, "w").write(json.dumps(cmd))
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(2)
        if not os.path.exists(cf):
            time.sleep(1)
            st = _host_status()
            if st.get("done") == cmd["action"] or "error" in st:
                return st
    raise TimeoutError("scratch SketchUp did not answer")


def import_to_skp(pid: str, name: str, revision: int | None = None, wait: int = 180) -> dict:
    """Download (if needed) and import ONE package into the scratch SketchUp, take the definition V-Ray creates (placement tool is cancelled), centre it on z=0,
    save A:/SKETCHUP/Cosmos/models/<name>.skp (+ .png). Returns the host's result dict."""
    d = by_id(pid, revision)
    if d is None or not is_free(d):
        raise PermissionError("not free/available")
    download(pid, revision)
    imp = scratch_importer()
    os.makedirs(MODELS, exist_ok=True)
    r = call("ImportAPI/Import", fld(1, imp) + fld(2, pid) + fv(3, revision or d["revision"]), timeout=wait)
    status = next((v for f, t, v in parse(r[0]) if f == 1), 0) if r else 0
    if status != 1:
        raise RuntimeError(f"Import refused: status {status}: {text(get(r[0], 2)) if r else ''}")
    t0 = time.time()
    while time.time() - t0 < wait:  # the placement is asynchronous inside SketchUp
        st = _cmd({"action": "probe"}, 30)
        if d["name"] in st.get("definitions", []):
            break
        time.sleep(3)
    out = os.path.join(MODELS, name + ".skp")
    st = _cmd({"action": "save", "def": d["name"], "name": name, "out": out.replace("\\", "/")}, wait)
    if "error" in st:
        raise RuntimeError(st["error"])
    return st["result"]



def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--material", action="store_true")
    s.add_argument("--limit", type=int, default=8)
    dl = sub.add_parser("download")
    dl.add_argument("id")
    dl.add_argument("--revision", type=int)
    im = sub.add_parser("import", help="download + import into our hidden scratch SketchUp, save models/<name>.skp")
    im.add_argument("id")
    im.add_argument("name")
    sub.add_parser("dir")
    sub.add_parser("restore")
    a = ap.parse_args(argv)
    if a.cmd == "search":
        for d in search(a.query, "material" if a.material else "model", a.limit):
            print(json.dumps(d, ensure_ascii=False))
    elif a.cmd == "download":
        for p in download(a.id, a.revision):
            print(p)
    elif a.cmd == "import":
        print(json.dumps(import_to_skp(a.id, a.name), indent=1))
    elif a.cmd == "restore":
        print(restore_dir())
    else:
        print(json.dumps({"current": current_dir(), "state_file": STATE}))


if __name__ == "__main__":
    sys.exit(main())
