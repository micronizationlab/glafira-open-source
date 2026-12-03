import json
import os


def ensure_dir(path):
    if path:
        os.makedirs(path, exist_ok=True)


def write_json(path, data):
    ensure_dir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def write_text(path, value):
    ensure_dir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(value)


def set_env(key, value):
    env_file = os.environ.get("GITHUB_OUTPUT")
    if env_file:
        with open(env_file, "a", encoding="utf-8") as stream:
            stream.write(f"{key}={value}\n")
