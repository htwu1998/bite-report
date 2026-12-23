"""python -m bite_report [extract | build | publish | run]"""
import os
import subprocess
import sys

from . import config, extract, publish
from .paths import BUILD, DB, RAW, ROOT


def dbt_build(raw=RAW, db=DB) -> None:
    BUILD.mkdir(exist_ok=True)
    env = {**os.environ, "BITE_RAW": str(raw), "BITE_DB": str(db), "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
    cmd = ["dbt", "build", "--project-dir", "dbt", "--profiles-dir", "dbt", "--vars", config.dbt_vars()]
    subprocess.run(cmd, cwd=ROOT, env=env, check=True)


def main(step: str = "run") -> int:
    if step not in ("extract", "build", "publish", "run"):
        print(__doc__)
        return 2
    if step in ("extract", "run"):
        result = extract.run()
        print(f"{result['run_date']}: {result['feeds'] - len(result['failed'])} of {result['feeds']} feeds loaded")
        for f in result["failed"]:
            # Shows up as a warning on the run page in GitHub Actions
            print(f"::warning title=Feed failed::{f}" if os.environ.get("GITHUB_ACTIONS") else f"  failed: {f}")
        if len(result["failed"]) == result["feeds"]:
            print("Every feed failed, so there is nothing new to publish.")
            return 1
    if step in ("build", "run"):
        dbt_build()
    if step in ("publish", "run"):
        latest = publish.run()
        print(latest["best_today"]["text"])
        print(latest["outlook_summary"]["text"])
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
