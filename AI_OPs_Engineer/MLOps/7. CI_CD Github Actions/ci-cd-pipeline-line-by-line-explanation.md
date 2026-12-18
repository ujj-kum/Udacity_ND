# GitHub Actions CI/CD Pipeline — Line-by-Line Explanation

This document explains every single line of your `beans-api` CI/CD workflow YAML, including what it does, why it is there, and any subtle bugs or behaviors to watch out for.

---

## 1. Workflow Name & Trigger

```yaml
name: CI/CD Pipeline
```

* Sets the human-readable name shown in the GitHub repository's **Actions** tab.

```yaml
# Configure the pipeline to trigger on every push to the main branch
on:
  push:
    branches:
      - main
```

* **`on:`** Defines the event(s) that start this workflow.
* **`push:`** Triggers whenever commits are pushed to the repository.
* **`branches:` / `- main`** Restricts the trigger strictly to the `main` branch. Pushes to feature branches or pull requests will **not** run this pipeline unless you add them here.

---

## 2. Global Environment Variables

```yaml
env:
  ECR_REPOSITORY: beans-api
  TASK_DEFINITION: beans-api
  CONTAINER_NAME: beans-api
  ECS_SERVICE: beans-api-service
  ECS_CLUSTER: beans-api-cluster
```

* **`env:`** Top-level environment variables inherited by **every** job and step in this workflow.
* **`ECR_REPOSITORY: beans-api`** Name of the Amazon ECR repository where Docker images are pushed.
* **`TASK_DEFINITION: beans-api`** Name of the ECS task definition family. *(Watch out: your `deploy` job references `${TASK_DEFINITION_FAMILY}` instead of `${TASK_DEFINITION}`, so you should either rename this or add `TASK_DEFINITION_FAMILY: beans-api`.)*
* **`CONTAINER_NAME: beans-api`** Must exactly match the `name` field inside the `containerDefinitions` array of your ECS task definition so the render action knows which container's image to update.
* **`ECS_SERVICE: beans-api-service`** The ECS service to update and monitor.
* **`ECS_CLUSTER: beans-api-cluster`** The ECS cluster hosting the service.

---

## 3. Jobs Section — `lint`

```yaml
jobs:
  lint:
    runs-on: ubuntu-latest
```

* **`jobs:`** Root container for all pipeline jobs.
* **`lint:`** Logical ID of the first job. Because it has no `needs:` key, it starts immediately when the workflow triggers.
* **`runs-on: ubuntu-latest`** Provisions a fresh, ephemeral GitHub-hosted Ubuntu virtual machine for this job.

```yaml
    steps:
      - uses: actions/checkout@v4
```

* **`steps:`** Ordered list of tasks executed sequentially on the runner.
* **`- uses: actions/checkout@v4`** Clones your repository at the exact commit that triggered the workflow into the runner's workspace (`$GITHUB_WORKSPACE`). Without this, the runner starts with an empty folder.

```yaml
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
```

* **`actions/setup-python@v5`** Installs Python and adds it to the runner's `PATH`.
* **`python-version: "3.12"`** Pins the Python runtime to version 3.12.

```yaml
      - name: Install ruff
        run: pip install ruff
```

* **`name:`** Display label for the step in GitHub Actions logs.
* **`run:`** Executes a shell command on the runner. Here it installs `ruff`, a fast Python linter.

```yaml
      - name: Lint with ruff
        run: ruff check main.py quality_check.py
```

* Runs `ruff check` against `main.py` and `quality_check.py`. If any lint rule fails, `ruff` exits with a non-zero code, stopping the job and preventing downstream jobs (`quality-check`, `build`, `deploy`) from running.

---

## 4. Jobs Section — `quality-check`

```yaml
  quality-check:
    runs-on: ubuntu-latest
    needs: lint
```

* **`needs: lint`** Enforces execution order: `quality-check` will only start if `lint` finishes successfully.

```yaml
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
```

* Because every job runs on a **brand-new** VM with no shared filesystem, this job must check out the repository and install Python 3.12 again.

```yaml
      - name: Cache pip dependencies
        uses: actions/cache@v4
        with:
          path: ~/.cache/pip
          key: ${{ runner.os }}-pip-${{ hashFiles('requirements-quality.txt') }}
          restore-keys: |
            ${{ runner.os }}-pip-
```

* **`actions/cache@v4`** Saves and restores directories across workflow runs to speed up CI.
* **`path: ~/.cache/pip`** The directory where `pip` stores downloaded wheel/source archives on Linux.
* **`key:`** Unique cache identifier combining the OS (`Linux`) and a SHA-256 hash of `requirements-quality.txt`. Whenever that file changes, the hash changes and a new cache is created.
* **`restore-keys:`** Prefix fallback if there is no exact key match. *(In your original snippet this accidentally pointed to `hf-model-...`; changing it to `${{ runner.os }}-pip-` fixes that.)*

```yaml
      - name: Cache HuggingFace model
        uses: actions/cache@v4
        with:
          path: ~/.cache/huggingface
          key: ${{ runner.os }}-hf-model-${{ hashFiles('requirements-quality.txt') }}
          restore-keys: |
            hf-model-${{ runner.os }}-
```

* **`path: ~/.cache/huggingface`** Default directory where `transformers` / `huggingface_hub` stores downloaded model weights.
* **`key:`** Currently keyed by `requirements-quality.txt`, which means updating a Python package invalidates the model cache even if the model didn't change. Ideally, key this by the model name or a model-config file hash.
* **`restore-keys:`** Fallback prefix to reuse a previous model cache if the exact key misses.

```yaml
      - name: Install quality check requirements
        run: pip install -r requirements-quality.txt
```

