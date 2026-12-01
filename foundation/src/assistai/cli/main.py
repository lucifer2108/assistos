import argparse
import sys

from assistai.core import Runtime
from assistai.config import Settings


def _serve(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="assistai serve")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    args = parser.parse_args(argv)

    import uvicorn
    from assistai.server import create_app

    settings = Settings.from_env()
    app = create_app(settings)
    uvicorn.run(app, host=args.host or settings.host, port=args.port or settings.port)
    return 0


def _run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="assistai run")
    parser.add_argument("task", help="Task to execute")
    parser.add_argument("--model", default=None, help="Override the default model")
    args = parser.parse_args(argv)

    result = Runtime().run(args.task, model=args.model)
    print(result.output)
    return 0


def main() -> int:
    argv = sys.argv[1:]

    if not argv:
        print("Usage: assistai <run|serve> ...\n"
              "  assistai run \"your task\"     Run a single task through the kernel\n"
              "  assistai serve                Start the OpenAI-compatible API server\n")
        return 0

    if argv[0] == "serve":
        return _serve(argv[1:])
    if argv[0] == "run":
        return _run(argv[1:])

    # Backward-compatible shorthand: `assistai "some task"`
    return _run(argv)


if __name__ == "__main__":
    raise SystemExit(main())
