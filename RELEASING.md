# Releasing

Workflows reference this action as `pydantic/pydantic-ai-action@v1`, so a release is an immutable
`vX.Y.Z` tag plus moving the `v1` tag to it.

1. Merge to `main` and wait for CI, including the end-to-end jobs, to pass on the merge commit.
2. Tag the release and push it:

   ```sh
   git tag -s v1.2.3 -m v1.2.3
   git push origin v1.2.3
   ```

3. Move the major tag to it:

   ```sh
   git tag -f -s v1 v1.2.3 -m v1
   git push -f origin v1
   ```

4. Create a GitHub release from `v1.2.3`. The first release is the one that lists the action on the
   GitHub Marketplace: tick **Publish this Action to the GitHub Marketplace** in the release form.

## Updating the pinned versions

`pydantic-ai-version` defaults to an exact version, so each Pydantic AI release needs an action
release to reach workflows that use the default. Bump the default in `action.yml` and the Inputs
table in `README.md`, let CI install and run it, and release it as a `v1.x.y`: a new default
version is not a breaking change. The Harness follows on its own, since each of its releases pins
the matching `pydantic-ai-slim`.

A change that would break an existing workflow — renaming or removing an input, changing a default
in a way a workflow would notice — is a `v2`, not a `v1.x`.
