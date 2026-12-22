# CI Workflow Examples

One shared skeleton, plus the `lint`, `test`, and `build` jobs for each ecosystem. Paste one ecosystem's jobs into the skeleton. Check that each runtime version is still supported before copying it.

## Skeleton

```yaml
# .github/workflows/ci.yml
name: CI

on:
  push:
    branches: [main]
  pull_request:
  merge_group:
  workflow_dispatch:   # lets the release workflow start CI on its PR

permissions:
  contents: read
  checks: write        # test reports

concurrency:
  # A new push to a PR replaces its running checks. Every other run has its own
  # group, so each default-branch commit keeps a result.
  group: ci-${{ github.event.pull_request.number || github.run_id }}
  cancel-in-progress: true

jobs:
  # INSERT: the ecosystem's lint, test, and build jobs.

  markdown:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@v7
      - uses: DavidAnson/markdownlint-cli2-action@v25

  ci-pass:             # the required check
    if: always()
    needs: [lint, test, build, markdown]   # every other job in this file
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - name: Verify all jobs passed
        env:
          FAILED: ${{ contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled') }}
        run: |
          if [ "$FAILED" = true ]; then
            echo "::error::A required job failed or was cancelled"
            exit 1
          fi
```

## PR title

For repositories that squash-merge. It is a separate required check, because fixing a title fires `edited`, which CI does not listen to: inside `ci.yml` the check would stay red until the next push.

```yaml
# .github/workflows/pr-title.yml
name: PR title

on:
  pull_request:
    types: [opened, edited, synchronize, reopened]
  merge_group:         # already checked on the PR; report success for the queue

permissions:
  pull-requests: read

concurrency:
  group: pr-title-${{ github.event.pull_request.number || github.run_id }}
  cancel-in-progress: true

jobs:
  pr-title:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - if: github.event_name == 'pull_request'
        uses: amannn/action-semantic-pull-request@v6
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

## Gradle (Java/Kotlin)

```yaml
  lint:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with:
          java-version: 25
          distribution: temurin
      - uses: gradle/actions/setup-gradle@v6
      - run: ./gradlew detekt
      - run: ./gradlew ktlintCheck

  test:
    runs-on: ${{ matrix.os }}
    timeout-minutes: 20
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest]
        java-version: ["21", "25"]
        include:
          - os: ubuntu-latest
            java-version: "25"
            coverage: true
    name: "Test (${{ matrix.os }}, Java ${{ matrix.java-version }})"
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with:
          java-version: ${{ matrix.java-version }}
          distribution: temurin
      - uses: gradle/actions/setup-gradle@v6
      - run: ./gradlew test

      - name: Publish test report
        if: always()
        uses: dorny/test-reporter@v3
        with:
          name: "Tests (${{ matrix.os }}, Java ${{ matrix.java-version }})"
          path: "**/build/test-results/**/*.xml"
          reporter: java-junit

      - name: Generate coverage
        if: matrix.coverage
        run: ./gradlew jacocoTestReport

  build:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with:
          java-version: 25
          distribution: temurin
      - uses: gradle/actions/setup-gradle@v6
      - run: ./gradlew build -x test
```

## Python (UV)

```yaml
  lint:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v10.4.2
        with:
          # Restore everywhere; save only from the default branch.
          save-cache: ${{ github.ref_name == github.event.repository.default_branch }}
      - run: uv sync --group dev
      - run: uv run ruff check .
      - run: uv run ruff format --check .
      - run: uv run ty check

  test:
    runs-on: ${{ matrix.os }}
    timeout-minutes: 15
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest]
        python-version: ["3.13", "3.14"]
        include:
          - os: ubuntu-latest
            python-version: "3.14"
            coverage: true
    name: "Test (${{ matrix.os }}, Python ${{ matrix.python-version }})"
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v10.4.2
        with:
          # Restore everywhere; save only from the default branch.
          save-cache: ${{ github.ref_name == github.event.repository.default_branch }}
      - run: uv python install ${{ matrix.python-version }}
      - run: uv sync --group dev --python ${{ matrix.python-version }}

      # Single pytest invocation — add --cov flags conditionally
      - name: Run tests
        run: >-
          uv run pytest --junit-xml=test-results.xml
          ${{ matrix.coverage && '--cov=src --cov-report=xml' || '' }}

      - name: Publish test report
        if: always()
        uses: dorny/test-reporter@v3
        with:
          name: "Tests (${{ matrix.os }}, Python ${{ matrix.python-version }})"
          path: test-results.xml
          reporter: java-junit
