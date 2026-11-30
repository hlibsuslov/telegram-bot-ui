"""npm lockfiles: every package's dependencies are in the lock, so `npm ci` accepts it on any npm.

npm 11.6 wrote lockfiles without the dependencies of some optional wasm packages
(`@rolldown/binding-wasm32-wasi` needs `@emnapi/core` and `@emnapi/runtime`); npm 10 and npm 11.7+
then refuse `npm ci` with "Missing: ... from lock file" (issue #44). This test resolves every
`dependencies` / `optionalDependencies` entry the way Node looks modules up (the package's own
node_modules, then each parent's, then the root) and fails when one has no entry at all. Offline;
peer dependencies are not checked, npm does not require them in the lock.
"""
import json
import os
import unittest

import _paths

SKIP_DIRS = {"node_modules", ".git", ".claude", "__pycache__"}


def lockfiles():
    for base, dirs, files in os.walk(_paths.REPO):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if "package-lock.json" in files:
            yield os.path.join(base, "package-lock.json")


def resolves(packages: dict, path: str, dep: str) -> bool:
    """Is `dep` reachable from the package at `path` (a lock key such as node_modules/a/node_modules/b)?"""
    here = path
    while True:
        candidate = f"{here}/node_modules/{dep}" if here else f"node_modules/{dep}"
        if candidate in packages:
            return True
        if not here:
            return False
        cut = here.rfind("/node_modules/")
        here = here[:cut] if cut != -1 else ""


def missing(lock: dict) -> list[str]:
    packages = lock.get("packages", {})
    out = []
    for path, meta in packages.items():
        if meta.get("link"):
            continue
        wanted = {**meta.get("dependencies", {}), **meta.get("optionalDependencies", {})}
        for dep, spec in sorted(wanted.items()):
            if not resolves(packages, path, dep):
                out.append(f"{path or '(root)'} needs {dep}@{spec}")
    return out


class Lockfiles(unittest.TestCase):
    def test_there_are_lockfiles_to_check(self):
        found = [os.path.relpath(p, _paths.REPO).replace(os.sep, "/") for p in lockfiles()]
        self.assertIn("studio/web/package-lock.json", found)

    def test_every_dependency_is_in_the_lock(self):
        for path in lockfiles():
            rel = os.path.relpath(path, _paths.REPO).replace(os.sep, "/")
            with self.subTest(lockfile=rel), open(path, encoding="utf-8") as fh:
                lock = json.load(fh)
                self.assertEqual(lock.get("lockfileVersion"), 3, "lockfileVersion 3 (npm 9+)")
                self.assertEqual(missing(lock), [], "regenerate it: npm install --package-lock-only --ignore-scripts")

    def test_the_check_finds_the_old_defect(self):
        lock = {"lockfileVersion": 3, "packages": {
            "": {"devDependencies": {"vite": "8"}},
            "node_modules/@rolldown/binding-wasm32-wasi": {
                "optional": True, "dependencies": {"@emnapi/core": "2.0.0-beta.2", "@napi-rs/wasm-runtime": "1.2.6"}},
            "node_modules/@napi-rs/wasm-runtime": {"optional": True, "peerDependencies": {"@emnapi/core": "^1"}},
            "node_modules/a": {"dependencies": {"b": "1"}},
            "node_modules/a/node_modules/b": {"dependencies": {"c": "1"}},
            "node_modules/c": {},
        }}
        self.assertEqual(missing(lock), ["node_modules/@rolldown/binding-wasm32-wasi needs @emnapi/core@2.0.0-beta.2"])


if __name__ == "__main__":
    unittest.main()
