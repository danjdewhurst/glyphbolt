# Contributing to Glyphbolt

Glyphbolt is planning its first release. You can help now by checking a feature comparison, proposing a terminal use case or improving the documentation. Follow the [development setup](#development-setup) to build the CLI.

Please follow the [code of conduct](CODE_OF_CONDUCT.md). Use the [security policy](SECURITY.md) for vulnerabilities.

## Development setup

The [Blood workspace](workspace.blood) contains a host-independent [library](lib) and a [CLI](cli). Build `glyphbolt` in the repository root to enable the `gbolt` symlink on systems that support symbolic links.

Install [Blood](https://github.com/anomalyco/blood) and a compatible Clang compiler. Run these commands from the repository root. The workspace selects Blood 0.0.30 without changing your global default.

```sh
blood toolchain install 0.0.30
blood pkg fetch
blood check
blood lint
blood test
blood build cli.main --release -o ./glyphbolt
./glyphbolt --help
./gbolt --version
```

## Design for people and AI agents

For CLI changes, show how an agent could complete the task without a terminal or a prompt. Give a small example and explain how the caller can tell whether it worked. Include any limits needed to keep the run finite. See the [CLI guidelines](AGENTS.md#agent-friendly-cli).

## Check a comparison

1. Find the row in the [feature comparison](COMPARISON.md) and the revision in [Sources](COMPARISON.md#sources).
2. Check the upstream code, documentation or command output. Record the revision, flags and any optional dependencies.
3. Explain what the evidence shows. Distinguish terminal support from browser-only features. If the behaviour changed after the pinned revision, say when.

[Open an issue](https://github.com/danjdewhurst/glyphbolt/issues/new/choose) or submit a correction directly. For a new capability, show a small input and the output you want. Check existing issues before starting a large change.

## Submit a pull request

- Fork the repository and create a branch from `main`. Keep the change focused on one problem.
- Follow the [project guidelines](AGENTS.md). Preview Markdown, check links and inspect table alignment. For code changes, describe how you tested the affected behaviour.
- Use [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) for commits and the pull request title. For example, `docs: clarify GIF playback limits`. We squash merge using the title as the commit subject.
- Use examples you can redistribute. Remove private paths, credentials and personal data from captures and logs.

Contributions are licensed under the [MIT licence](LICENSE).
