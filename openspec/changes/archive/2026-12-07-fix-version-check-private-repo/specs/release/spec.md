# Spec Delta

## ADDED Requirements

### Requirement: Private repository

The checks, the version check, and the release SHALL work when the repository is private. Each step that reads repository data SHALL use the token that GitHub gives to the run. No step SHALL need a credential that the checkout keeps in the git configuration, or a personal token.

#### Scenario: Version check in a private repository

- **GIVEN** a private repository with the tag `v0.1.0a1`
- **AND** a pull request to `main` with the version `0.1.0a2`
- **WHEN** the version check runs
- **THEN** the check gets the tag `v0.1.0a1` and passes

#### Scenario: Existing tag in a private repository

- **GIVEN** a private repository with the tag `v0.1.0a1`
- **AND** a pull request to `main` with the version `0.1.0a1`
- **WHEN** the version check runs
- **THEN** the check fails with a message that names the tag `v0.1.0a1`

#### Scenario: More tags than one page

- **GIVEN** a repository with more tags than the GitHub API returns on one page
- **WHEN** the version check gets the tags
- **THEN** it uses the tags from all pages to find the latest released version

#### Scenario: Tag lookup fails

- **GIVEN** the GitHub API answers the tag request with an error
- **WHEN** the version check runs
- **THEN** the check fails with a message that says that it cannot get the tags