```

An application that ships no package has no `build` job: drop it from `needs`. A library adds one that runs `uv build`.

## Node.js

```yaml
  lint:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-node@v7
        with:
          node-version: 24
          cache: npm
      - run: npm ci
      - run: npm run lint
      - run: npx tsc --noEmit

  test:
    runs-on: ${{ matrix.os }}
    timeout-minutes: 15
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest]
        node-version: ["24", "26"]
        include:
          - os: ubuntu-latest
            node-version: "26"
            coverage: true
    name: "Test (${{ matrix.os }}, Node ${{ matrix.node-version }})"
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-node@v7
        with:
          node-version: ${{ matrix.node-version }}
          cache: npm
      - run: npm ci

      # Vitest. With Jest, use the jest-junit package and `reporter: jest-junit` below.
      - run: npx vitest run --reporter=default --reporter=junit --outputFile.junit=test-results.xml
      - name: Publish test report
        if: always()
        uses: dorny/test-reporter@v3
        with:
          name: "Tests (${{ matrix.os }}, Node ${{ matrix.node-version }})"
          path: test-results.xml
          reporter: java-junit

      - name: Coverage
        if: matrix.coverage
        run: npm run test:coverage

  build:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-node@v7
        with:
          node-version: 24
          cache: npm
      - run: npm ci
      - run: npm run build
```

## Go

```yaml
  lint:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-go@v7
        with:
          go-version-file: go.mod
      - run: go vet ./...
      - uses: golangci/golangci-lint-action@v10.0.0
        with:
          version: v2.16   # the action supports only golangci-lint v2 since v7

  test:
    runs-on: ${{ matrix.os }}
    timeout-minutes: 15
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
        include:
          - os: ubuntu-latest
            coverage: true
    name: "Test (${{ matrix.os }})"
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-go@v7
        with:
          go-version-file: go.mod
      - run: go run gotest.tools/gotestsum@v1.13.0 --junitfile test-results.xml -- -race ./...

      # Coverage only on one matrix entry to save minutes
      - name: Coverage
        if: matrix.coverage
        run: go test -coverprofile=coverage.out ./...

      - name: Publish test report
        if: always()
        uses: dorny/test-reporter@v3
        with:
          name: "Tests (${{ matrix.os }})"
          path: test-results.xml
          reporter: java-junit

  build:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-go@v7
        with:
          go-version-file: go.mod
      - run: go build ./...
```

## Rust

```yaml
  lint:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7
      - uses: dtolnay/rust-toolchain@v1
        with:
          toolchain: stable
          components: clippy, rustfmt
      - uses: Swatinem/rust-cache@v2
        with:
          save-if: ${{ github.ref_name == github.event.repository.default_branch }}
      - run: cargo fmt --check
      - run: cargo clippy -- -D warnings

  test:
    runs-on: ${{ matrix.os }}
    timeout-minutes: 20
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
    name: "Test (${{ matrix.os }})"
    steps:
      - uses: actions/checkout@v7
      - uses: dtolnay/rust-toolchain@v1
        with:
          toolchain: stable
      - uses: Swatinem/rust-cache@v2
        with:
          save-if: ${{ github.ref_name == github.event.repository.default_branch }}
      - run: cargo test

  build:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v7
      - uses: dtolnay/rust-toolchain@v1
        with:
          toolchain: stable
      - uses: Swatinem/rust-cache@v2
        with:
          save-if: ${{ github.ref_name == github.event.repository.default_branch }}
      - run: cargo build --release
```

`cargo test` has no stable JUnit output. For a visible report, run the tests with cargo-nextest and its JUnit profile.

## .NET

```yaml
  lint:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-dotnet@v6
        with:
          dotnet-version: 10.x
      - run: dotnet format --verify-no-changes

  test:
    runs-on: ${{ matrix.os }}
    timeout-minutes: 15
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest]
    name: "Test (${{ matrix.os }})"
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-dotnet@v6
        with:
          dotnet-version: 10.x
      - run: dotnet restore
      - run: dotnet build --no-restore
      - run: dotnet test --no-build --logger "trx;LogFileName=test-results.trx"

      - name: Publish test report
        if: always()
        uses: dorny/test-reporter@v3
        with:
          name: "Tests (${{ matrix.os }})"
          path: "**/test-results.trx"
          reporter: dotnet-trx

  build:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-dotnet@v6
        with:
          dotnet-version: 10.x
      - run: dotnet restore
      - run: dotnet build -c Release --no-restore
      - run: dotnet pack -c Release --no-build -o dist/
```
