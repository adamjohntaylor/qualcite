#!/usr/bin/env python3
"""wall.py - the wall round Gatehouse (docs/DESIGN-history.md section 18).

Gatehouse is the one part of Qualcite that may reach an outside AI. This file
keeps it to what it was given. Once the wall is up, for as long as Gatehouse
runs, Python itself refuses:

  FILES     reading a file or listing a folder anywhere but Gatehouse's own
            program folder, the project's AI export folder, Gatehouse's own
            folder in the project, its settings folder, and Python's own files;
            reading or writing, in the folders it was given, a file that is also
            a file somewhere else under another name (a hard link; since 6.4.0);
            writing, making, renaming or removing anything anywhere but the
            gatehouse's own folder in the project and its settings folder.
  ADDRESSES looking up or connecting to any address but the one in the
            gatehouse's settings; listening anywhere but 127.0.0.1.
  PROGRAMS  starting any other program.

How: an audit hook (sys.addaudithook), which Python calls before each of those
acts and which cannot be taken away again in the same run. It is by
construction, not by the operating system: both programs run under the same
Windows account (the design says so, and says what would enforce it).

A refusal raises Refused and is counted. The count is all that is kept: no
path and no address is written anywhere. Standard library only; this file
imports nothing of Qualcite's.
"""
import ipaddress
import os
import socket
import sys
import threading

sys.dont_write_bytecode = True

LOCAL_HOSTS = ("127.0.0.1", "::1", "localhost")


class Refused(PermissionError):
    """The wall said no. The message is plain language and names no path."""


_S = {"up": False, "read": (), "write": (), "given": (), "host": "", "port": 0, "ips": frozenset(), "refused": 0}
_BUSY = threading.local()
_LOCK = threading.Lock()

_WRITE_FLAGS = 0
for _name in ("O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC", "O_APPEND"):
    _WRITE_FLAGS |= getattr(os, _name, 0)

# What is never done by Gatehouse at all.
_NEVER = {"subprocess.Popen": "starting another program", "os.system": "starting another program",
          "os.exec": "starting another program", "os.posix_spawn": "starting another program",
          "os.spawn": "starting another program", "os.startfile": "opening a file with another program",
          "os.fork": "starting another program", "webbrowser.open": "opening a browser",
          "os.symlink": "making a link", "os.link": "making a link",
          "socket.gethostbyname": "looking up an address", "socket.gethostbyaddr": "looking up an address",
          "socket.sendto": "sending to an address", "socket.sendmsg": "sending to an address",
          "urllib.Request": "asking for a web address", "ftplib.connect": "connecting to an address",
          "smtplib.connect": "connecting to an address"}
_READS = ("os.listdir", "os.scandir")
_WRITES = ("os.mkdir", "os.remove", "os.rmdir", "os.chmod", "os.truncate", "os.utime", "os.chown")


def norm(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(os.fsdecode(path))))


def inside(path, root):
    """True if path is root or anything within it. Both already normed."""
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def _own_python():
    """Where Python keeps its own files: read when a module is first used."""
    places = {sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix,
              os.path.dirname(os.__file__), os.path.dirname(sys.executable)}
    return tuple(sorted(norm(p) for p in places if p))


def _refuse(what):
    with _LOCK:
        _S["refused"] += 1
    raise Refused("The wall round Gatehouse refused: %s." % what)


def _path_ok(path, writing):
    if path is None or isinstance(path, int):
        return True                                  # a file already open, or none named
    try:
        p = norm(path)
    except (TypeError, ValueError):
        return False
    if p == norm(os.devnull):
        return True
    roots = _S["write"] if writing else _S["read"] + _S["write"]
    if not any(inside(p, r) for r in roots):
        return False
    if any(inside(p, r) for r in _S["given"]):
        # 6.4.0: a file in a folder Gatehouse was given that is also a file somewhere else under
        # another name (a hard link) has no other path to tell it by. No file of Qualcite's or of
        # Gatehouse's own is one, so it is refused. (Python's own files are not looked at so.)
        try:
            if os.stat(p).st_nlink > 1 and os.path.isfile(p):
                return False
        except OSError:
            pass                                     # not there yet: it is being made
    return True


