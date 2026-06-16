#!/usr/bin/env python3

"""Project CLI — install, run, and manage the Wedding Welcomer app."""



from __future__ import annotations



import argparse

import os

import subprocess

import sys

from pathlib import Path



ROOT = Path(__file__).resolve().parent.parent



if str(ROOT) not in sys.path:

    sys.path.insert(0, str(ROOT))





def cmd_install(_args: argparse.Namespace) -> int:

    subprocess.check_call(

        [sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")]

    )

    env_path = ROOT / ".env"

    example = ROOT / ".env.example"

    if not env_path.exists() and example.exists():

        env_path.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")

        print(f"Created {env_path} — add your Anthropic API key before running.")

    print("Install complete.")

    return 0





def cmd_run(_args: argparse.Namespace) -> int:

    subprocess.check_call([sys.executable, "-m", "app.main"], cwd=str(ROOT))

    return 0





def cmd_serve(_args: argparse.Namespace) -> int:

    from dotenv import load_dotenv



    load_dotenv(ROOT / ".env")

    port = int(os.getenv("WEB_PORT", "8443"))



    from app.certs import ensure_self_signed_cert, local_ip



    cert_path, key_path = ensure_self_signed_cert()

    ip = local_ip()



    print("")

    print("Wedding Welcomer web server")

    print("---------------------------")

    print(f"Phone URL:  https://{ip}:{port}")

    print(f"Laptop URL: https://127.0.0.1:{port}")

    print("")

    print("1. Connect phone to the same Wi-Fi as this laptop")

    print("2. Open the Phone URL in Chrome (recommended)")

    print("3. Accept the security warning once (self-signed certificate)")

    print("4. Allow microphone access when asked")

    print("")

    print("Audio plays on your phone. Laptop only runs the server.")

    print("")



    import uvicorn



    uvicorn.run(

        "app.web_server:app",

        host="0.0.0.0",

        port=port,

        ssl_certfile=str(cert_path),

        ssl_keyfile=str(key_path),

    )

    return 0





def cmd_test_tts(_args: argparse.Namespace) -> int:

    from dotenv import load_dotenv



    load_dotenv(ROOT / ".env")

    from app.config_loader import load_config

    from app.tts_output import speak



    config = load_config()

    rate = os.getenv("TTS_RATE", "+25%")

    speak(config.ui.test_speaker_phrase, rate=rate)

    return 0





def cmd_list_mics(_args: argparse.Namespace) -> int:

    from app.speech_input import list_input_devices



    for index, name in list_input_devices():

        print(f"{index}: {name}")

    return 0





def main() -> int:

    parser = argparse.ArgumentParser(description="Wedding Welcomer project CLI")

    sub = parser.add_subparsers(dest="command", required=True)



    install_parser = sub.add_parser("install", help="Install Python dependencies")

    install_parser.set_defaults(func=cmd_install)



    run_parser = sub.add_parser("run", help="Launch the desktop Wedding Welcomer GUI")

    run_parser.set_defaults(func=cmd_run)



    serve_parser = sub.add_parser(

        "serve",

        help="Start web server for phone browser (mic + speakers on phone)",

    )

    serve_parser.set_defaults(func=cmd_serve)



    tts_parser = sub.add_parser("test-tts", help="Play a test phrase through laptop speakers")

    tts_parser.set_defaults(func=cmd_test_tts)



    mics_parser = sub.add_parser("list-mics", help="List available microphones")

    mics_parser.set_defaults(func=cmd_list_mics)



    args = parser.parse_args()

    return args.func(args)





if __name__ == "__main__":

    raise SystemExit(main())


