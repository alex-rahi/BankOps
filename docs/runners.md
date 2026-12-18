# Runners

| Kind | Scope | Use here |
| --- | --- | --- |
| Shared | Instance-wide | Avoid for this app. A shared runner can see other groups' jobs. |
| Group | One GitLab group | Preferred for backend, security, and infrastructure jobs. |
| Project | One project | Use for the macOS iOS runner so signing machines are not shared. |

Tags used by the pipeline:

- `macos`, `xcode`, `ios` for Xcode and Fastlane.
- `android`, `linux` for Gradle.
- `docker-build` only if a team deliberately allows a privileged Docker builder.

Runners execute as a dedicated service account. Do not register a runner with a personal access token that can administer the group.

Linux Docker runners use the Docker executor without `--privileged`. The image build job in this repo does not start Docker-in-Docker. Privileged mode would be required for DinD and is not the default. If a team later needs DinD, isolate that runner, document why, and do not use it for general test jobs.

Kubernetes runners use the Kubernetes executor with a non-root job pod, a CPU and memory limit, and no host path mounts. Resource limits belong in the runner config, not only in the workload.

macOS runners are physical or virtual Macs with Xcode. They do not store certificates in the repo. Signing material is a GitLab file variable, masked, and protected so it is available only on protected branches.

Android runners need a JDK and the Android SDK. The upload keystore is a protected file variable, not a file in Git.

Example limits for a Linux runner in `config.toml`:

```toml
[[runners]]
  name = "securebank-linux"
  executor = "docker"
  [runners.docker]
    image = "python:3.14-slim"
    privileged = false
    memory = "2g"
    cpus = "1"
    pull_policy = "if-not-present"
```

Troubleshooting:

- Job stuck pending: the tag on the job does not match a running runner.
- iOS job cannot find simulators: Xcode command line tools are not selected (`xcode-select -p`).
- Cache misses: the cache key includes `requirements.txt` or `package-lock.json`. A lockfile change is a new cache.
- Docker socket errors: the runner is trying to use DinD on an unprivileged host. Use the non-privileged path in this repo.
