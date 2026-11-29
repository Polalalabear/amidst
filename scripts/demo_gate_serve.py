#!/usr/bin/env python3
"""Run a candidate server script for scripts/demo_gate.py with one atomic line per request error (#849).

    demo_gate_serve.py SCRIPT [ARGS...]

The standard library prints a request handler's traceback from each thread in several writes, so
concurrent errors splice into each other. Here each error is a single ``os.write``: the marker and
the exception class names of the whole cause/context chain. The server script is otherwise unchanged.
"""
import json
import os
import runpy
import socketserver
import sys
from pathlib import Path

MARK = 'GATE_REQUEST_ERROR '


def chain(error):
    names, seen = [], set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        names.append(type(error).__name__)
        error = error.__cause__ or error.__context__
    return names


def handle_error(server, request, client_address):
    os.write(2, (MARK + json.dumps({'exceptions': chain(sys.exc_info()[1])}) + '\n').encode())


def main(argv):
    if not argv:
        raise SystemExit('SERVER_SCRIPT_REQUIRED')
    script = Path(argv[0]).resolve()
    socketserver.BaseServer.handle_error = handle_error
    sys.argv = [str(script), *argv[1:]]
    sys.path.insert(0, str(script.parent))
    runpy.run_path(str(script), run_name='__main__')


if __name__ == '__main__':
    main(sys.argv[1:])
