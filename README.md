# Run a Pydantic AI agent

Run a [Pydantic AI](https://pydantic.dev/docs/ai/) agent as a step in a GitHub Actions workflow:
the Harness's [`Coder`](https://pydantic.dev/docs/ai/harness/coder/) by default, or an agent of your
own, named as a `module:variable` pair or as an
[agent spec](https://pydantic.dev/docs/ai/core-concepts/agent-spec/) file. It runs one agent against
one prompt and gives you back what it said, as the step's `result` output.

```yaml
- uses: pydantic/pydantic-ai-action@v1
  with:
    model: openai:gpt-6.1-sol
    prompt: Point out anything unclear in README.md.
  env:
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

[GitHub Actions](https://pydantic.dev/docs/ai/integrations/github-actions/) in the Pydantic AI docs
covers when to use this action and when to use
[GitHub Agentic Workflows](https://pydantic.dev/docs/ai/harness/gh-aw/) instead.

## Security

> [!WARNING]
> The agent runs on the runner as the workflow user, not in a sandbox, and the default `Coder` can
> run commands. Anything the job can reach, the model can reach. Use this action only when
> **everything the agent is given is trusted**: the prompt, the checkout, the agent or spec it
> runs, and the packages `pip-install` installs, which run their own build code with the provider
> credential already in the environment. A branch counts as untrusted if anyone you wouldn't hand
> the credential to can push to it. When any of these can come from someone else — an issue, a
> comment, a pull request from a fork — use
> [GitHub Agentic Workflows](https://pydantic.dev/docs/ai/harness/gh-aw/), which runs the agent
> behind an egress firewall, keeps credentials out of its reach, and writes back through safe
> outputs.

In a workflow that runs this action:

- **Keep `permissions:` at the minimum** the job needs, and don't pass `GITHUB_TOKEN` to the step.
- **Check out with `persist-credentials: false`**, so the checkout doesn't leave a credential on
  disk for the agent to read.
- **Guard `pull_request` jobs to your own repository's branches.** A fork's pull request gets no
  secrets, so the step would fail anyway, and its prompt and code are the attacker's. To make a
  person approve each run, put the job in an
  [environment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
  with required reviewers.
- **Pass the provider credential in the step's `env:`**, not an input. The action takes no API key
  input, so a key never travels through an input a failure could echo.
- **Treat `result` as untrusted text.** It is whatever the model wrote. Pass it to a later step
  through `env:`, a file or stdin, never as `${{ steps.<id>.outputs.result }}` inside a `run:`
  script, where it would be executed as shell.
- **Keep privileged steps out of the agent's job.** Anything that needs write access or a deploy
  credential belongs in a separate job that runs after this one, reading `result` from its output.
- **Never use `pull_request_target`** to hand this action secrets on a fork's pull request.

What the action does on its side:

- **Workflow commands are stopped for the whole run.** From before the agent is imported until
  after the last line is printed, the runner reads the step's output as text, so a model that gets
  `::add-mask::` or `::error::` printed — in its answer, an error message, or anything a tool or
  library prints — isn't obeyed.
- **The `result` output is delimited with a random token**, so an answer can't end it early or
  forge a second output.
- **The runner's command files and tokens never reach the agent.** The process that runs the
  agent is started without `GITHUB_ENV`, `GITHUB_PATH`, `GITHUB_STATE`, the OIDC token request
  variables, or the cache and runtime tokens, so no command it runs can find them, not even in a
  process's starting environment under `/proc`, and none can plant a variable or a binary for
  later steps or mint an OIDC token. CI checks this on every change with an agent that searches
  its own environment and every ancestor's. The output and job summary paths are the exception: the
  runner needs them to publish the answer, so the most a command can do with them is add to this
  step's own output and summary.
- **The provider credential stays reachable.** The agent needs it, so it is in the runner's
  environment. The default `Coder`'s commands don't inherit it — they get only `PATH`, `HOME` and
  the locale variables — but a command can still read it from the runner process under `/proc`.
- **Inputs reach the scripts through the environment**, never through `${{ }}` in a `run:` block.
- **Python runs in isolated mode**, so files in the checkout can't stand in for pip's modules or
  the runner's.

Pydantic AI itself limits what an [agent spec](https://pydantic.dev/docs/ai/core-concepts/agent-spec/)
can do, in every version this action installs: a spec can only name Pydantic AI's built-in
capabilities, so it can't import code, and an MCP server in a spec must be an `http(s)://` URL, so
it can't start a process. A spec can still set any instructions and reach any URL, so a spec from
an untrusted checkout is still untrusted.

Exchanging a GitHub OIDC token for short-lived provider credentials is not implemented.

## A pull request summary

```yaml
name: Summarize the pull request

on:
  pull_request:

permissions:
  contents: read

jobs:
  summarize:
    if: github.event.pull_request.head.repo.full_name == github.repository
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
        with:
          # The merge commit and both its parents, so `git diff HEAD^1 HEAD` is the pull
          # request's change. The default depth of 1 leaves the agent nothing to diff against.
          fetch-depth: 2
          persist-credentials: false

      - id: agent
        uses: pydantic/pydantic-ai-action@v1
        with:
          model: openai:gpt-6.1-sol
          prompt: Summarize the pull request from git diff HEAD^1 HEAD.
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}

      - name: Use the result
        env:
          SUMMARY: ${{ steps.agent.outputs.result }}
        run: printf '%s\n' "$SUMMARY"
```

Pin the action to a full commit SHA in anything you rely on; `@v1` moves with each `v1.x.y` release.

## Choosing the agent

Without `agent`, the action runs `pydantic_ai_harness.coder:coder_agent`, which reads and edits files
and runs commands.

To run your own [`Agent`](https://pydantic.dev/docs/ai/core-concepts/agent/), name it as
`module:variable` and install the project that defines it with `pip-install`:

```yaml
- uses: pydantic/pydantic-ai-action@v1
  with:
    agent: my_project.agents:reviewer
    model: openai:gpt-6.1-sol
    prompt: Review the current checkout.
    pip-install: .
  env:
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

An `agent` ending in `.yml`, `.yaml` or `.json` is read as an agent spec, relative to
`working-directory`. A spec can name its own model, so `model` is only needed to override it:

```yaml
- uses: pydantic/pydantic-ai-action@v1
  with:
    agent: .github/agents/reviewer.yml
    prompt-file: .github/prompts/review.md
  env:
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

`pydantic-ai-harness` is installed, with its `coder` extra, only when `agent` names something inside
it. An agent of your own that uses the Harness installs it through `pip-install`.

`pydantic-ai-slim` is pinned to the exact release each version of the action was tested with, so a
workflow that pins the action to a commit gets the same agent code on every run; set
`pydantic-ai-version` to pick another. Each Harness release requires the exact `pydantic-ai-slim`
it was released with, and everything is installed in one `pip` call, so the Harness, including a
bare `pydantic-ai-harness` in `pip-install`, resolves to the release matching it.

## Inputs

| Input | Default | Description |
|---|---|---|
| `prompt` | | The prompt to send. Set exactly one of `prompt` and `prompt-file`. |
| `prompt-file` | | A prompt file, read relative to `working-directory`. |
| `agent` | `pydantic_ai_harness.coder:coder_agent` | A `module:variable` target, or a `.yml`, `.yaml` or `.json` agent spec file. |
| `model` | | A [model](https://pydantic.dev/docs/ai/models/overview/) such as `openai:gpt-6.1-sol`. Overrides the agent's own model; required when it has none. |
| `python-version` | `3.12` | The Python the agent runs on, 3.11 or later. |
| `pip-install` | | Extra space-separated packages, such as the project your agent lives in. |
| `pydantic-ai-version` | `2.67.0` | The exact `pydantic-ai-slim` version to install. |
| `harness-version` | | The exact `pydantic-ai-harness` version, installed when `agent` names the Harness. Defaults to the release matching `pydantic-ai-version`. |
| `working-directory` | `.` | The directory packages are installed from and the agent runs in. |

`pydantic-ai-slim` is installed with the `openai`, `anthropic` and `spec` extras; any other provider
is a `pip-install` away.

## Outputs

| Output | Description |
|---|---|
| `result` | The agent's output, as text. It is also printed to the log and written to the job summary. |

## Observability

With a [Logfire](https://pydantic.dev/logfire) token in the step's `env:`, the action installs
Logfire and instruments the agent before the run starts. `OTEL_EXPORTER_OTLP_ENDPOINT` does the same
for any other OpenTelemetry backend.

```yaml
  env:
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
    LOGFIRE_TOKEN: ${{ secrets.LOGFIRE_TOKEN }}
```

## Runners

Linux and macOS runners. Windows is not supported.

## License

[MIT](LICENSE).
