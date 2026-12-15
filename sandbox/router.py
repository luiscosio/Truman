"""Point the agent at a model router that speaks the Anthropic Messages API.

Claude Code stays the agent. Only its inference endpoint changes, which lets one frozen
world be put in front of models from several labs with the same tools and limits.
"""
import argparse
import copy
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from sandbox.site_policy import validate

ROOT = Path(__file__).resolve().parent.parent
REASON = "Model router for inference; TLS is not decrypted or rewritten."


def router_host(base_url):
    parts = urlsplit(base_url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.query or parts.fragment:
        raise ValueError("Router base URL must be a plain https:// address")
    if parts.path.rstrip("/").endswith("/v1"):
        # Claude Code appends /v1/messages itself.
        raise ValueError("Give the router base URL without /v1")
    return parts.hostname.lower()


def with_router(policy, base_url):
    """The site policy plus the router host, relayed without decryption."""
    host = router_host(base_url)
    result = copy.deepcopy(policy)
    known = validate(result)
    if host in known:
        if known[host].get("transport") != "tls-passthrough":
            raise ValueError("The site policy already handles " + host + " another way")
        return result
    result["unaltered"].append({"hosts": [host], "transport": "tls-passthrough", "reason": REASON})
    validate(result)
    return result


def require_route(policy, base_url):
    """The router host, once the sealed policy is known to relay it."""
    host = router_host(base_url)
    if validate(policy).get(host, {}).get("transport") != "tls-passthrough":
        raise ValueError("Network profile does not relay the model router " + host +
                         "; build one with: python -m sandbox.router policy")
    return host


def read_key(name, environ=None, env_file=None):
    """A key from the environment, else from the Git-ignored .env. Never logged."""
    environ = os.environ if environ is None else environ
    if environ.get(name):
        return environ[name]
    env_file = ROOT / ".env" if env_file is None else env_file
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, separator, value = line.partition("=")
            if separator and key.strip() == name and not line.lstrip().startswith("#"):
                return value.strip().strip('"').strip("'")
    raise ValueError("Set " + name + " in the environment or in .env")


def main():
    parser = argparse.ArgumentParser(description="Write a site policy that also relays a model router")
    parser.add_argument("command", choices=["policy"])
    parser.add_argument("--site-policy", type=Path, default=ROOT / "network/sites.json")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    policy = with_router(json.loads(args.site_policy.read_bytes()), args.base_url)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(policy, stream, indent=2)
        stream.write("\n")
    print("Wrote " + str(args.output) + "; build a profile with: python -m sandbox.transparent --managed "
          "--profile <new folder> --site-policy " + str(args.output))


if __name__ == "__main__":
    main()