* Installs the Python dependencies required for model/API quality checks, pulling cached archives from `~/.cache/pip` when available.

```yaml
      - name: Run quality check
        run: python quality_check.py
```

* Runs your quality validation script. A non-zero exit code stops the pipeline before Docker build/deploy.

---

## 5. Jobs Section — `build`

```yaml
  build:
    runs-on: ubuntu-latest
    needs: [lint, quality-check]
```

* **`needs: [lint, quality-check]`** Waits until **both** `lint` and `quality-check` succeed before starting.

```yaml
    steps:
      - uses: actions/checkout@v4
```

* Downloads the repo so `docker build` has access to your `Dockerfile` and application code.

```yaml
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-session-token: ${{ secrets.AWS_SESSION_TOKEN }}
          aws-region: ${{ secrets.AWS_REGION }}
```

* Authenticates the runner with AWS using GitHub Actions **Repository Secrets** so subsequent AWS CLI / ECR / ECS steps can make API calls.

```yaml
      - name: Login to Amazon ECR
        id: login-ecr
        uses: aws-actions/amazon-ecr-login@v2
```

* **`id: login-ecr`** Gives this step an identifier so later steps can reference its outputs.
* **`aws-actions/amazon-ecr-login@v2`** Retrieves a temporary ECR auth token and runs `docker login` against your account's registry.

```yaml
      - name: Build, tag, and push Docker image to ECR
        env:
          REGISTRY: ${{ steps.login-ecr.outputs.registry || env.ECR_REGISTRY }}
        run: |
```

* **`env.REGISTRY`** Dynamically uses the registry host returned by `login-ecr` (`417728084416.dkr.ecr.us-east-1.amazonaws.com`), falling back to `env.ECR_REGISTRY` if needed.
* **`run: |`** Starts a multi-line Bash script.

```bash
          set -euo pipefail
```

* **`-e`** Exit immediately if any command fails.
* **`-u`** Fail if an unset variable is referenced.
* **`-o pipefail`** Fail a pipeline if any command inside it fails (not just the last one).

```bash
          SHORT_SHA="${GITHUB_SHA:0:8}"
          TS="$(date +%s)"
          TAG="${SHORT_SHA}-${TS}"
          IMAGE_URI="${REGISTRY}/${ECR_REPOSITORY}"
```

* **`SHORT_SHA`** Takes the first 8 characters of the commit hash (`GITHUB_SHA`).
* **`TS`** Current Unix timestamp in seconds.
* **`TAG`** Combines both into an immutable, unique image tag (e.g., `abc12345-1714000000`).
* **`IMAGE_URI`** Full repository path without tag (e.g., `417728084416.dkr.ecr.us-east-1.amazonaws.com/beans-api`).

```bash
          docker build -t "${IMAGE_URI}:${TAG}" .
          docker push "${IMAGE_URI}:${TAG}"
```

* Builds the Docker image from the `Dockerfile` in `.` tagged with `${TAG}` and pushes it to ECR.

```bash
          docker tag "${IMAGE_URI}:${TAG}" "${IMAGE_URI}:latest"
          docker push "${IMAGE_URI}:latest"
```

* Re-tags the exact same image as `:latest` and pushes that mutable tag to ECR.

```bash
          echo "IMAGE_TAG=${TAG}" >> "$GITHUB_OUTPUT"
```

* Exports `IMAGE_TAG` as a step output. *(Note: to use it in the `deploy` job later, give this step an `id:` and declare it under `build.outputs:`.)*

---

## 6. Jobs Section — `deploy`

```yaml
  deploy:
    runs-on: ubuntu-latest
    needs: build
```

* Runs on a fresh Ubuntu runner only after `build` succeeds.

```yaml
    steps:
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-session-token: ${{ secrets.AWS_SESSION_TOKEN }}
          aws-region: ${{ secrets.AWS_REGION }}
```

* Re-authenticates this runner with AWS so it can query and update ECS.

```yaml
      - name: Download current task definition
        run: |
          set -euo pipefail
          aws ecs describe-task-definition \
            --task-definition "${TASK_DEFINITION_FAMILY}" \
            --query 'taskDefinition' > task-definition.json
```

* Downloads the latest active ECS task definition JSON and saves the `taskDefinition` object to `task-definition.json`.
* **Watch out:** Ensure `TASK_DEFINITION_FAMILY` is defined in `env:` (or change it to `${TASK_DEFINITION}`).

```yaml
      - name: Render task definition with :latest image
        id: render-task-def
        uses: aws-actions/amazon-ecs-render-task-definition@v1
        with:
          task-definition: task-definition.json
          container-name: ${{ env.CONTAINER_NAME }}
          image: ${{ secrets.ECR_REGISTRY }}/${{ env.ECR_REPOSITORY }}:latest
```

* Reads `task-definition.json`, replaces the `image` field for `CONTAINER_NAME` (`beans-api`) with `${{ secrets.ECR_REGISTRY }}/beans-api:latest`, and writes the updated file path to `steps.render-task-def.outputs.task-definition`.

```yaml
      - name: Deploy to ECS and wait for stability
        uses: aws-actions/amazon-ecs-deploy-task-definition@v2
        with:
          task-definition: ${{ steps.render-task-def.outputs.task-definition }}
          service: ${{ env.ECS_SERVICE }}
          cluster: ${{ env.ECS_CLUSTER }}
          wait-for-service-stability: true
```

* Registers the rendered JSON as a new ECS task definition revision.
* Updates `beans-api-service` in `beans-api-cluster` to use that new revision.
* **`wait-for-service-stability: true`** Polls ECS until the new tasks are healthy and the old tasks are drained (or fails the job if the rollout gets stuck).