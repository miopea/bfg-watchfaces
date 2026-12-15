"""Run the prebuilt moderator using provisioned environment credentials only."""
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def prebuilt_classpath():
    """The classpath, or the reason it cannot be used. Every entry must be inside
    this checkout: a jar left in Gradle's shared cache is deleted by Gradle's
    cache cleanup, which stopped this runner for two weeks in December 2026."""
    classpath_file = ROOT / "workbench/build/moderation-classpath.txt"
    if not classpath_file.is_file():
        return None, "Build the runner with :workbench:prepareModerationRunner before starting it."
    classpath = classpath_file.read_text().strip()
    parts = classpath.split(os.pathsep) if classpath else []
    if not parts or any(not Path(part).exists() for part in parts):
        return None, "The prebuilt moderation classpath is incomplete; rebuild the runner."
    checkout = ROOT.resolve()
    if any(not Path(part).resolve().is_relative_to(checkout) for part in parts):
        return None, "The moderation classpath reaches outside the runner checkout; rebuild the runner."
    return classpath, None

def run():
    environment = dict(os.environ)
    token = environment.get("BFG_MODERATOR_TOKEN", "")
    if not token.strip():
        print("Provision BFG_MODERATOR_TOKEN in the moderation service environment.", file=sys.stderr)
        return 1
    base = environment.get("BFG_CATALOG_URL", "https://bfg-catalog.bfg-solutions.workers.dev").rstrip("/")
    environment["BFG_CATALOG_URL"] = base
    success = False
    # A runner that cannot start still reports, so the catalog's health says it
    # failed rather than only that it has gone quiet.
    classpath, problem = prebuilt_classpath()
    if problem:
        print(problem, file=sys.stderr)
    else:
        java = str(Path(environment["JAVA_HOME"]) / "bin/java") if environment.get("JAVA_HOME") else "java"
        try:
            result = subprocess.run([java, "-cp", classpath, "com.bfg.watchfaces.workbench.Moderate"],
                cwd=ROOT, env=environment, timeout=220)
            success = result.returncode == 0
        except (subprocess.TimeoutExpired, OSError):
            print("Moderation could not finish; check the runner installation and processing status.", file=sys.stderr)
    request = urllib.request.Request(base + "/admin/processing/heartbeat",
        data=json.dumps({"success": success}).encode(),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json", "User-Agent": "BFG-Moderation-Runner/1.0"})
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=15) as response:
            success = success and response.status == 200
    except Exception:
        print("Could not report the moderation runner heartbeat.", file=sys.stderr)
        success = False
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(run())
