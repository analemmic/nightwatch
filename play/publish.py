#!/usr/bin/env python3
"""Google Play releases through the Play Developer API (no Console clicking).

Auth: a short-lived token for the service account play-publisher, borrowed with the owner's gcloud login in the
`analemmic` configuration (no key file). See CLAUDE.md, Releasing.

  play/publish.py status
      Read-only: every track and release of both apps.
  play/publish.py release face|astro --bundle X.aab --notes "..." [--screenshots DIR] [--commit]
      One edit: upload the bundle, make it the only release on the app's Wear OS closed track (status completed, with
      the notes), drop stray drafts on every other track, and optionally replace the Wear OS screenshots. Without
      --commit the edit is validated by Google and then discarded; with --commit it is committed, which sends it for
      review.
  play/publish.py listing face|astro [--screenshots DIR] [--commit]
      One edit: the store listing from this folder. Short and full description from listing.md (the title is left
      alone), the icon, and the feature graphic, each sent only if it differs from what's live; optionally the Wear
      OS screenshots. Dry run unless --commit; listing changes are reviewed too.
"""
import argparse
import hashlib
import json
import os
import pathlib
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

SA = "play-publisher@august-cirrus-516714-f4.iam.gserviceaccount.com"
API = "https://androidpublisher.googleapis.com/androidpublisher/v3/applications"
UPLOAD = "https://androidpublisher.googleapis.com/upload/androidpublisher/v3/applications"
APPS = {"face": ("com.analemmic.nightwatch.face", "wear:nightwatch face - closed testing"),
        "astro": ("com.analemmic.nightwatch.astro", "wear:companion closed testing")}
LANG = "en-US"
HERE = pathlib.Path(__file__).resolve().parent
ART = {"face": ("nightwatch-icon-512.png", "nightwatch-feature-1024x500.png"),
       "astro": ("companion-icon-512.png", "companion-feature-1024x500.png")}
# python.org's macOS Python ships without CA certificates; fall back to the system bundle.
CTX = ssl.create_default_context(cafile="/etc/ssl/cert.pem" if os.path.exists("/etc/ssl/cert.pem") else None)


def token():
    return subprocess.run(
        ["gcloud", "auth", "print-access-token", f"--impersonate-service-account={SA}",
         "--scopes=https://www.googleapis.com/auth/androidpublisher", "--configuration=analemmic"],
        check=True, capture_output=True, text=True).stdout.strip()


class Play:
    def __init__(self, pkg):
        self.pkg, self.tok, self.edit = pkg, token(), None

    def call(self, method, path, body=None, data=None, ctype=None, base=API):
        url = f"{base}/{self.pkg}/{path}"
        if data is None and body is not None:
            data, ctype = json.dumps(body).encode(), "application/json"
        req = urllib.request.Request(url, data=data, method=method, headers={"Authorization": f"Bearer {self.tok}"})
        if ctype:
            req.add_header("Content-Type", ctype)
        try:
            with urllib.request.urlopen(req, timeout=600, context=CTX) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            sys.exit(f"{method} {path}: HTTP {e.code}: {e.read().decode()[:800]}")
        return json.loads(raw) if raw else {}

    def open(self):
        self.edit = self.call("POST", "edits", {})["id"]

    def e(self, path):
        return f"edits/{self.edit}/{path}"

    def discard(self):
        self.call("DELETE", f"edits/{self.edit}")

    def tracks(self):
        return self.call("GET", self.e("tracks")).get("tracks", [])

    def put_track(self, name, releases):
        self.call("PUT", self.e(f"tracks/{urllib.parse.quote(name, safe='')}"), {"track": name, "releases": releases})


def describe(t):
    rs = [f"{r.get('name', '')} [{r['status']}] {r.get('versionCodes', [])}" for r in t.get("releases", [])]
    return f"  {t['track']}: " + ("; ".join(rs) or "(empty)")


def status(_):
    for key, (pkg, _) in APPS.items():
        p = Play(pkg)
        p.open()
        print(f"== {pkg}")
        for t in p.tracks():
            print(describe(t))
        p.discard()


def replace_screenshots(p, folder, glob):
    shots = sorted(pathlib.Path(folder).glob(glob), key=lambda s: s.stem)   # face-day before face-day-ambient
    if not shots:
        sys.exit(f"no screenshots matching {glob} in {folder}")
    p.call("DELETE", p.e(f"listings/{LANG}/wearScreenshots"))
    for s in shots:
        p.call("POST", p.e(f"listings/{LANG}/wearScreenshots?uploadType=media"), data=s.read_bytes(),
               ctype="image/png", base=UPLOAD)
    print(f"Wear OS screenshots replaced: {', '.join(s.name for s in shots)}")


