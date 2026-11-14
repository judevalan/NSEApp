# release-pipeline Specification

## Purpose
Defines the continuous integration and delivery path for NSEApp: CI validates the
backend and frontend on every change, and CD builds, tags (immutably by commit SHA and
by semantic version), and publishes container images, with deployments that consume
environment-provided configuration and can be rolled back to a previous tag.

## Requirements

### Requirement: Continuous integration validates backend and frontend on every change

The repository SHALL include a CI workflow that runs on pushes and pull requests and
performs, at minimum: backend dependency install and test run, backend lint/type-check,
frontend dependency install, frontend lint, and frontend production build. The workflow
MUST fail the change when any step fails.

#### Scenario: CI runs backend and frontend checks

- **WHEN** a pull request is opened
- **THEN** CI installs dependencies and runs backend tests
- **THEN** CI runs frontend lint and a production build

#### Scenario: A failing test blocks the change

- **WHEN** any backend test or frontend build step fails
- **THEN** the CI workflow concludes as failed

### Requirement: Release builds and publishes versioned container images

The release pipeline SHALL build the backend container image and publish it to a
registry, tagged with an immutable identifier (the git commit SHA) and, for tagged
releases, a semantic version. Published images MUST be built from the same commit that
passed CI.

#### Scenario: Image is tagged with the commit SHA

- **WHEN** the release pipeline runs for a commit
- **THEN** an image is published tagged with that commit SHA
- **THEN** the image is pullable for deployment

#### Scenario: Tagged releases carry a version tag

- **WHEN** a semantic version tag is pushed
- **THEN** the published image also carries the corresponding version tag

### Requirement: Deployment consumes a published image and is reversible

The deployment path SHALL deploy a published image to the target host using configuration
from the environment contract, without embedding secrets in the repository. A previous
image tag MUST be redeployable to roll back.

#### Scenario: Deploy uses environment-provided configuration

- **WHEN** a deployment runs
- **THEN** it supplies configuration via environment variables or host settings
- **THEN** no secret value is read from a committed file

#### Scenario: Rollback restores a previous version

- **WHEN** a deployment is rolled back to the prior image tag
- **THEN** the host serves the previous application version