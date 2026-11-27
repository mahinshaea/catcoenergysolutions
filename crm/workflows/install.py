"""Import inactive workflows into a dedicated local n8n container.

Uses n8n's own encrypted credential store. Secrets reach the importer on stdin.
"""

import argparse, json, os, secrets, subprocess
from pathlib import Path


def run(args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def install():
    p = argparse.ArgumentParser()
    p.add_argument("container")
    p.add_argument("--env-file", type=Path, required=True)
    p.add_argument(
        "--test-smtp", action="store_true", help="Use Mailpit in an isolated QA network"
    )
    args = p.parse_args()
    values = dict(
        line.split("=", 1)
        for line in args.env_file.read_text(encoding="utf-8-sig").splitlines()
        if "=" in line and not line.startswith("#")
    )
    credentials = []
    for id, name, key in [
        ("catcoInternalAuth", "CATCO automation", "AUTOMATION_TOKEN"),
        ("catcoIntakeAuth", "CATCO intake", "INTAKE_TOKEN"),
        ("catcoWebsiteAuth", "CATCO website", "WEBSITE_TOKEN"),
    ]:
        credentials.append(
            dict(
                id=id,
                name=name,
                type="httpHeaderAuth",
                data=dict(name="Authorization", value="Bearer " + values[key]),
            )
        )
    if values.get("CATCO_PULL_TOKEN"):
        credentials.append(
            dict(
                id="catcoCloudPull",
                name="CATCO Cloudflare pull",
                type="httpHeaderAuth",
                data=dict(
                    name="Authorization", value="Bearer " + values["CATCO_PULL_TOKEN"]
                ),
            )
        )
    if args.test_smtp:
        credentials.append(
            dict(
                id="catcoSmtp",
                name="CATCO staff SMTP",
                type="smtp",
                data={
                    "host": "mailpit",
                    "port": 1025,
                    "secure": False,
                    "disableStartTls": True,
                    "user": "",
                    "password": "",
                },
            )
        )
    folder = "/tmp/catco-workflow-import"
    run(["docker", "exec", args.container, "mkdir", "-p", folder])
    for path in Path(__file__).parent.glob("*.json"):
        run(
            ["docker", "cp", str(path), args.container + ":" + folder + "/" + path.name]
        )
    script = (
        'umask 077; secret=$(mktemp /dev/shm/catco.XXXXXX); trap \'rm -f "$secret"\' EXIT; cat > "$secret"; n8n import:credentials --input="$secret" && n8n import:workflow --separate --input='
        + folder
    )
    run(
        ["docker", "exec", "-i", args.container, "sh", "-ec", script],
        input=json.dumps(credentials).encode(),
    )


if __name__ == "__main__":
    install()
