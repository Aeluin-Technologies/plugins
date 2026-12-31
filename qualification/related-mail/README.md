# Related conversation fixture

Version 1 pins the Utils test wheel at the signed commit introducing this
directory. Its distribution version stays at 1.1.0. Use the commit, path
and SHA-256 together to distinguish it from the historical v2 wheel.
Only compatibility tests may consume this fixture. It carries no deployment
approval and replaces no published distribution or previous snapshot.

Rebuild from the plugins repository root at that revision.

```sh
uv build --wheel --no-sources --out-dir dist plugins/utils
(cd dist && shasum -a 256 -c ../qualification/related-mail/v1/SHA256SUMS)
```

The synthetic tests in `plugins/tests/test_utils_conversations.py` exercise
direct and indirect results, scope isolation and pagination. They provide no
measurement of recall on a case corpus.
