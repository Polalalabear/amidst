"""Private, temporary PostgreSQL experiment. Only synthetic metadata."""

import datetime as dt
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import psycopg

HERE = Path(__file__).resolve().parent
START = dt.datetime(2026, 1, 2, tzinfo=dt.timezone.utc)
QUERY = (HERE / "lookup.sql").read_text()
N_CAM = 1024
READERS, SAMPLES = 4, 500
INGEST = """
WITH claimed AS (
    INSERT INTO ingest_key
    SELECT 1, cam, 1, i, '2026-01-02 00:00:00+00'::timestamptz + i * interval '2s',
           sha256(convert_to(cam::text||'/'||i::text,'UTF8'))
    FROM generate_series(%s::int, %s::int) i CROSS JOIN generate_series(1,%s::int) cam
    ON CONFLICT DO NOTHING RETURNING *
)
INSERT INTO segment
SELECT site_id,camera_id,stream_epoch,seq,begin_at,begin_at+interval '2 seconds',
       'example/'||camera_id||'/'||seq,1,sha256
FROM claimed;
"""


def params(camera, at, length=10):
    return dict(site=1, camera=camera, t0=at, t1=at + dt.timedelta(seconds=length))


def run(folder):
    db = folder / "data"
    # No network listener or connection to existing clusters.
    opt = f"-c listen_addresses='' -c unix_socket_directories={folder} -p 55439"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}

    def command(*args):
        subprocess.run(args, check=True, env=env, stdout=subprocess.DEVNULL, cwd=folder)

    command("initdb", "-U", "bench", "-D", db, "-E", "UTF8", "--locale=C", "-A", "trust")
    command("pg_ctl", "-D", db, "-l", folder / "log", "-o", opt, "-w", "start")
    try:

        def connect():
            return psycopg.connect(
                host=str(folder),
                port=55439,
                dbname="postgres",
                user="bench",
                autocommit=True,
                options="-c timezone=UTC",
            )

        with connect() as c:
            c.execute((HERE / "segment-index.sql").read_text())
            ver = c.execute("SHOW server_version").fetchone()[0]
            # A gap across midnight and a late arrival. Pre-roll crosses a partition.
            c.execute("""INSERT INTO segment SELECT 1,0,1,s,
                '2026-01-01 23:59:59+00'::timestamptz+s*interval '2s',
                '2026-01-02 00:00:01+00'::timestamptz+s*interval '2s',
                'trial/'||s,1,sha256(s::text::bytea) FROM (VALUES (0),(2)) t(s)""")

            def seq(at, n):
                q = params(0, START + dt.timedelta(seconds=at), n)
                return [r[1] for r in c.execute(QUERY, q)]

            assert seq(0, 5) == [0, 2] and seq(1, 2) == [] and seq(3, 2) == [2]
            c.execute("""INSERT INTO segment VALUES
                (1,0,1,1,'2026-01-02 00:00:01+00','2026-01-02 00:00:03+00',
                 'trial/1',1,sha256('1'::bytea))""")
            assert seq(0, 5) == [0, 1, 2] and seq(1, 2) == [1]
            start = time.perf_counter()
            for i in range(0, 900, 25):
                assert c.execute(INGEST, (i, i + 24, N_CAM)).rowcount == 25 * N_CAM
            preload = time.perf_counter() - start
            assert c.execute(INGEST, (0, 0, N_CAM)).rowcount == 0
            c.execute("ANALYZE segment")
            plan = c.execute(
                "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + QUERY,
                params(17, START + dt.timedelta(seconds=311)),
            ).fetchone()[0]
        gate = Barrier(READERS + 1, timeout=20)

        def reader(seed):
            samples = []
            rng = random.Random(seed)
            with connect() as c:
                gate.wait()
                for _ in range(SAMPLES):
                    off = rng.randrange(0, 1791)
                    p = params(rng.randrange(1, N_CAM + 1), START + dt.timedelta(seconds=off))
                    t = time.perf_counter_ns()
                    rows = c.execute(QUERY, p).fetchall()
                    samples.append((time.perf_counter_ns() - t) / 1e6)
                    assert [r[1] for r in rows] == list(range(off // 2, (off + 11) // 2))
            return samples

        def writer():
            with connect() as c:
                gate.wait()
                t = time.perf_counter()
                for i in range(900, 960):
                    assert c.execute(INGEST, (i, i, N_CAM)).rowcount == N_CAM
                return time.perf_counter() - t

        with ThreadPoolExecutor(max_workers=READERS + 1) as pool:
            reads = [pool.submit(reader, i) for i in range(READERS)]
            write = pool.submit(writer)
            samples = sorted(s for f in reads for s in f.result())
            write_time = write.result()
        with connect() as c:
            n = c.execute("SELECT count(*) FROM segment WHERE camera_id>0").fetchone()[0]
            assert n == N_CAM * 960
            size = c.execute("""SELECT sum(pg_total_relation_size(x::regclass))
                             FROM unnest(array['seg_d1','seg_d2','ingest_key']) x""").fetchone()[0]
        return dict(
            pg=ver,
            n_cam=N_CAM,
            rows=n,
            preload_s=round(preload, 3),
            readers=READERS,
            samples=len(samples),
            ingest_rows=N_CAM * 60,
            ingest_s=round(write_time, 4),
            ingest_rows_per_s=round(N_CAM * 60 / write_time),
            index_and_tables_bytes=int(size),
            latency_ms={
                f"p{k}": round(samples[math.ceil(len(samples) * k / 100) - 1], 4)
                for k in (50, 95, 99)
            },
            plan=plan,
        )
    finally:
        command("pg_ctl", "-D", db, "-m", "fast", "-w", "stop")


if __name__ == "__main__":
    if not all(shutil.which(x) for x in ("pg_ctl", "initdb")):
        raise SystemExit("Install PostgreSQL server tools first.")
    if any(k in os.environ for k in ("PGSERVICE", "PGHOSTADDR")):
        raise SystemExit("Use an isolated shell without PGSERVICE and PGHOSTADDR.")
    with tempfile.TemporaryDirectory(prefix="amidst-seg-", dir="/tmp") as d:
        print(json.dumps(run(Path(d).resolve()), indent=2))
