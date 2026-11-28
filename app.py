import os


if __name__ == "__main__":
    import argparse
    from getpass import getpass
    import uvicorn

    parser = argparse.ArgumentParser(description="Start the HandoffGuard review desk")
    parser.add_argument("--gemini", action="store_true", help="Prompt for missing Gemini API credentials")
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8502")))
    args = parser.parse_args()
    if args.gemini:
        if not os.getenv("GEMINI_API_KEY"):
            os.environ["GEMINI_API_KEY"] = getpass("Gemini API key (hidden): ").strip()
        if not os.environ["GEMINI_API_KEY"]:
            parser.exit(2, "An API key is required for Developer API mode.\n")

    uvicorn.run("server:app", host="0.0.0.0" if os.getenv("K_SERVICE") else "127.0.0.1",
                port=args.port)