def replace_image(p, kind, path):
    """Icon or feature graphic: replaced only when the file differs from the live one."""
    data = path.read_bytes()
    live = p.call("GET", p.e(f"listings/{LANG}/{kind}")).get("images", [])
    if any(i.get("sha256") == hashlib.sha256(data).hexdigest() for i in live):
        print(f"{kind}: unchanged ({path.name})")
        return
    p.call("DELETE", p.e(f"listings/{LANG}/{kind}"))
    p.call("POST", p.e(f"listings/{LANG}/{kind}?uploadType=media"), data=data, ctype="image/png", base=UPLOAD)
    print(f"{kind}: replaced with {path.name}")


def finish(p, commit):
    if commit:
        p.call("POST", f"edits/{p.edit}:commit")
        print("COMMITTED: sent for review")
    else:
        p.call("POST", f"edits/{p.edit}:validate")
        p.discard()
        print("validated by Google, then discarded (dry run; add --commit to submit)")


def listing_text(pkg):
    """Short and full description for pkg from listing.md: the code blocks under its section's headings."""
    sections = (HERE / "listing.md").read_text().split("\n## ")
    sec = next((x for x in sections if f"`{pkg}`" in x.split("\n", 1)[0]), None)
    if sec is None:
        sys.exit(f"listing.md has no section for {pkg}")
    def block(heading):
        part = sec.split(f"### {heading}\n", 1)
        if len(part) < 2:
            sys.exit(f"listing.md: no '{heading}' for {pkg}")
        return part[1].split("```\n", 1)[1].split("\n```", 1)[0]
    return block("Short description"), block("Full description")


def listing(a):
    pkg, _ = APPS[a.app]
    short, full = listing_text(pkg)
    if len(short) > 80 or len(full) > 4000 or "Wear OS" not in full:
        sys.exit(f"listing.md: short {len(short)}/80, full {len(full)}/4000 characters, and the full description "
                 "must say Wear OS")
    p = Play(pkg)
    p.open()
    try:
        live = p.call("GET", p.e(f"listings/{LANG}"))
        changed = {k: v for k, v in (("shortDescription", short), ("fullDescription", full)) if live.get(k) != v}
        if changed:
            p.call("PATCH", p.e(f"listings/{LANG}"), changed)
        print(f"text: {', '.join(changed) + ' updated' if changed else 'unchanged'}")
        icon, feature = ART[a.app]
        replace_image(p, "icon", HERE / icon)
        replace_image(p, "featureGraphic", HERE / feature)
        if a.screenshots:
            replace_screenshots(p, a.screenshots, a.glob)
        finish(p, a.commit)
    except BaseException:
        if p.edit and not a.commit:
            p.discard()
        raise


def release(a):
    pkg, closed = APPS[a.app]
    p = Play(pkg)
    p.open()
    try:
        bundle = pathlib.Path(a.bundle).read_bytes()
        code = p.call("POST", p.e("bundles?uploadType=media"), data=bundle, ctype="application/octet-stream",
                      base=UPLOAD)["versionCode"]
        print(f"uploaded {a.bundle}: version code {code}")
        p.put_track(closed, [{"name": a.name or str(code), "versionCodes": [str(code)], "status": "completed",
                              "releaseNotes": [{"language": LANG, "text": a.notes}]}])
        print(f"{closed}: version {code} (completed), drafts dropped")
        for t in p.tracks():
            if t["track"] == closed:
                continue
            keep = [r for r in t.get("releases", []) if r["status"] != "draft"]
            if len(keep) != len(t.get("releases", [])):
                p.put_track(t["track"], keep)
                print(f"{t['track']}: stray drafts dropped")
        if a.screenshots:
            replace_screenshots(p, a.screenshots, a.glob)
        print("after this edit:")
        for t in p.tracks():
            print(describe(t))
        finish(p, a.commit)
    except BaseException:
        if p.edit and not a.commit:
            p.discard()
        raise


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    sub.add_parser("status").set_defaults(fn=status)
    r = sub.add_parser("release")
    r.add_argument("app", choices=APPS)
    r.add_argument("--bundle", required=True)
    r.add_argument("--notes", required=True, help="release notes (en-US, at most 500 characters)")
    r.add_argument("--name", help="release name (default: the version code)")
    r.add_argument("--screenshots", help="directory of Wear OS screenshots to replace the listing's")
    r.add_argument("--glob", default="*.png", help="which files in --screenshots (default *.png)")
    r.add_argument("--commit", action="store_true", help="commit the edit (sends it for review)")
    r.set_defaults(fn=release)
    l = sub.add_parser("listing")
    l.add_argument("app", choices=APPS)
    l.add_argument("--screenshots", help="directory of Wear OS screenshots to replace the listing's")
    l.add_argument("--glob", default="*.png", help="which files in --screenshots (default *.png)")
    l.add_argument("--commit", action="store_true", help="commit the edit (sends it for review)")
    l.set_defaults(fn=listing)
    a = ap.parse_args()
    if getattr(a, "notes", None) and len(a.notes) > 500:
        sys.exit(f"release notes are {len(a.notes)} characters; Play allows 500")
    a.fn(a)


if __name__ == "__main__":
    main()