def _hook(event, args):
    if not _S["up"] or getattr(_BUSY, "on", False):
        return
    _BUSY.on = True
    try:
        if event == "open":
            path, mode, flags = (tuple(args) + (None, None, None))[:3]
            writing = bool(mode and any(c in str(mode) for c in "wax+")) or bool((flags or 0) & _WRITE_FLAGS)
            if not _path_ok(path, writing):
                _refuse("writing a file outside Gatehouse's own folders" if writing
                        else "opening a file outside the folders Gatehouse was given")
        elif event in _READS:
            if not _path_ok(args[0] if args else None, False):
                _refuse("listing a folder outside the folders Gatehouse was given")
        elif event in _WRITES:
            if not _path_ok(args[0] if args else None, True):
                _refuse("changing something outside Gatehouse's own folders")
        elif event in ("os.rename", "shutil.move", "shutil.copyfile", "shutil.copytree"):
            if not (_path_ok(args[0], event != "shutil.copyfile" and event != "shutil.copytree")
                    and _path_ok(args[1], True)):
                _refuse("moving or copying a file outside Gatehouse's own folders")
        elif event == "shutil.rmtree":
            if not _path_ok(args[0], True):
                _refuse("removing a folder outside Gatehouse's own folders")
        elif event == "socket.getaddrinfo":
            host = str(args[0] or "").lower()
            if not _S["host"] or (host != _S["host"] and host.split("%")[0] not in _S["ips"]):
                _refuse("looking up an address that is not the one in its settings")
        elif event == "socket.connect":
            address = args[1]
            ip = str(address[0]).split("%")[0] if isinstance(address, tuple) else ""
            if not (isinstance(address, tuple) and ip in _S["ips"] and int(address[1]) == _S["port"]):
                _refuse("connecting to an address that is not the one in its settings")
        elif event == "socket.bind":
            address = args[1]
            if not (isinstance(address, tuple) and str(address[0]) == "127.0.0.1"):
                _refuse("listening anywhere but on this computer")
        elif event in _NEVER:
            _refuse(_NEVER[event])
    finally:
        _BUSY.on = False


def raise_wall(read=(), write=()):
    """Put the wall up. `read`: folders that may be read. `write`: folders that may be
    read and written. Python's own files may always be read. Once up, it stays up."""
    with _LOCK:
        _S["read"] = tuple(norm(p) for p in read) + _own_python()
        _S["write"] = tuple(norm(p) for p in write)
        _S["given"] = tuple(norm(p) for p in read) + _S["write"]
        first = not _S["up"]
        _S["up"] = True
    if first:
        sys.addaudithook(_hook)


def set_address(host, port):
    """The one address Gatehouse may reach: the host and port of its settings.
    An address looked up before this is forgotten."""
    with _LOCK:
        _S["host"], _S["port"], _S["ips"] = str(host or "").lower(), int(port or 0), frozenset()


def lookup():
    """Look the one address up, remember where it leads, and return the place to
    connect to. A host that names this computer must lead to this computer."""
    host, port = _S["host"], _S["port"]
    if not host:
        raise Refused("Gatehouse has no address in its settings.")
    try:
        found = sorted({a[4][0].split("%")[0] for a in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})
    except OSError as err:
        raise Refused("The address in Gatehouse's settings could not be looked up: %s" % err)
    if not found:
        raise Refused("The address in Gatehouse's settings leads nowhere.")
    if host in LOCAL_HOSTS and not all(ipaddress.ip_address(ip).is_loopback for ip in found):
        raise Refused("Refused: %s does not lead to this computer." % host)
    with _LOCK:
        _S["ips"] = frozenset(found)
    four = [ip for ip in found if ":" not in ip]
    return (four or found)[0], port


def refused():
    """How many things the wall has refused since it went up. A whole number."""
    return _S["refused"]


def is_up():
    return _S["up"]
