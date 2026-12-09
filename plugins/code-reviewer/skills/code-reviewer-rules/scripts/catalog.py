#!/usr/bin/env python3
"""Read bundled review rules and persist approved user updates. Python 3.10+."""
import argparse
import base64
from contextlib import contextmanager
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile


BUNDLE = Path(__file__).resolve().parents[1] / "references/default-rules.json"


def default_state_dir():
    configured = os.environ.get("NOVAXCORE_REVIEW_RULES_HOME")
    if configured:
        return Path(configured)
    return Path.home() / ".novaxcore/review-rules"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_rule(rule):
    if not isinstance(rule, dict):
        raise ValueError("Rule must be an object")
    if not re.fullmatch(r"[A-Z][A-Z0-9-]{1,79}", rule.get("id", "")):
        raise ValueError("Invalid stable rule ID")
    if type(rule.get("version")) is not int or rule["version"] < 1:
        raise ValueError("Rule version must be a positive integer")
    if rule.get("status") not in ("active", "retired"):
        raise ValueError("Only approved active rules or retirement records may be applied")
    if not isinstance(rule.get("statement"), str) or not rule["statement"].strip():
        raise ValueError("Rule statement is required")
    scope = rule.get("scope", {})
    if not isinstance(scope, dict) or not scope.get("repositories"):
        raise ValueError("Explicit repository scope is required; use ['*'] only for general rules")
    for key, values in scope.items():
        if key not in ("repositories", "paths", "languages") or not isinstance(values, list):
            raise ValueError("Scope must contain repository/path/language lists")
        if not values or any(not isinstance(v, str) or not v.strip() for v in values):
            raise ValueError("Scope entries must be nonempty strings")


def bundle_rules(bundle):
    if bundle.get("schema_version") != 1 or type(bundle.get("catalog_version")) is not int:
        raise ValueError("Unsupported bundle schema or catalog version")
    rules = {}
    for rule in bundle["rules"]:
        validate_rule(rule)
        if rule["id"] in rules:
            raise ValueError("Duplicate rule ID")
        rules[rule["id"]] = rule
    return rules


def rules_digest(rules):
    return digest([rules[key] for key in sorted(rules)])


def check_private(path, directory=False):
    info = path.lstat()
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode):
        raise ValueError("State must be private, user-owned, and not a symlink")
    if os.name == "nt":
        check_windows_private(path, directory)
    elif info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("State must be private, user-owned, and not a symlink")


def run_windows_acl_script(path, script, directory=False):
    environment = os.environ.copy()
    environment["NOVAXCORE_RULES_PATH"] = str(path)
    environment["NOVAXCORE_RULES_IS_DIR"] = "1" if directory else "0"
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        env=environment, text=True, capture_output=True, timeout=15, check=True)


def set_windows_private(path, directory):
    script = r"""
$ErrorActionPreference = 'Stop'
$acl = Get-Acl -LiteralPath $env:NOVAXCORE_RULES_PATH
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$acl.SetAccessRuleProtection($true, $false)
foreach ($rule in @($acl.Access)) {
    [void]$acl.RemoveAccessRuleSpecific($rule)
}
$acl.SetOwner($user)
$inheritance = [System.Security.AccessControl.InheritanceFlags]::None
if ($env:NOVAXCORE_RULES_IS_DIR -eq '1') {
    $inheritance = [System.Security.AccessControl.InheritanceFlags]::ContainerInherit -bor
                   [System.Security.AccessControl.InheritanceFlags]::ObjectInherit
}
foreach ($sidValue in @($user.Value, 'S-1-5-18', 'S-1-5-32-544')) {
    $sid = [System.Security.Principal.SecurityIdentifier]::new($sidValue)
    $rule = [System.Security.AccessControl.FileSystemAccessRule]::new(
        $sid,
        [System.Security.AccessControl.FileSystemRights]::FullControl,
        $inheritance,
        [System.Security.AccessControl.PropagationFlags]::None,
        [System.Security.AccessControl.AccessControlType]::Allow)
    $acl.AddAccessRule($rule)
}
Set-Acl -LiteralPath $env:NOVAXCORE_RULES_PATH -AclObject $acl
"""
    try:
        run_windows_acl_script(path, script, directory)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Could not set a private Windows ACL for the review-rules state") from exc


