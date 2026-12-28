"""One-time YouTube Data API v3 OAuth helper.
Finds client_secret*.json automatically, opens your browser for consent,
and writes YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and YOUTUBE_OAUTH_REFRESH_TOKEN
directly into .env (never printing secrets to logs or committing them).
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def find_client_secret() -> Path:
    exact = ROOT / "client_secret.json"
    if exact.exists():
        return exact
    matches = sorted(ROOT.glob("client_secret*.json"))
    if matches:
        return matches[0]
    raise FileNotFoundError(
        f"No client_secret*.json found in {ROOT}. "
        "Download your Desktop app OAuth JSON from Google Cloud Console and place it here."
    )


def upsert_env(env_path: Path, updates: dict[str, str]) -> None:
    if not env_path.exists():
        example = ROOT / ".env.example"
        lines = example.read_text(encoding="utf-8").splitlines() if example.exists() else []
    else:
        lines = env_path.read_text(encoding="utf-8").splitlines()

    seen = set()
    new_lines = []
    for line in lines:
        stripped = line.strip()
        if "=" in stripped and not stripped.startswith("#"):
            key = stripped.split("=", 1)[0].strip()
            if key in updates:
                new_lines.append(f"{key}={updates[key]}")
                seen.add(key)
                continue
        new_lines.append(line)

    for key, val in updates.items():
        if key not in seen:
            new_lines.append(f"{key}={val}")

    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def main() -> None:
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("Missing package: google-auth-oauthlib. Install with: pip install google-auth-oauthlib")
        sys.exit(1)

    secret_file = find_client_secret()
    print(f"Using OAuth client file: {secret_file.name}")
    print("Opening browser for one-time Google consent (select your YouTube Brand Channel if asked)...")

    flow = InstalledAppFlow.from_client_secrets_file(str(secret_file), SCOPES)
    creds = flow.run_local_server(
        port=0,
        access_type="offline",
        prompt="consent",
    )

    if not creds.refresh_token:
        print("ERROR: No refresh token returned. Re-run and make sure access_type=offline and prompt=consent.")
        sys.exit(1)

    env_path = ROOT / ".env"
    upsert_env(
        env_path,
        {
            "YOUTUBE_CLIENT_ID": creds.client_id or "",
            "YOUTUBE_CLIENT_SECRET": creds.client_secret or "",
            "YOUTUBE_OAUTH_REFRESH_TOKEN": creds.refresh_token,
        },
    )
    print(f"SUCCESS: Saved YouTube OAuth credentials to {env_path} (values kept private).")
    print("Next step: run  python scripts/run_cycle.py")


if __name__ == "__main__":
    main()
