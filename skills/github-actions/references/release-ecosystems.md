# Ecosystem Build and Publish Steps

Contents: Python, Node.js, Gradle, Go, Rust, .NET, Registries That Package From Source, Docker. Read only the ecosystem you need; for Gradle and Rust, also read [Registries That Package From Source](#registries-that-package-from-source).

These replace the `INSERT` placeholders in the release workflow (release-automation.md). Each build stages only the release deliverables in `release-files/`. Release Please already bumps the version file for its release types, so these steps check the version rather than set it.

## Python (uv, PyPI via OIDC)

```yaml
      - uses: astral-sh/setup-uv@v10.4.2
      - run: uv build --out-dir release-files
      - run: uvx twine check --strict release-files/*
      - name: Sdist is a POSIX pax archive
        # PyPI is moving to reject GNU-format sdists; fail before publishing one.
        run: |
          python3 - release-files/*.tar.gz <<'PY'
          import gzip, pathlib, sys
          POSIX_KEYS = {"atime", "charset", "comment", "ctime", "gid", "gname", "hdrcharset",
                        "linkpath", "mtime", "path", "size", "uid", "uname"}
          failed = False
          for sdist in sys.argv[1:]:
              data, offset = gzip.decompress(pathlib.Path(sdist).read_bytes()), 0
              while data[offset:offset + 512].strip(b"\0"):
                  header = data[offset:offset + 512]
                  size = int(header[124:136].strip(b"\0 ") or b"0", 8)
                  keys, payload, pos = set(), data[offset + 512:offset + 512 + size], 0
                  while header[156:157] in (b"x", b"g") and pos < size:
                      # Records are "<length> <key>=<value>\n"; values may hold newlines.
                      length = int(payload[pos:payload.index(b" ", pos)])
                      if length < 1:
                          keys.add("malformed record")
                          break
                      keys.add(payload[pos:pos + length].split(b" ", 1)[1].split(b"=", 1)[0].decode())
                      pos += length
                  posix_type = header[156:157] in b"\x0001234567xg"
                  if header[257:265] != b"ustar\x0000" or not posix_type or keys - POSIX_KEYS:
                      print(f"{sdist}: not a POSIX pax archive, which PyPI requires")
                      failed = True
                      break
                  offset += 512 + -(-size // 512) * 512
          sys.exit(failed)
          PY
      - name: Version matches the tag
        env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: |
          # PEP 440 normalizes v1.2.3-rc.1 to 1.2.3rc1; compare parsed versions.
          uv run --no-project --with packaging python - <<'PY'
          import os, pathlib
          from packaging.utils import parse_wheel_filename
          from packaging.version import Version
          wheel = next(pathlib.Path("release-files").glob("*.whl"))
          built = parse_wheel_filename(wheel.name)[1]
          assert built == Version(os.environ["VERSION"]), f"{wheel.name} != {os.environ['VERSION']}"
          PY
      - name: Install the wheel and run it
        run: |
          uv venv .smoke && uv pip install --python .smoke release-files/*.whl
          .smoke/bin/example --version
```

```yaml
  publish-pypi:
    needs: [build, github-release]
    if: always() && needs.github-release.result == 'success'
    runs-on: ubuntu-latest
    timeout-minutes: 10
    environment: pypi
    permissions:
      id-token: write
    steps:
      - uses: actions/download-artifact@v8
        with:
          name: release-files
          path: dist/
      - uses: pypa/gh-action-pypi-publish@v1.14.3
```

## Node.js (npm)

```yaml
      - uses: actions/setup-node@v7
        with:
          node-version: 24
          cache: npm
          registry-url: https://registry.npmjs.org
      - run: npm ci
      - run: npm run build
      - run: mkdir -p release-files && npm pack --pack-destination release-files
      - name: Version matches and the package runs
        env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: |
          dir=$(mktemp -d) && npm install --prefix "$dir" release-files/*.tgz
          # Check the installed manifest, which is what the tarball ships.
          test "$(node -p "require('$dir/node_modules/example/package.json').version")" = "$VERSION"
          test "$("$dir/node_modules/.bin/example" --version)" = "$VERSION"
```

Publish in its own job with `id-token: write` (required for `--provenance`): `npm publish release-files/*.tgz --provenance --access public`, using trusted publishing or `NODE_AUTH_TOKEN`.

## Gradle (Java/Kotlin)

```yaml
      - uses: actions/setup-java@v6
        with:
          java-version: 25
          distribution: temurin
      - uses: gradle/actions/setup-gradle@v6
      - run: ./gradlew build
      - run: mkdir -p release-files && cp build/libs/*.jar release-files/
      - name: Version matches and the jar runs
        env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: |
          ls release-files/*-"$VERSION".jar
          java -jar release-files/*-"$VERSION".jar --version   # application jars
```

## Go

```yaml
      - uses: actions/setup-go@v7
        with:
          go-version-file: go.mod
      - name: Build binaries
        env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: |
          GOOS=linux   GOARCH=amd64 go build -ldflags "-X main.version=$VERSION" -o release-files/app-linux-amd64 .
          GOOS=darwin  GOARCH=arm64 go build -ldflags "-X main.version=$VERSION" -o release-files/app-darwin-arm64 .
          GOOS=windows GOARCH=amd64 go build -ldflags "-X main.version=$VERSION" -o release-files/app-windows-amd64.exe .
```

Run the binary for the runner's platform with `--version` and compare it with `VERSION`. Go modules publish through the tag; no registry step.

## Rust (crates.io)

```yaml
      - uses: dtolnay/rust-toolchain@v1
        with:
          toolchain: stable
      - uses: Swatinem/rust-cache@v2
      - run: cargo build --release
      - run: cargo package
      - run: mkdir -p release-files && cp target/package/*.crate release-files/
      - env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: |
          ls release-files/*-"$VERSION".crate
          # Build the staged crate outside the source tree (binary crates).
          dir=$(mktemp -d) && tar -xzf release-files/*.crate -C "$dir"
          cargo install --locked --path "$dir"/* --root "$dir/out"
          "$dir/out/bin/example" --version
```

## .NET (NuGet)

```yaml
      - uses: actions/setup-dotnet@v6
        with:
          dotnet-version: 10.x
      - env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: dotnet pack -c Release -p:PackageVersion=$VERSION -o release-files/
```

Check the `.nupkg` name carries `VERSION`, install it as a local tool or into a scratch project, and run it. Publish with `dotnet nuget push release-files/*.nupkg --source https://api.nuget.org/v3/index.json`, preferring NuGet trusted publishing over an API key.

## Registries That Package From Source

`cargo publish` and Gradle's `publish` or `publishPlugin` build their own upload from source, so the attested file and the uploaded bytes can differ. Prefer uploading the staged files directly where the registry allows it (Maven Central's portal bundle upload, a marketplace upload API). Otherwise run the publish command from the tag commit with locked dependencies, then download the published artifact and compare its digest with the attested file; report a mismatch as a release defect. State in the project's release doc which guarantee applies. Pass signing and registry secrets through `env:` in that job only, and prefer trusted publishing (crates.io, Maven Central portal tokens scoped to the namespace).

## Docker

Build and push `v$VERSION` in its own job on the tag commit with `docker/build-push-action`, gated like a registry job. Promote `latest` in a separate job with `concurrency: docker-latest` (shared across tags, `cancel-in-progress: false`): immediately before promoting, recheck that the tag is GitHub's latest stable release (`gh release view --json tagName,isPrerelease` without a tag argument), then retag the pushed digest (`docker buildx imagetools create -t <image>:latest <image>@<digest>`). A recovery or prerelease then never moves `latest` backward. Use `cache-from`/`cache-to: type=gha`, and log in to GHCR with `GITHUB_TOKEN` and `packages: write`.