def check_windows_private(path, directory):
    script = r"""
$ErrorActionPreference = 'Stop'
$acl = Get-Acl -LiteralPath $env:NOVAXCORE_RULES_PATH
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$owner = $acl.GetOwner([System.Security.Principal.SecurityIdentifier]).Value
$entries = @($acl.Access | ForEach-Object {
    $sid = $_.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value
    [pscustomobject]@{
        sid = $sid
        type = $_.AccessControlType.ToString()
        rights = [long]$_.FileSystemRights
    }
})
[pscustomobject]@{owner = $owner; user = $user; entries = $entries} |
    ConvertTo-Json -Compress -Depth 4
"""
    try:
        result = run_windows_acl_script(path, script, directory)
        acl = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        raise ValueError("Could not verify the Windows ACL for the review-rules state") from exc

    user = acl.get("user")
    if not user or acl.get("owner") != user:
        raise ValueError("State must be owned by the current Windows user")
    entries = acl.get("entries")
    if isinstance(entries, dict):
        entries = [entries]
    if not isinstance(entries, list) or not entries:
        raise ValueError("State must have an explicit, private Windows ACL")

    trusted = {user, "S-1-5-18", "S-1-5-32-544"}
    allowed_rights = denied_rights = 0
    for entry in entries:
        sid, kind, rights = entry.get("sid"), entry.get("type"), entry.get("rights")
        if not isinstance(sid, str) or kind not in ("Allow", "Deny") or type(rights) is not int:
            raise ValueError("Could not interpret the Windows ACL for the review-rules state")
        if kind == "Allow" and sid not in trusted:
            raise ValueError("State ACL grants access outside the current user, SYSTEM, and Administrators")
        if sid == user:
            if kind == "Allow":
                allowed_rights |= rights
            else:
                denied_rights |= rights

    required_rights = 0x000301BF if directory else 0x00000003
    if (allowed_rights & ~denied_rights) & required_rights != required_rights:
        raise ValueError("The current Windows user lacks required access to the review-rules state")


def read_state(root):
    if root.is_symlink():
        raise ValueError("State directory cannot be a symlink")
    if not root.exists():
        return {"schema_version": 1, "overrides": {}, "approvals": [], "publication": {}}
    check_private(root, directory=True)
    path = root / "state.json"
    if not path.exists() and not path.is_symlink():
        return {"schema_version": 1, "overrides": {}, "approvals": [], "publication": {}}
    check_private(path)
    state = load(path)
    if state.get("schema_version") != 1:
        raise ValueError("Unsupported state schema")
    for key, override in state["overrides"].items():
        validate_rule(override["rule"])
        if key != override["rule"]["id"]:
            raise ValueError("State rule ID mismatch")
    return state


def resolve(bundle, state):
    defaults = bundle_rules(bundle)
    effective = dict(defaults)
    conflicts = []
    for key, override in state["overrides"].items():
        current = defaults.get(key)
        if current == override["rule"]:
            continue
        if override["base_rule_sha256"] != (digest(current) if current else None):
            conflicts.append(key)
        else:
            effective[key] = override["rule"]
    return defaults, effective, sorted(conflicts)


def status(bundle, state, root):
    defaults, effective, conflicts = resolve(bundle, state)
    published = state.get("publication", {}).get("rule_sha256", {})
    pending, refresh = [], []
    for key, override in state["overrides"].items():
        rule = override["rule"]
        if defaults.get(key) == rule:
            continue
        (refresh if published.get(key) == digest(rule) else pending).append(key)
    return {"state_directory": str(root), "bundled_catalog_version": bundle["catalog_version"],
            "bundled_sha256": rules_digest(defaults),
            "effective_sha256": rules_digest(effective), "conflicts": conflicts,
            "pending_publication": sorted(pending), "published_not_bundled": sorted(refresh),
            "last_publication": state.get("publication", {}).get("commit"),
            "active_rules": sum(r["status"] == "active" for r in effective.values())}


@contextmanager
def state_lock(root):
    try:
        root.mkdir(mode=0o700, parents=True)
    except FileExistsError:
        pass
    else:
        if os.name == "nt":
            set_windows_private(root, directory=True)
    check_private(root, directory=True)
    lock = root / ".write-lock"
    lock.mkdir(mode=0o700)
    try:
        yield
    finally:
        lock.rmdir()


