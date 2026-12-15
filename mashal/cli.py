"""``mashal`` command: run the hub's web server."""

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="mashal")
    sub = parser.add_subparsers(dest="cmd", required=True)
    serve = sub.add_parser("serve", help="run the hub web server")
    serve.add_argument("--host", default="0.0.0.0")  # noqa: S104 - serves the school Wi-Fi
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.cmd == "serve":
        import uvicorn

        uvicorn.run("mashal.main:create_app", factory=True, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
