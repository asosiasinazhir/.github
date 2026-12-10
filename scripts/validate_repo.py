#!/usr/bin/env python3
"""Comprehensive validator for the asosiasinazhir/.github repository."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterable

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent

REQUIRED_FILES = [
    "README.md",
    "LICENSE",
    "profile/README.md",
    "SECURITY.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SUPPORT.md",
    "PULL_REQUEST_TEMPLATE.md",
    ".github/CODEOWNERS",
    ".github/dependabot.yml",
    ".github/workflows/validate-profile.yml",
    ".github/ISSUE_TEMPLATE/config.yml",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml",
    ".github/ISSUE_TEMPLATE/compliance_docs.yml",
    "assets/logo_ani.png",
]

ALLOWED_ISSUE_FIELD_TYPES = {"markdown", "input", "textarea", "dropdown", "checkboxes"}
RAW_ASSET_PREFIX = "https://raw.githubusercontent.com/asosiasinazhir/.github/main/"
LEGACY_ORG_SLUG = "Asosiasi-" + "Nazhir-Indonesia"

FORBIDDEN_FILENAMES = {".env", ".env.production", "wp-config.php", "id_rsa", "id_ed25519"}
FORBIDDEN_SUFFIXES = (".pem", ".key", ".p12", ".pfx")

SECRET_PATTERNS = [
    ("GitHub Classic Token", re.compile("ghp_" + r"[A-Za-z0-9]{20,}")),
    ("GitHub Fine-Grained Token", re.compile("github_pat_" + r"[A-Za-z0-9_]{20,}")),
    ("AWS Access Key", re.compile("AKIA" + r"[0-9A-Z]{16}")),
    ("Private Key Header", re.compile("-----BEGIN " + r"(?:[A-Z ]* )?PRIVATE KEY-----")),
    ("ANI Secretariat Key", re.compile("ANI_SEK_" + r"KEY\s*=\s*['\"]?[A-Za-z0-9+/=_-]{8,}")),
]


def iter_repo_files() -> list[Path]:
    """Return all tracked + untracked-non-ignored repo files relative to REPO_ROOT."""
    try:
        out = subprocess.check_output(
            ["git", "-C", str(REPO_ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            stderr=subprocess.DEVNULL,
        )
        paths = [REPO_ROOT / p.decode("utf-8") for p in out.split(b"\x00") if p]
        return sorted(p for p in paths if p.is_file())
    except (subprocess.CalledProcessError, FileNotFoundError):
        return sorted(
            p for p in REPO_ROOT.rglob("*")
            if p.is_file() and ".git" not in p.parts
        )


def validate_required_files(errors: list[str]) -> None:
    """Verify required governance files exist and root ISSUE_TEMPLATE/ is absent."""
    if (REPO_ROOT / "ISSUE_TEMPLATE").exists():
        errors.append("Root ISSUE_TEMPLATE/ directory must not exist; use .github/ISSUE_TEMPLATE/.")

    for rel in REQUIRED_FILES:
        path = REPO_ROOT / rel
        if not path.is_file():
            errors.append(f"Missing required file: {rel}")
        elif path.stat().st_size == 0:
            errors.append(f"Empty required file: {rel}")
        else:
            print(f"OK FILE: {rel}")


def validate_svgs(errors: list[str]) -> None:
    """Validate XML structure, accessibility attributes, and dark/light SVG parity."""
    svg_paths = sorted(
        list((REPO_ROOT / "assets").glob("*.svg"))
        + list((REPO_ROOT / "workflow-templates").glob("*.svg"))
    )
    if not svg_paths:
        errors.append("No SVG files found in assets/ or workflow-templates/.")
        return

    for svg in svg_paths:
        rel = svg.relative_to(REPO_ROOT)
        try:
            tree = ET.parse(svg)
        except ET.ParseError as exc:
            errors.append(f"Invalid SVG XML in {rel}: {exc}")
            continue

        root = tree.getroot()
        if not root.tag.endswith("svg"):
            errors.append(f"SVG root element must be <svg> in {rel}, got {root.tag}")
        if not root.attrib.get("viewBox", "").strip():
            errors.append(f"SVG missing non-empty viewBox in {rel}")

        role = root.attrib.get("role", "").strip()
        if role == "img" and not root.attrib.get("aria-label", "").strip():
            errors.append(f"SVG with role='img' missing aria-label in {rel}")
        elif role == "presentation" and root.attrib.get("aria-hidden") != "true":
            errors.append(f"SVG with role='presentation' must set aria-hidden='true' in {rel}")
        print(f"OK SVG: {rel}")

    assets_dir = REPO_ROOT / "assets"
    dark_stems = {p.name[:-len("-dark.svg")] for p in assets_dir.glob("*-dark.svg")}
    light_stems = {p.name[:-len("-light.svg")] for p in assets_dir.glob("*-light.svg")}
    for stem in sorted(dark_stems - light_stems):
        errors.append(f"Dark/light parity mismatch in assets/: {stem}-dark.svg lacks {stem}-light.svg")
    for stem in sorted(light_stems - dark_stems):
        errors.append(f"Dark/light parity mismatch in assets/: {stem}-light.svg lacks {stem}-dark.svg")


def validate_issue_template(path: Path, errors: list[str]) -> None:
    """Validate GitHub YAML Issue Form or config.yml schema."""
    rel = path.relative_to(REPO_ROOT)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        errors.append(f"Invalid YAML in {rel}: {exc}")
        return

    if not isinstance(data, dict):
        errors.append(f"YAML root must be a mapping in {rel}")
        return

    if path.name == "config.yml":
        if not isinstance(data.get("blank_issues_enabled"), bool):
            errors.append(f"{rel}: blank_issues_enabled must be a boolean")
        links = data.get("contact_links")
        if not isinstance(links, list) or not links:
            errors.append(f"{rel}: contact_links must be a non-empty list")
        else:
            for idx, item in enumerate(links):
                if not isinstance(item, dict):
                    errors.append(f"{rel}: contact_links[{idx}] must be a mapping")
                    continue
                for key in ("name", "url", "about"):
                    val = item.get(key)
                    if not isinstance(val, str) or not val.strip():
                        errors.append(f"{rel}: contact_links[{idx}].{key} must be a non-empty string")
                url = item.get("url", "")
                if isinstance(url, str) and not url.startswith("https://"):
                    errors.append(f"{rel}: contact_links[{idx}].url must start with https://")
        print(f"OK ISSUE CONFIG: {rel}")
        return

    name = data.get("name")
    desc = data.get("description")
    body = data.get("body")
    if not isinstance(name, str) or len(name.strip()) <= 3:
        errors.append(f"{rel}: 'name' must be a string longer than 3 characters")
    if not isinstance(desc, str) or not desc.strip():
        errors.append(f"{rel}: 'description' must be a non-empty string")
    if not isinstance(body, list) or not body:
        errors.append(f"{rel}: 'body' must be a non-empty list")
        return

    seen_ids: set[str] = set()
    for idx, field in enumerate(body):
        if not isinstance(field, dict):
            errors.append(f"{rel}: body[{idx}] must be a mapping")
            continue
        ftype = field.get("type")
        if ftype not in ALLOWED_ISSUE_FIELD_TYPES:
            errors.append(f"{rel}: body[{idx}].type '{ftype}' is not supported")
            continue
        attrs = field.get("attributes")
        if not isinstance(attrs, dict):
            errors.append(f"{rel}: body[{idx}].attributes must be a mapping")
            continue

        if ftype == "markdown":
            val = attrs.get("value")
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{rel}: body[{idx}] markdown field requires non-empty attributes.value")
        else:
            fid = field.get("id")
            if not isinstance(fid, str) or not fid.strip():
                errors.append(f"{rel}: body[{idx}] ({ftype}) requires non-empty id")
            elif fid in seen_ids:
                errors.append(f"{rel}: duplicate field id '{fid}'")
            else:
                seen_ids.add(fid)

            label = attrs.get("label")
            if not isinstance(label, str) or not label.strip():
                errors.append(f"{rel}: body[{idx}] ({ftype}) requires non-empty attributes.label")

            if ftype in ("dropdown", "checkboxes"):
                opts = attrs.get("options")
                if not isinstance(opts, list) or not opts:
                    errors.append(f"{rel}: body[{idx}] ({ftype}) requires non-empty attributes.options")

    print(f"OK ISSUE FORM: {rel}")


def validate_yaml_files(errors: list[str]) -> None:
    """Validate all workflow, dependabot, and issue template YAML files."""
    yaml_files = sorted(
        list((REPO_ROOT / ".github/workflows").glob("*.yml"))
        + list((REPO_ROOT / ".github/ISSUE_TEMPLATE").glob("*.yml"))
        + list((REPO_ROOT / "workflow-templates").glob("*.yml"))
    )
    dependabot = REPO_ROOT / ".github/dependabot.yml"
    if dependabot.is_file():
        yaml_files.append(dependabot)

    issue_dir = REPO_ROOT / ".github/ISSUE_TEMPLATE"
    for yml in yaml_files:
        if yml.parent == issue_dir:
            validate_issue_template(yml, errors)
            continue
        rel = yml.relative_to(REPO_ROOT)
        try:
            data = yaml.safe_load(yml.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errors.append(f"Invalid YAML in {rel}: {exc}")
            continue
        if not isinstance(data, dict):
            errors.append(f"YAML root must be a mapping in {rel}")
            continue
        print(f"OK YAML: {rel}")


def validate_workflow_templates(errors: list[str]) -> None:
    """Validate pairing and schema for root workflow-templates/."""
    wt_dir = REPO_ROOT / "workflow-templates"
    if not wt_dir.is_dir():
        errors.append("Missing workflow-templates/ directory.")
        return

    yml_stems = {p.stem: p for p in sorted(wt_dir.glob("*.yml"))}
    prop_stems = {p.name[:-len(".properties.json")]: p for p in sorted(wt_dir.glob("*.properties.json"))}

    for stem in sorted(set(yml_stems) - set(prop_stems)):
        errors.append(f"workflow-templates/{stem}.yml missing matching {stem}.properties.json")
    for stem in sorted(set(prop_stems) - set(yml_stems)):
        errors.append(f"workflow-templates/{stem}.properties.json missing matching {stem}.yml")

    for stem, prop_path in prop_stems.items():
        rel = prop_path.relative_to(REPO_ROOT)
        try:
            meta = json.loads(prop_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {rel}: {exc}")
            continue
        if not isinstance(meta, dict):
            errors.append(f"{rel}: metadata must be a JSON object")
            continue

        for key in ("name", "description"):
            val = meta.get(key)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{rel}: '{key}' must be a non-empty string")

        categories = meta.get("categories")
        if categories is not None:
            if not isinstance(categories, list) or not all(isinstance(c, str) and c.strip() for c in categories):
                errors.append(f"{rel}: 'categories' must be a list of non-empty strings")

        patterns = meta.get("filePatterns")
        if patterns is not None:
            if not isinstance(patterns, list) or not all(isinstance(p, str) for p in patterns):
                errors.append(f"{rel}: 'filePatterns' must be a list of regex strings")
            else:
                for pat in patterns:
                    try:
                        re.compile(pat)
                    except re.error as exc:
                        errors.append(f"{rel}: invalid regex in filePatterns ({pat!r}): {exc}")

        icon = meta.get("iconName")
        if icon is not None:
            if not isinstance(icon, str) or not (wt_dir / f"{icon}.svg").is_file():
                errors.append(f"{rel}: iconName '{icon}' does not resolve to workflow-templates/{icon}.svg")

        print(f"OK WORKFLOW TEMPLATE: {rel}")


def validate_markdown_and_profile(errors: list[str]) -> None:
    """Validate raw asset URLs, dark/light <picture> tags, relative links, and legacy slugs."""
    md_files = sorted(REPO_ROOT.rglob("*.md"))
    link_re = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")

    for md_path in md_files:
        if ".git" in md_path.parts:
            continue
        rel = md_path.relative_to(REPO_ROOT)
        text = md_path.read_text(encoding="utf-8")

        if md_path in (REPO_ROOT / "README.md", REPO_ROOT / "profile/README.md"):
            for asset_rel in re.findall(re.escape(RAW_ASSET_PREFIX) + r"([^\s\"'<>)\]]+)", text):
                target = REPO_ROOT / asset_rel
                if not target.is_file():
                    errors.append(f"{rel}: raw GitHub asset does not exist locally: {asset_rel}")

        for target_raw in link_re.findall(text):
            if target_raw.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_clean = target_raw.split("#", 1)[0]
            if not target_clean:
                continue
            resolved = (md_path.parent / target_clean).resolve()
            if not resolved.exists():
                errors.append(f"{rel}: broken relative link '{target_raw}'")

    profile_path = REPO_ROOT / "profile/README.md"
    if profile_path.is_file():
        profile_text = profile_path.read_text(encoding="utf-8")
        pictures = re.findall(r"<picture>(.*?)</picture>", profile_text, flags=re.DOTALL)
        if not pictures:
            errors.append("profile/README.md: expected <picture> blocks for dark/light theme support.")
        for idx, block in enumerate(pictures, start=1):
            if "prefers-color-scheme: dark" not in block:
                errors.append(f"profile/README.md: <picture> #{idx} missing prefers-color-scheme: dark source")
            if "prefers-color-scheme: light" not in block:
                errors.append(f"profile/README.md: <picture> #{idx} missing prefers-color-scheme: light source")
        print(f"OK PROFILE: verified {len(pictures)} adaptive <picture> blocks")


def validate_hygiene(files: Iterable[Path], errors: list[str]) -> None:
    """Check legacy org slug usage, forbidden files, and accidental secret patterns."""
    self_rel = Path("scripts/validate_repo.py")
    guard_rel = Path("workflow-templates/ani-security-pii-guard.yml")

    for path in files:
        rel = path.relative_to(REPO_ROOT)
        name = path.name
        if name in FORBIDDEN_FILENAMES or name.endswith(FORBIDDEN_SUFFIXES):
            errors.append(f"Forbidden sensitive file present in repository: {rel}")
            continue

        raw = path.read_bytes()
        if b"\x00" in raw:
            continue
        text = raw.decode("utf-8", errors="replace")

        if rel != self_rel and LEGACY_ORG_SLUG in text:
            errors.append(f"Legacy organization slug found in {rel}")

        if rel in (self_rel, guard_rel):
            continue
        for idx, line in enumerate(text.splitlines(), start=1):
            for label, regex in SECRET_PATTERNS:
                if regex.search(line):
                    errors.append(f"{label} detected in {rel}:{idx}")

    print("OK HYGIENE: legacy slug and secret hygiene scan passed")


def check_external_links() -> int:
    """Optionally verify external HTTPS links across markdown and issue config files."""
    candidates = [p for p in REPO_ROOT.rglob("*.md") if ".git" not in p.parts]
    config = REPO_ROOT / ".github/ISSUE_TEMPLATE/config.yml"
    if config.is_file():
        candidates.append(config)

    urls: set[str] = set()
    url_re = re.compile(r"https?://[^\s\"'<>)\]`]+")
    for path in candidates:
        for match in url_re.findall(path.read_text(encoding="utf-8")):
            urls.add(match.rstrip(".,;"))

    failures = 0
    for url in sorted(urls):
        req = urllib.request.Request(url, headers={"User-Agent": "ANI-Profile-Validator/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                print(f"{resp.status} OK   {url}")
        except urllib.error.HTTPError as exc:
            print(f"{exc.code} ERR  {url}")
            failures += 1
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL     {url} -> {exc}")
            failures += 1

    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate asosiasinazhir/.github repository health.")
    parser.add_argument("--check-links", action="store_true", help="Also verify external HTTP/HTTPS URLs.")
    args = parser.parse_args()

    errors: list[str] = []
    repo_files = iter_repo_files()

    validate_required_files(errors)
    validate_svgs(errors)
    validate_yaml_files(errors)
    validate_workflow_templates(errors)
    validate_markdown_and_profile(errors)
    validate_hygiene(repo_files, errors)

    if errors:
        print("\nVALIDATION FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("\nALL REPOSITORY CHECKS PASSED.")
    if args.check_links:
        print("\nRunning external link checks...")
        return check_external_links()
    return 0


if __name__ == "__main__":
    sys.exit(main())