def save_state(root, state):
    descriptor, temporary = tempfile.mkstemp(prefix=".state-", dir=root)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as out:
            json.dump(state, out, ensure_ascii=False, indent=2)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, root / "state.json")
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def apply(bundle, state, proposal, approved_sha256, approval_reference):
    if approved_sha256 != digest(proposal) or not approval_reference.strip():
        raise ValueError("Approval must reference the exact proposal digest and review evidence")
    defaults, effective, _ = resolve(bundle, state)
    if proposal.get("schema_version") != 1 or proposal.get("base_effective_sha256") != rules_digest(effective):
        raise ValueError("Proposal base changed; reconcile and obtain approval for the new content")
    operations = proposal.get("operations")
    if not isinstance(operations, list) or not operations:
        raise ValueError("Proposal requires operations")
    seen = set()
    # Validate the entire proposal before changing even the in-memory state.
    for operation in operations:
        rule = operation["rule"]
        validate_rule(rule)
        key = rule["id"]
        previous = effective.get(key)
        local = state["overrides"].get(key, {}).get("rule")
        if key in seen:
            raise ValueError("Only one operation per rule is allowed")
        seen.add(key)
        if operation["operation"] == "add":
            if previous or local or rule["version"] != 1 or rule["status"] != "active":
                raise ValueError("An addition requires a new active rule at version 1")
        elif operation["operation"] in ("revise", "retire"):
            # A source deletion is a conflict, not permission to reuse a known ID.
            # Reconcile it explicitly against the preserved approved local version.
            previous = previous or local
            local_version = local["version"] if local else 0
            if (not previous or operation.get("base_rule_version") != previous["version"]
                    or rule["version"] != max(previous["version"], local_version) + 1):
                raise ValueError("Revision must identify the effective base and increment the highest known version once")
            expected = "retired" if operation["operation"] == "retire" else "active"
            if rule["status"] != expected:
                raise ValueError("Rule status does not match operation")
        else:
            raise ValueError("Unknown operation")
    for operation in operations:
        rule = operation["rule"]
        key = rule["id"]
        state["overrides"][key] = {"base_rule_sha256": digest(defaults[key]) if key in defaults else None,
                                   "rule": rule}
    state["approvals"].append({"proposal_sha256": approved_sha256,
                               "reference": approval_reference,
                               "recorded_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                               "proposal": proposal,
                               "rules": [{"id": op["rule"]["id"], "version": op["rule"]["version"]}
                                         for op in operations]})


def export_bundle(bundle, state):
    defaults, effective, conflicts = resolve(bundle, state)
    if conflicts:
        raise ValueError("Resolve bundled/local rule conflicts before exporting")
    return {**bundle, "catalog_version": bundle["catalog_version"] + (effective != defaults),
            "rules": list(effective.values())}


def record_publication(bundle, state, snapshot, commit, remote):
    _, effective, conflicts = resolve(bundle, state)
    published = bundle_rules(snapshot)
    if conflicts or published != effective:
        raise ValueError("Published snapshot must exactly match the effective catalog")
    if not re.fullmatch(r"[0-9a-f]{40}", commit) or not remote.strip():
        raise ValueError("Require a verified full Git commit and remote")
    state["publication"] = {"commit": commit, "remote": remote,
                            "rule_sha256": {key: digest(rule) for key, rule in published.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=BUNDLE)
    parser.add_argument("--state-dir", type=Path, default=default_state_dir())
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("read")
    commands.add_parser("status")
    proposal = commands.add_parser("proposal-digest")
    proposal.add_argument("proposal", type=Path)
    update = commands.add_parser("apply")
    update.add_argument("proposal", type=Path)
    update.add_argument("--approved-sha256", required=True)
    update.add_argument("--approval-reference", required=True)
    export = commands.add_parser("export")
    export.add_argument("--out", type=Path, required=True)
    published = commands.add_parser("record-publication")
    published.add_argument("--snapshot", type=Path, required=True)
    published.add_argument("--commit", required=True)
    published.add_argument("--remote", required=True)
    args = parser.parse_args()
    root = args.state_dir.expanduser().absolute()
    if args.command == "proposal-digest":
        print(digest(load(args.proposal)))
        return
    bundle = load(args.bundle)
    if args.command in ("apply", "record-publication"):
        with state_lock(root):
            state = read_state(root)
            if args.command == "apply":
                apply(bundle, state, load(args.proposal), args.approved_sha256, args.approval_reference)
            else:
                record_publication(bundle, state, load(args.snapshot), args.commit, args.remote)
            save_state(root, state)
    else:
        state = read_state(root)
    output = status(bundle, state, root)
    if args.command == "read":
        _, effective, _ = resolve(bundle, state)
        output["purpose"] = bundle.get("purpose", "")
        output["rules"] = [rule for rule in effective.values() if rule["status"] == "active"]
    if args.command == "export":
        exported = export_bundle(bundle, state)
        # Create exclusively; preparing publication must not overwrite another artifact.
        descriptor = os.open(args.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as out:
            json.dump(exported, out, ensure_ascii=False, indent=2)
            out.write("\n")
        output["exported_to"] = str(args.out.absolute())
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"Catalog operation failed: {exc}", file=sys.stderr)
        sys.exit(1)