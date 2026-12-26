"""trcall: retry any terminal command.  Example: trcall -r 3 -t 10 -- curl -f URL"""
import argparse
import subprocess
import sys
import time


def main(argv=None):
    parser = argparse.ArgumentParser(prog="trcall", description=__doc__)
    parser.add_argument("-r", "--retries", type=int, default=3)
    parser.add_argument("-d", "--delay", type=float, default=1.0)
    parser.add_argument("-t", "--timeout", type=float, default=None)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command or args.retries < 0 or args.delay < 0:
        parser.error("give a command, with retries and delay >= 0")

    wait = args.delay
    for attempt in range(args.retries + 1):
        try:
            code = subprocess.run(command, timeout=args.timeout).returncode
        except subprocess.TimeoutExpired:
            code = 124
        except FileNotFoundError:
            print(f"trcall: command not found: {command[0]}", file=sys.stderr)
            return 127
        except PermissionError:
            print(f"trcall: permission denied: {command[0]}", file=sys.stderr)
            return 126
        if code == 0 or attempt == args.retries:
            return code
        print(f"trcall: exit {code}, retrying in {wait:g}s", file=sys.stderr)
        time.sleep(wait)
        wait = min(wait * 2, 30)


if __name__ == "__main__":
    sys.exit(main())
