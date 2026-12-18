# GitLab workflow

Branches:

- `main` is protected. No direct push. Changes arrive by merge request.
- Feature branches use short names such as `feature/transfer-memo`.
- Tags use semantic versions, for example `v1.4.0`. The `VERSION` file is the application version.

Review:

- `CODEOWNERS` names the expected groups. Enforcing code-owner approval is a paid GitLab feature. On the free tier the file is the reviewer list, and the merge request template is the checklist.
- Required approval rules, multiple approval paths, and push rules are Premium features and change with GitLab's packaging. Check the current pricing page before relying on a tier name.
- The free-tier substitute in this repo is a protected branch, a manual production job, and `ENABLE_PRODUCTION_DEPLOY` defaulting to false.
- "Pipelines must succeed" can be turned on in project settings without a paid tier.

Environments:

- `development`, `staging`, and `production` are named in the pipeline.
- Production jobs use `when: manual` and a resource group so two production jobs do not run at once.
- Deployment approval rules inside GitLab environments are a paid feature. This repo keeps the human gate in the manual job even when that feature is unavailable.

Separation of duties:

- Application deploy and Terraform apply are different jobs.
- The auditor role in the API can read audit events and cannot move money.
- Support can read accounts and cannot transfer.

Parent pipeline: `.gitlab-ci.yml`. Backend jobs live in `.gitlab/ci/backend.yml`. Mobile and infrastructure are child pipelines triggered by file changes.

Scheduled pipelines run the secret scan. They do not deploy.
