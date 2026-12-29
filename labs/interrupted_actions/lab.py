# SPDX-License-Identifier: MIT
"""One synthetic image review request, four ways a reply can disappear."""
import argparse
from contextlib import closing
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile

TICKET = "focus-check"
PAYLOAD = "Review telescope frame F42 for blur"
CASES = ("before", "after", "unknown", "lost-card")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()


def setup(root):
    # The queue is the entire effect. There is no external job runner.
    with closing(sqlite3.connect(root / "queue.db")) as db:
        db.execute("CREATE TABLE queue (ticket TEXT PRIMARY KEY, request TEXT NOT NULL)")
        db.commit()
    note = encode(dict(generation=1, ticket=TICKET, payload=digest(PAYLOAD.encode()),
                       state="pending"))
    with (root / "intent.json").open("xb") as file:
        file.write(note)
        file.flush()
        os.fsync(file.fileno())
    return digest(note)  # Retained by the supervisor outside the worker.


def enqueue(root, stop):
    require(stop in ("before", "after", "normal"), "Unknown injection point")
    # mode=rw refuses to create a replacement database.
    uri = (root / "queue.db").as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA cache_spill=OFF")
        db.execute("BEGIN IMMEDIATE")
        added = db.execute("INSERT INTO queue VALUES (?, ?) ON CONFLICT(ticket) DO NOTHING",
                           (TICKET, PAYLOAD)).rowcount
        row = db.execute("SELECT request FROM queue WHERE ticket=?", (TICKET,)).fetchone()
        require(row == (PAYLOAD,), "Same ticket, different request")
        if stop == "before":
            os._exit(41)
        db.commit()
        if stop == "after":
            os._exit(42)
        return added


def inspect(root, pin):
    # Never create a replacement database or write a receipt during recovery.
    try:
        note = (root / "intent.json").read_bytes()
        if digest(note) != pin or note != encode(dict(
                generation=1, ticket=TICKET, payload=digest(PAYLOAD.encode()), state="pending")):
            return "verify_only"
        uri = (root / "queue.db").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            rows = db.execute("SELECT ticket,request FROM queue").fetchall()
    except (OSError, sqlite3.Error):
        return "verify_only"
    if not rows:
        return "seek_authorization"
    return "skip" if rows == [(TICKET, PAYLOAD)] else "verify_only"


def save_confirmation(root, pin):
    require(inspect(root, pin) == "skip", "Missing evidence")
    snapshot = encode(dict(generation=2, prior=pin, ticket=TICKET, state="confirmed"))
    with (root / "saved.json").open("xb") as file:
        file.write(snapshot)
        file.flush()
        os.fsync(file.fileno())
    return digest(snapshot)


def issue_card(root, pin, confirmed, drop=False):
    snapshot = (root / "saved.json").read_bytes()
    require(inspect(root, pin) == "skip" and digest(snapshot) == confirmed,
            "Recheck intent, committed effect and checkpoint")
    require(snapshot == encode(dict(generation=2, prior=pin, ticket=TICKET, state="confirmed")),
            "Unexpected checkpoint")
    if drop:
        os._exit(43)  # The outside observer already knows generation 2 and its digest.
    return dict(generation=2, anchor=confirmed, action="skip")


def worker(sender, operation, args):
    with sender:
        sender.send(operation(*args))


def fresh(operation, *args, exit_code=0):
    # Spawn starts a clean interpreter, even on systems that default to fork.
    ctx = multiprocessing.get_context("spawn")
    receiver, sender = ctx.Pipe(duplex=False)
    process = ctx.Process(target=worker, args=(sender, operation, args))
    with receiver, sender, closing(process):
        process.start()
        sender.close()
        process.join(30)
        if process.is_alive():
            process.terminate()
            process.join()
            raise RuntimeError("Worker timed out")
        require(process.exitcode == exit_code, f"Unexpected exit {process.exitcode}")
        if exit_code == 0:
            return receiver.recv()
        try:
            receiver.recv()
        except EOFError:
            return None
        raise RuntimeError("Unexpected result from stopped worker")


def run(case):
    require(case in CASES, "Unknown case")
    with tempfile.TemporaryDirectory(prefix="focus-demo-") as name:
        root = Path(name).resolve()
        pin = setup(root)
        code = 41 if case == "before" else 42
        fresh(enqueue, root, "before" if code == 41 else "after", exit_code=code)
        queue = root / "queue.db"
        if case == "unknown":
            queue.rename(root / "unavailable.db")
        answer = fresh(inspect, root, pin)
        result = dict(case=case, worker_exit=code, decision=answer)
        if case == "unknown":
            require(not queue.exists(), "Recovery recreated missing database")
        if case == "lost-card":
            confirmed = fresh(save_confirmation, root, pin)
            saved = (root / "saved.json").read_bytes()
            fresh(issue_card, root, pin, confirmed, True, exit_code=43)
            card = fresh(issue_card, root, pin, confirmed)
            require((root / "saved.json").read_bytes() == saved, "Reissue changed checkpoint")
            require(card == dict(generation=2, anchor=confirmed, action="skip"), "Wrong card")
            result.update(card_exit=43, reissued_generation=card["generation"])
        if case == "after":
            # A deliberate duplicate is attempted solely on a disposable clone.
            clone = root / "clone"
            clone.mkdir()
            shutil.copyfile(queue, clone / "queue.db")
            result["clone_added"] = fresh(enqueue, clone, "normal")
            require(result["clone_added"] == 0, "Unexpected duplicate")
            with closing(sqlite3.connect((clone / "queue.db").as_uri() + "?mode=ro", uri=True)) as db:
                require(db.execute("SELECT ticket,request FROM queue").fetchall()
                        == [(TICKET, PAYLOAD)], "Unexpected queue contents")
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    for case in ([args.case] if args.case else CASES):
        print(json.dumps(run(case), sort_keys=True))


if __name__ == "__main__":
    main()
